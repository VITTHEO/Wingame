import os
import json
import winreg
import tempfile
import subprocess
import psutil
from typing import List, Dict, Any, Tuple

START_TYPE_NAMES = {
    0: "Boot",
    1: "System",
    2: "Automatic",
    3: "Manual",
    4: "Disabled",
}

START_CODE_TO_SC = {
    2: "auto",
    3: "demand",
    4: "disabled",
}

# Curated Windows non-essential services safe to switch from Automatic -> Manual (or Disabled).
# Critical Windows core, networking, audio, Defender, printing, and GPU services are NEVER included.
SAFE_WINDOWS_SERVICES: Dict[str, str] = {
    "diagtrack": "Windows Diagnostics & Telemetry upload daemon",
    "dmwappushservice": "WAP Push telemetry message routing service",
    "sysmain": "Superfetch disk prefetcher (often unnecessary on SSDs)",
    "wsearch": "Windows Search background file indexer",
    "mapsbroker": "Offline Downloaded Maps background manager",
    "fax": "Legacy Windows Fax service",
    "retaildemo": "Windows store-display Retail Demo service",
    "wersvc": "Windows Error Reporting crash-dump uploader",
    "pcasvc": "Legacy Program Compatibility Assistant",
    "wmpnetworksvc": "Windows Media Player network media sharing",
    "remoteregistry": "Remote Registry network access (security risk)",
    "wisvc": "Windows Insider Program background service",
    "xblauthmanager": "Xbox Live Auth Manager (loads on demand in Manual)",
    "xblgamesave": "Xbox Live Game Save sync (loads on demand in Manual)",
    "xboxgipsvc": "Xbox Accessory Management (loads on demand in Manual)",
    "xboxnetapisvc": "Xbox Live Networking Service (loads on demand in Manual)",
    "diagsvc": "Diagnostic Execution background service",
    "lfsvc": "Geolocation background tracking service",
    "phoneSvc": "Windows Phone Service (loads on demand in Manual)",
    "tabletinputservice": "Touch Keyboard & Handwriting panel service",
}
_SAFE_WIN_LOWER = {k.lower(): v for k, v in SAFE_WINDOWS_SERVICES.items()}

# Strict safety shield for Third-Party services: NEVER auto-suggest anti-cheats,
# GPU/audio/network drivers, antivirus/security tools, VPNs, peripheral drivers, or Wingame.
PROTECTED_SERVICE_KEYWORDS = (
    # Anti-Cheat
    "vgc", "vgk", "vanguard", "riot", "easyanticheat", "eac", "battleye", "beservice",
    "faceit", "esportal", "punkbuster", "ricochet", "xigncode", "gameguard", "wellbia",
    "anticheat", "bedaisy", "mhyprot", "hoYoKProtect",
    # GPU / Audio / Network / Hardware Drivers
    "nvidia", "nvdisplay", "nvcontainer", "nvlddmkm", "amd", "radeon", "amdfendr",
    "intel", "igfx", "igcc", "realtek", "nahimic", "dolby", "thx", "dts", "audio",
    "sound", "killer", "qualcomm", "broadcom", "bluetooth", "wlan", "wifi", "ethernet",
    "network", "netadapter", "synaptics", "elan", "touchpad",
    # Antivirus / Security / VPN
    "defender", "windefend", "mdcoresvc", "security", "malwarebytes", "kaspersky", "bitdefender",
    "avast", "avg", "eset", "norton", "mcafee", "crowdstrike", "sophos", "sentinel",
    "wireguard", "openvpn", "nordvpn", "protonvpn", "mullvad", "tailscale", "cloudflare",
    "warp", "expressvpn", "surfshark",
    # Peripherals / Gaming Platform Core / System utilities
    "gamingservices", "gameinput", "clicktorun", "wslservice",
    "logitech", "lghub", "razer", "corsair", "icue", "steelseries", "hyperx",
    "wooting", "asus", "armoury", "msi", "gigabyte", "wingame",
)


def _hidden_subprocess_kwargs() -> Dict[str, Any]:
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0
    return {
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        "startupinfo": si,
    }


def _backup_file_path() -> str:
    appdata = os.environ.get("APPDATA", "")
    candidates = []
    if appdata:
        candidates.append(os.path.join(appdata, "VIT THEO", "Wingame"))
    candidates.append(os.path.join(tempfile.gettempdir(), "Wingame_Backup"))
    for folder in candidates:
        try:
            os.makedirs(folder, exist_ok=True)
            test_f = os.path.join(folder, ".write_test")
            with open(test_f, "w", encoding="utf-8") as f:
                f.write("1")
            os.remove(test_f)
            return os.path.join(folder, "services_backup.json")
        except Exception:
            continue
    return os.path.join(tempfile.gettempdir(), "wingame_services_backup.json")


