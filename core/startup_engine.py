import os
import re
import sys
import time
import struct
import ctypes
import winreg
import subprocess
from typing import List, Dict, Any


_MSIX_PFN = "VITTHEO.Wingame_yjmtm3rpw8mhy"
_MSIX_TASK_ID = "WingameStartupTask"
_MSIX_STARTUP_REG = rf"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData\{_MSIX_PFN}\{_MSIX_TASK_ID}"


def _hidden_subprocess_kwargs() -> Dict[str, Any]:
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE
    return {
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        "startupinfo": si,
    }


def is_running_as_msix() -> bool:
    """Returns True if Wingame is running inside a Microsoft Store (MSIX) package."""
    try:
        if getattr(sys, "frozen", False):
            if os.path.exists(os.path.join(os.path.dirname(sys.executable), "store_build.flag")):
                return True
        length = ctypes.c_uint32(0)
        rc = ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
        return rc in (0, 122)
    except Exception:
        return False


def _windows_filetime_now() -> int:
    """Current UTC timestamp in 100-nanosecond intervals since 1601-01-01 (Windows FILETIME)."""
    return int((time.time() + 11644473600) * 10_000_000)


def extract_clean_path(raw_command: str) -> str:
    """Extracts the actual executable path from a command line string."""
    if not raw_command:
        return ""
    raw = raw_command.strip()

    if raw.startswith('"'):
        end_idx = raw.find('"', 1)
        if end_idx != -1:
            return os.path.expandvars(raw[1:end_idx])

    match = re.search(r'([a-zA-Z]:\\[^/\:\*\?\"\<\>\|]+\.exe)', raw, re.IGNORECASE)
    if match:
        return os.path.expandvars(match.group(1))

    parts = raw.split()
    if parts:
        return os.path.expandvars(parts[0])
    return raw