def clean_service_image(raw_path: str) -> str:
    if not raw_path:
        return ""
    clean = raw_path.strip()
    if clean.startswith(r"\??\\"):
        clean = clean[4:]
    if clean.startswith('"'):
        end = clean.find('"', 1)
        if end != -1:
            clean = clean[1:end]
    else:
        parts = clean.split()
        if parts:
            clean = parts[0]
    return os.path.expandvars(clean)


class ServicesEngine:
    @staticmethod
    def get_all_services(filter_startup_only: bool = False) -> List[Dict[str, Any]]:
        """
        Retrieves all registered Windows Services from registry and active process mappings.
        """
        services = []
        base_path = r"SYSTEM\CurrentControlSet\Services"

        active_exes = set()
        for p in psutil.process_iter(["name"]):
            try:
                n = p.info.get("name")
                if n:
                    active_exes.add(n.lower())
            except Exception:
                pass

        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
                count = winreg.QueryInfoKey(key)[0]
                for i in range(count):
                    svc_name = winreg.EnumKey(key, i)
                    try:
                        with winreg.OpenKey(key, svc_name, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as sub:
                            try:
                                start_code, _ = winreg.QueryValueEx(sub, "Start")
                            except Exception:
                                continue

                            # Skip kernel/file-system drivers (Type 1, 2, 8) when scanning user-mode services
                            try:
                                svc_type, _ = winreg.QueryValueEx(sub, "Type")
                            except Exception:
                                svc_type = 0x10

                            if filter_startup_only and start_code not in (2,):
                                continue

                            try:
                                disp_name, _ = winreg.QueryValueEx(sub, "DisplayName")
                                if str(disp_name).startswith("@"):
                                    disp_name = svc_name
                            except Exception:
                                disp_name = svc_name

                            try:
                                desc, _ = winreg.QueryValueEx(sub, "Description")
                                if str(desc).startswith("@"):
                                    desc = ""
                            except Exception:
                                desc = ""

                            try:
                                raw_image, _ = winreg.QueryValueEx(sub, "ImagePath")
                                image_path = clean_service_image(str(raw_image))
                            except Exception:
                                image_path = ""

                            exe_name = os.path.basename(image_path).lower()
                            is_running = exe_name in active_exes if (exe_name and exe_name != "svchost.exe") else False
                            img_low = image_path.lower()
                            is_driver = (svc_type in (1, 2, 8)) or img_low.endswith(".sys")
                            is_third_party = (
                                not is_driver
                                and "system32" not in img_low
                                and "syswow64" not in img_low
                                and bool(image_path)
                            )

                            services.append({
                                "name": svc_name,
                                "display_name": str(disp_name or svc_name),
                                "description": str(desc or ""),
                                "image_path": image_path,
                                "start_type_code": int(start_code),
                                "start_type_name": START_TYPE_NAMES.get(int(start_code), "Unknown"),
                                "is_running": is_running,
                                "is_third_party": is_third_party,
                                "is_driver": is_driver,
                            })
                    except Exception:
                        continue
        except Exception as e:
            print(f"[ServicesEngine] Registry error: {e}")

        services.sort(key=lambda s: (not s["is_third_party"], s["start_type_code"] != 2, s["name"].lower()))
        return services

    @classmethod
    def is_protected_service(cls, svc: Dict[str, Any]) -> bool:
        """Returns True if a service belongs to anti-cheat, GPU/audio/network drivers, security, or core."""
        if svc.get("is_driver"):
            return True
        blob = " ".join([
            svc.get("name", ""),
            svc.get("display_name", ""),
            svc.get("image_path", ""),
        ]).lower()
        return any(kw in blob for kw in PROTECTED_SERVICE_KEYWORDS)

    @classmethod
    def get_auto_optimize_candidates(cls, services: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Finds safe Automatic-boot services (curated Windows bloat/telemetry + non-protected
        third-party services) that can safely be moved to Manual or Disabled.
        """
        if services is None:
            services = cls.get_all_services(filter_startup_only=False)

        candidates = []
        for s in services:
            if s.get("start_type_code") != 2:  # Only Automatic-start services
                continue
            if s.get("is_driver"):
                continue

            name_low = s["name"].lower()
            if name_low in _SAFE_WIN_LOWER:
                item = dict(s)
                item["opt_category"] = "Windows Bloat"
                item["opt_reason"] = _SAFE_WIN_LOWER[name_low]
                candidates.append(item)
            elif s.get("is_third_party") and not cls.is_protected_service(s):
                item = dict(s)
                item["opt_category"] = "Third-Party Auto"
                item["opt_reason"] = "Third-party app updater / background helper starting at boot"
                candidates.append(item)

        candidates.sort(key=lambda x: (x["opt_category"] != "Windows Bloat", x["display_name"].lower()))
        return candidates

    @classmethod
    def load_backup(cls) -> Dict[str, int]:
        path = _backup_file_path()
        if not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return {str(k): int(v) for k, v in data.items() if int(v) in START_CODE_TO_SC}
        except Exception:
            pass
        return {}

    @classmethod
    def save_backup_entries(cls, entries: Dict[str, int]) -> None:
        """Persists original start_type_code for modified services without overwriting older original values."""
        existing = cls.load_backup()
        for svc_name, orig_code in entries.items():
            if svc_name not in existing and orig_code in START_CODE_TO_SC:
                existing[svc_name] = int(orig_code)
        path = _backup_file_path()
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(existing, f, indent=2)
        except Exception:
            pass

    @classmethod
    def clear_backup(cls) -> None:
        path = _backup_file_path()
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass

    @classmethod
    def auto_optimize_services(cls, selected_services: List[Dict[str, Any]], target_mode: str = "demand") -> Dict[str, Any]:
        """
        Switches selected Automatic services to 'demand' (Manual) or 'disabled',
        automatically backing up their original start type so they can be restored anytime.
        """
        mode = "disabled" if target_mode == "disabled" else "demand"
        succeeded = []
        failed = []
        backup_map = {}

        for svc in selected_services:
            name = svc.get("name", "")
            orig_code = int(svc.get("start_type_code", 2))
            if not name:
                continue
            ok, msg = cls.set_service_start_type(name, mode=mode)
            if ok:
                succeeded.append(name)
                backup_map[name] = orig_code
            else:
                failed.append((name, msg))

        if backup_map:
            cls.save_backup_entries(backup_map)

        return {
            "mode": mode,
            "succeeded": succeeded,
            "failed": failed,
        }

    @classmethod
    def restore_backup(cls) -> Dict[str, Any]:
        """Restores all backed-up services back to their exact original Windows startup type."""
        backup = cls.load_backup()
        restored = []
        failed = []
        remaining = {}

        for svc_name, orig_code in backup.items():
            sc_mode = START_CODE_TO_SC.get(orig_code, "demand")
            ok, msg = cls.set_service_start_type(svc_name, mode=sc_mode)
            if ok:
                restored.append(svc_name)
            else:
                failed.append((svc_name, msg))
                remaining[svc_name] = orig_code

        if not remaining:
            cls.clear_backup()
        else:
            path = _backup_file_path()
            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(remaining, f, indent=2)
            except Exception:
                pass

        return {"restored": restored, "failed": failed}

    @staticmethod
    def stop_service(service_name: str) -> Tuple[bool, str]:
        """Stops a Windows service using sc.exe."""
        try:
            res = subprocess.run(
                ["sc.exe", "stop", service_name],
                capture_output=True, text=True, errors="replace", shell=False,
                **_hidden_subprocess_kwargs(),
            )
            if res.returncode == 0 or "STOP_PENDING" in res.stdout or "STOPPED" in res.stdout:
                return True, f"Service '{service_name}' stopped."
            return False, (res.stdout or res.stderr or "Requires Administrator privileges.").strip()
        except Exception as e:
            return False, str(e)

    @staticmethod
    def start_service(service_name: str) -> Tuple[bool, str]:
        """Starts a Windows service using sc.exe."""
        try:
            res = subprocess.run(
                ["sc.exe", "start", service_name],
                capture_output=True, text=True, errors="replace", shell=False,
                **_hidden_subprocess_kwargs(),
            )
            if res.returncode == 0 or "START_PENDING" in res.stdout or "RUNNING" in res.stdout:
                return True, f"Service '{service_name}' started."
            return False, (res.stdout or res.stderr or "Requires Administrator privileges.").strip()
        except Exception as e:
            return False, str(e)

    @staticmethod
    def set_service_start_type(service_name: str, mode: str = "disabled") -> Tuple[bool, str]:
        """
        Configures service startup type: 'auto', 'demand' (Manual), or 'disabled'.
        """
        m = mode.lower().strip()
        sc_mode = "disabled" if m == "disabled" else ("auto" if m in ("auto", "automatic") else "demand")
        friendly = {"auto": "Automatic", "demand": "Manual", "disabled": "Disabled"}[sc_mode]
        try:
            res = subprocess.run(
                ["sc.exe", "config", service_name, f"start={sc_mode}"],
                capture_output=True, text=True, errors="replace", shell=False,
                **_hidden_subprocess_kwargs(),
            )
            if res.returncode == 0 or "SUCCESS" in res.stdout:
                return True, f"Service '{service_name}' startup type changed to {friendly}."
            return False, (res.stdout or res.stderr or "Requires Administrator privileges.").strip()
        except Exception as e:
            return False, str(e)

    @classmethod
    def disable_service(cls, service_name: str) -> Tuple[bool, str]:
        """Convenience alias used by StartupView to disable a service at boot."""
        return cls.set_service_start_type(service_name, mode="disabled")