def resolve_fallback_path(app_name: str) -> str:
    """Finds shortcut or binary path for apps found in StartupApproved without direct Run values."""
    clean = os.path.splitext(app_name)[0].strip().lower()
    start_dirs = [
        os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"),
        os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs")
    ]
    for sdir in start_dirs:
        if os.path.exists(sdir):
            for root, _dirs, files in os.walk(sdir):
                for f in files:
                    if f.lower().endswith(".lnk") and clean in f.lower():
                        return os.path.join(root, f)

    candidates = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), clean, f"{clean}.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), f"Programs/{clean}", f"{clean}.exe"),
        os.path.join(os.environ.get("ProgramFiles", "C:/Program Files"), clean, f"{clean}.exe"),
        os.path.join(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"), clean, f"{clean}.exe"),
        os.path.join(os.environ.get("SystemRoot", "C:/Windows"), "System32", f"{clean}.exe"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return ""


class StartupEngine:
    @staticmethod
    def get_startup_apps() -> List[Dict[str, Any]]:
        """
        Discovers all startup applications across Registry Run keys, WOW6432Node Run32,
        StartupApproved states, and User/Common Startup folders using exact Windows Task Manager rules.
        """
        apps: Dict[tuple, Dict[str, Any]] = {}

        # 1. Inspect ALL StartupApproved state maps (using 64-bit registry view)
        approved_states: Dict[tuple, Dict[str, Any]] = {}
        approved_locations = [
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run", "HKCU Run"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run", "HKLM Run"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run32", "WOW64 Run"),
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder", "User Startup Folder"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder", "Common Startup Folder"),
        ]

        for hive, subkey, loc_name in approved_locations:
            try:
                with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
                    i = 0
                    while True:
                        try:
                            name, val, _ = winreg.EnumValue(key, i)
                            # Even first byte (0x02, 0x06) = Enabled; Odd first byte (0x03, 0x07, 0x01) = Disabled
                            is_disabled = isinstance(val, (bytes, bytearray)) and len(val) > 0 and (val[0] % 2 != 0)
                            approved_states[(hive, subkey.lower(), name.lower())] = {
                                "reg_name": name,
                                "disabled": is_disabled,
                                "hive": hive,
                                "approved_key": subkey,
                                "loc_name": loc_name,
                            }
                            i += 1
                        except OSError:
                            break
            except Exception:
                pass

        # 2. Inspect Registry Run keys mapped to their exact Task Manager StartupApproved target
        run_locations = [
            (
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
                "User (Registry Run)",
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
            ),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
                "System (Registry Run)",
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
            ),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run",
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run32",
                "WOW6432 (Registry Run)",
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
            ),
        ]

        for hive, subkey, approved_sub, loc_name, access in run_locations:
            try:
                with winreg.OpenKey(hive, subkey, 0, access) as key:
                    i = 0
                    while True:
                        try:
                            name, raw_cmd, _ = winreg.EnumValue(key, i)
                            if name:
                                clean_path = extract_clean_path(str(raw_cmd))
                                state_key = (hive, approved_sub.lower(), name.lower())
                                is_enabled = True
                                if state_key in approved_states:
                                    is_enabled = not approved_states[state_key]["disabled"]

                                apps[state_key] = {
                                    "name": name,
                                    "reg_name": name,
                                    "command": str(raw_cmd),
                                    "path": clean_path,
                                    "location": loc_name,
                                    "enabled": is_enabled,
                                    "type": "registry",
                                    "hive": hive,
                                    "subkey": subkey,
                                    "approved_key": approved_sub,
                                }
                            i += 1
                        except OSError:
                            break
            except Exception:
                pass

        # 3. Inspect User & Common Startup folders (preserving full filename with .lnk for StartupApproved!)
        folder_paths = [
            (
                os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
                "User Startup Folder",
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder",
            ),
            (
                os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
                "Common Startup Folder",
                winreg.HKEY_LOCAL_MACHINE,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder",
            ),
        ]

        for folder, loc_name, hkey, app_sub in folder_paths:
            if os.path.exists(folder):
                for item_name in os.listdir(folder):
                    if item_name.lower() == "desktop.ini":
                        continue
                    full_path = os.path.join(folder, item_name)
                    if not os.path.isfile(full_path):
                        continue
                    display_name = os.path.splitext(item_name)[0]
                    state_key = (hkey, app_sub.lower(), item_name.lower())

                    is_enabled = True
                    if state_key in approved_states:
                        is_enabled = not approved_states[state_key]["disabled"]

                    apps[state_key] = {
                        "name": display_name,
                        "reg_name": item_name,  # EXACT filename with .lnk required by Windows Task Manager!
                        "command": full_path,
                        "path": full_path,
                        "location": loc_name,
                        "enabled": is_enabled,
                        "type": "folder",
                        "folder_path": full_path,
                        "hive": hkey,
                        "approved_key": app_sub,
                    }

        result = list(apps.values())
        result.sort(key=lambda x: (not x["enabled"], x["name"].lower()))
        return result

    @staticmethod
    def toggle_startup_state(item: Dict[str, Any]) -> tuple[bool, str]:
        """
        Enables or disables a startup application in Windows Task Manager's real StartupApproved registry keys.
        Uses exact 12-byte Windows FILETIME binary format and verifies the write succeeded on the OS.
        """
        reg_name = item.get("reg_name") or item.get("name", "")
        display_name = item.get("name") or reg_name
        if not reg_name:
            return False, "Invalid startup entry name."

        new_state = not item.get("enabled", True)
        hive = item.get("hive", winreg.HKEY_CURRENT_USER)
        approved_subkey = item.get("approved_key")
        if not approved_subkey:
            loc = item.get("location", "").lower()
            if "folder" in loc:
                approved_subkey = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder"
            elif "wow64" in loc:
                approved_subkey = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run32"
            else:
                approved_subkey = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"

        # Exact Windows Task Manager StartupApproved 12-byte struct:
        #   Enabled  = 0x02 + 11 zero bytes
        #   Disabled = 0x03 (DWORD LE) + 64-bit Windows FILETIME (QWORD LE)
        if new_state:
            data_bytes = bytes([0x02] + [0] * 11)
        else:
            data_bytes = struct.pack("<IQ", 0x03, _windows_filetime_now())

        try:
            with winreg.CreateKeyEx(
                hive,
                approved_subkey,
                0,
                winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE | winreg.KEY_WOW64_64KEY,
            ) as key:
                winreg.SetValueEx(key, reg_name, 0, winreg.REG_BINARY, data_bytes)
                # Read back from Windows Registry to verify the OS persisted the state
                verify_val, _ = winreg.QueryValueEx(key, reg_name)
                verify_enabled = not (isinstance(verify_val, (bytes, bytearray)) and len(verify_val) > 0 and (verify_val[0] % 2 != 0))
                if verify_enabled != new_state:
                    return False, f"Windows did not apply the state change for '{display_name}'."
            item["enabled"] = new_state
            status_text = "Enabled" if new_state else "Disabled"
            return True, f"'{display_name}' is now {status_text} in Windows Startup (Task Manager synced)."
        except PermissionError:
            return (
                False,
                f"Administrator privileges are required to modify system-wide startup entry '{display_name}' (HKLM).",
            )
        except Exception as e:
            return False, f"Failed to modify Windows startup state for '{display_name}': {e}"

    @staticmethod
    def open_file_location(path: str) -> tuple[bool, str]:
        """Opens Windows File Explorer highlighting the target executable file."""
        if not path:
            return False, "No file path available for this item."

        clean = os.path.expandvars(path).strip('"\'' )
        if os.path.exists(clean):
            try:
                subprocess.Popen(["explorer.exe", f"/select,{clean}"])
                return True, "Opened in Explorer."
            except Exception as e:
                return False, str(e)

        parent_dir = os.path.dirname(clean)
        if os.path.exists(parent_dir):
            try:
                subprocess.Popen(["explorer.exe", parent_dir])
                return True, "Opened directory in Explorer."
            except Exception as e:
                return False, str(e)

        return False, f"File does not exist: {clean}"

    @staticmethod
    def _msix_get_startup_state() -> int:
        """
        Reads official MSIX StartupTask state from Windows AppModel registry:
        0 = Disabled, 1 = DisabledByUser, 2 = Enabled, 3 = DisabledByPolicy, 4 = EnabledByPolicy.
        """
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, _MSIX_STARTUP_REG, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY
            ) as key:
                val, _ = winreg.QueryValueEx(key, "State")
                return int(val)
        except Exception:
            return 0

    @staticmethod
    def _msix_set_startup_task(enable: bool) -> tuple[bool, str]:
        """
        Toggles Wingame's official MSIX StartupTask (WingameStartupTask) via Windows WinRT
        StartupTask API (hidden PowerShell, zero console flash) with clean fallback to ms-settings.
        """
        action = "RequestEnableAsync" if enable else "Disable"
        ps_script = (
            "$ErrorActionPreference='Stop';"
            "[void][Windows.ApplicationModel.StartupTask,Windows.ApplicationModel,ContentType=WindowsRuntime];"
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime;"
            "$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0];"
            "$op = [Windows.ApplicationModel.StartupTask]::GetAsync('WingameStartupTask');"
            "$task = $asTask.MakeGenericMethod([Windows.ApplicationModel.StartupTask]).Invoke($null, @($op)).GetAwaiter().GetResult();"
        )
        if enable:
            ps_script += (
                "$op2 = $task.RequestEnableAsync();"
                "$state = $asTask.MakeGenericMethod([Windows.ApplicationModel.StartupTaskState]).Invoke($null, @($op2)).GetAwaiter().GetResult();"
                "Write-Output $state"
            )
        else:
            ps_script += "$task.Disable(); Write-Output $task.State"

        try:
            res = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps_script],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=6,
                **_hidden_subprocess_kwargs(),
            )
            out = (res.stdout or "").strip()
            if res.returncode == 0 and out:
                if "Enabled" in out:
                    return True, "Wingame (Microsoft Store) is now enabled at Windows startup!"
                if "DisabledByUser" in out and enable:
                    try:
                        os.startfile("ms-settings:startupapps")
                    except Exception:
                        pass
                    return False, "Windows Startup for Wingame was previously disabled in Task Manager. Opening Windows Startup Settings so you can re-enable it."
                if "Disabled" in out and not enable:
                    return True, "Wingame (Microsoft Store) removed from Windows startup."
        except Exception:
            pass

        # Direct AppModel State fallback for MSIX when WinRT PowerShell is unavailable
        try:
            target_state = 2 if enable else 0
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER,
                _MSIX_STARTUP_REG,
                0,
                winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY,
            ) as key:
                winreg.SetValueEx(key, "State", 0, winreg.REG_DWORD, target_state)
            return True, (
                "Wingame (Microsoft Store) enabled at Windows startup."
                if enable
                else "Wingame (Microsoft Store) disabled at Windows startup."
            )
        except Exception:
            try:
                os.startfile("ms-settings:startupapps")
            except Exception:
                pass
            return False, "Please toggle Wingame inside Windows Settings -> Apps -> Startup."

    @classmethod
    def is_run_at_startup(cls) -> bool:
        """Checks if Wingame is registered & enabled to run on Windows boot (supports both GitHub and Store MSIX)."""
        if is_running_as_msix():
            return cls._msix_get_startup_state() in (2, 4)

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
            ) as key:
                winreg.QueryValueEx(key, "Wingame")
        except Exception:
            return False

        # Also check Task Manager StartupApproved isn't blocking it
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run",
                0,
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
            ) as key:
                val, _ = winreg.QueryValueEx(key, "Wingame")
                if isinstance(val, (bytes, bytearray)) and len(val) > 0 and (val[0] % 2 != 0):
                    return False
        except Exception:
            pass
        return True

    @classmethod
    def set_run_at_startup(cls, enable: bool) -> tuple[bool, str]:
        """Adds or removes Wingame from Windows boot startup (handles both Microsoft Store MSIX & GitHub builds)."""
        if is_running_as_msix():
            return cls._msix_set_startup_task(enable)

        run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        approved_key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
        try:
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY
            ) as key:
                if enable:
                    if getattr(sys, "frozen", False):
                        cmd = f'"{sys.executable}" --minimized'
                    else:
                        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                        bat_path = os.path.join(base_dir, "lancer_wingames.bat")
                        main_py = os.path.join(base_dir, "main.py")
                        cmd = f'"{bat_path}" --minimized' if os.path.exists(bat_path) else f'pythonw.exe "{main_py}" --minimized'
                    winreg.SetValueEx(key, "Wingame", 0, winreg.REG_SZ, cmd)
                else:
                    try:
                        winreg.DeleteValue(key, "Wingame")
                    except FileNotFoundError:
                        pass

            # Keep Task Manager StartupApproved synced so Windows actually launches it on boot
            try:
                with winreg.CreateKeyEx(
                    winreg.HKEY_CURRENT_USER, approved_key, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY
                ) as akey:
                    if enable:
                        winreg.SetValueEx(akey, "Wingame", 0, winreg.REG_BINARY, bytes([0x02] + [0] * 11))
                    else:
                        try:
                            winreg.DeleteValue(akey, "Wingame")
                        except FileNotFoundError:
                            pass
            except Exception:
                pass

            return True, (
                "Wingame will start automatically with Windows (minimized)."
                if enable
                else "Wingame removed from Windows boot startup."
            )
        except Exception as e:
            return False, str(e)
