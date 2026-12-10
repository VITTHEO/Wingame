r"""
Wingame Modern Windows Installer (BETA-0.20A)
Installs Wingame (--onedir build) to C:\Program Files (x86)\VIT THEO\Wingame,
registers Windows auto-startup, creates Desktop & Start Menu shortcuts, and registers an Uninstaller.
"""

import os
import sys
import ctypes
import shutil
import winreg
import zipfile
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP_NAME = "Wingame"
APP_VERSION = "BETA-0.20A"
PUBLISHER = "VIT THEO"
DEFAULT_INSTALL_DIR = r"C:\Program Files (x86)\VIT THEO\Wingame"
EXE_NAME = "Wingame.exe"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin():
    try:
        if getattr(sys, "frozen", False):
            exe = sys.executable
            params = " ".join(f'"{a}"' if " " in a else a for a in sys.argv[1:])
        else:
            exe = sys.executable
            params = f'"{os.path.abspath(sys.argv[0])}"'
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
        if ret > 32:
            sys.exit(0)
    except Exception:
        pass


def resource_path(rel_path: str) -> str:
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, rel_path)


def create_shortcut(shortcut_path: str, target_exe: str, working_dir: str, icon_path: str, desc: str = ""):
    os.makedirs(os.path.dirname(shortcut_path), exist_ok=True)
    ps = (
        f'$s = (New-Object -COM WScript.Shell).CreateShortcut("{shortcut_path}");'
        f'$s.TargetPath = "{target_exe}";'
        f'$s.WorkingDirectory = "{working_dir}";'
        f'$s.IconLocation = "{icon_path}";'
        f'$s.Description = "{desc}";'
        f'$s.Save()'
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        capture_output=True,
        creationflags=NO_WINDOW,
        timeout=10,
    )


def apply_dark_titlebar(root: tk.Tk):
    try:
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        if not hwnd:
            hwnd = root.winfo_id()
        dwmapi = ctypes.windll.dwmapi
        dark = ctypes.c_int(1)
        dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark))
        caption = ctypes.c_uint32(0x0020110B)  # #0B1120 in BGR
        dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
    except Exception:
        pass


class WingameInstallerApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} Installer ({APP_VERSION})")
        self.root.geometry("560x470")
        self.root.resizable(False, False)
        self.root.configure(bg="#0B1120")

        # Center on screen
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"560x470+{(sw - 560) // 2}+{(sh - 470) // 2}")

        # Window Icon
        ico_path = resource_path("Wingame-logo.ico")
        if os.path.exists(ico_path):
            try:
                self.root.iconbitmap(ico_path)
            except Exception:
                pass

        apply_dark_titlebar(self.root)

        self.install_dir = tk.StringVar(value=DEFAULT_INSTALL_DIR)
        self.var_startup = tk.BooleanVar(value=True)
        self.var_desktop = tk.BooleanVar(value=True)
        self.var_startmenu = tk.BooleanVar(value=True)
        self.var_launch = tk.BooleanVar(value=True)
        self.installing = False
        self.finished = False

        self._build_ui()

    def _build_ui(self):
        bg = "#0B1120"
        card_bg = "#111827"
        border = "#1F2937"
        fg = "#F8FAFC"
        sub_fg = "#94A3B8"
        accent = "#3B82F6"

        # Header
        hdr = tk.Frame(self.root, bg=bg)
        hdr.pack(fill="x", padx=28, pady=(22, 12))

        self._logo_photo = None
        logo_png = resource_path("Wingame-logo.png")
        if os.path.exists(logo_png):
            try:
                img = tk.PhotoImage(file=logo_png)
                # Downscale to ~56px cleanly
                factor = max(1, img.width() // 56)
                self._logo_photo = img.subsample(factor, factor)
                lbl_logo = tk.Label(hdr, image=self._logo_photo, bg=bg, bd=0)
                lbl_logo.pack(side="left", padx=(0, 14))
            except Exception:
                pass

        title_col = tk.Frame(hdr, bg=bg)
        title_col.pack(side="left", fill="x", expand=True)
        tk.Label(
            title_col, text=f"{APP_NAME} Setup",
            font=("Segoe UI", 19, "bold"), fg=fg, bg=bg, anchor="w"
        ).pack(fill="x")
        tk.Label(
            title_col, text=f"{PUBLISHER}  •  Version {APP_VERSION}  •  Windows 10/11 Optimizer",
            font=("Segoe UI", 9), fg=sub_fg, bg=bg, anchor="w"
        ).pack(fill="x")

        # Main Card
        card = tk.Frame(self.root, bg=card_bg, highlightbackground=border, highlightthickness=1)
        card.pack(fill="both", expand=True, padx=28, pady=(4, 16))

        # Destination Directory
        tk.Label(
            card, text="INSTALLATION FOLDER",
            font=("Segoe UI", 8, "bold"), fg="#64748B", bg=card_bg, anchor="w"
        ).pack(fill="x", padx=18, pady=(16, 4))

        path_row = tk.Frame(card, bg=card_bg)
        path_row.pack(fill="x", padx=18, pady=(0, 14))

        self.entry_dir = tk.Entry(
            path_row, textvariable=self.install_dir,
            font=("Segoe UI", 10), bg="#1E293B", fg=fg, insertbackground=fg,
            relief="flat", highlightbackground="#334155", highlightthickness=1
        )
        self.entry_dir.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

        self.btn_browse = tk.Button(
            path_row, text="Browse...", command=self._browse_dir,
            font=("Segoe UI", 9, "bold"), bg="#1E293B", fg=fg,
            activebackground="#334155", activeforeground=fg,
            relief="flat", padx=12, pady=5, cursor="hand2"
        )
        self.btn_browse.pack(side="right")

        # Separator
        tk.Frame(card, bg=border, height=1).pack(fill="x", padx=18, pady=(0, 12))

        # Options
        tk.Label(
            card, text="OPTIONS",
            font=("Segoe UI", 8, "bold"), fg="#64748B", bg=card_bg, anchor="w"
        ).pack(fill="x", padx=18, pady=(0, 6))

        cb_opts = dict(
            bg=card_bg, fg=fg, selectcolor="#1E293B",
            activebackground=card_bg, activeforeground=fg,
            font=("Segoe UI", 10), anchor="w", cursor="hand2", bd=0, highlightthickness=0
        )

        self.chk_startup = tk.Checkbutton(
            card, text="  Start Wingame automatically with Windows (minimized)",
            variable=self.var_startup, **cb_opts
        )
        self.chk_startup.pack(fill="x", padx=18, pady=3)

        self.chk_desktop = tk.Checkbutton(
            card, text="  Create Desktop shortcut",
            variable=self.var_desktop, **cb_opts
        )
        self.chk_desktop.pack(fill="x", padx=18, pady=3)

        self.chk_startmenu = tk.Checkbutton(
            card, text="  Create Start Menu shortcut (VIT THEO\\Wingame)",
            variable=self.var_startmenu, **cb_opts
        )
        self.chk_startmenu.pack(fill="x", padx=18, pady=3)

        self.chk_launch = tk.Checkbutton(
            card, text="  Launch Wingame after installation",
            variable=self.var_launch, **cb_opts
        )
        self.chk_launch.pack(fill="x", padx=18, pady=3)

        # Progress section
        prog_box = tk.Frame(card, bg=card_bg)
        prog_box.pack(fill="x", side="bottom", padx=18, pady=(10, 16))

        self.lbl_status = tk.Label(
            prog_box, text="Ready to install Wingame (fast native folder installation).",
            font=("Segoe UI", 9), fg=sub_fg, bg=card_bg, anchor="w"
        )
        self.lbl_status.pack(fill="x", pady=(0, 6))

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Wingame.Horizontal.TProgressbar",
            troughcolor="#1E293B",
            background=accent,
            bordercolor="#1E293B",
            lightcolor=accent,
            darkcolor=accent,
            thickness=10,
        )
        self.progress = ttk.Progressbar(
            prog_box, style="Wingame.Horizontal.TProgressbar",
            orient="horizontal", mode="determinate", maximum=100
        )
        self.progress.pack(fill="x")

        # Footer Buttons
        foot = tk.Frame(self.root, bg=bg)
        foot.pack(fill="x", padx=28, pady=(0, 20))

        self.btn_cancel = tk.Button(
            foot, text="Cancel", command=self.root.destroy,
            font=("Segoe UI", 10, "bold"), bg="#1E293B", fg=sub_fg,
            activebackground="#334155", activeforeground=fg,
            relief="flat", padx=18, pady=7, cursor="hand2"
        )
        self.btn_cancel.pack(side="left")

        self.btn_install = tk.Button(
            foot, text="🚀 Install Wingame", command=self._start_install,
            font=("Segoe UI", 10, "bold"), bg=accent, fg="#FFFFFF",
            activebackground="#2563EB", activeforeground="#FFFFFF",
            relief="flat", padx=22, pady=7, cursor="hand2"
        )
        self.btn_install.pack(side="right")

    def _browse_dir(self):
        chosen = filedialog.askdirectory(initialdir=self.install_dir.get(), title="Select Installation Folder")
        if chosen:
            self.install_dir.set(os.path.normpath(chosen))

    def _set_progress(self, pct: float, status: str):
        self.root.after(0, lambda: (
            self.progress.configure(value=pct),
            self.lbl_status.configure(text=status)
        ))

    def _start_install(self):
        if self.finished:
            if self.var_launch.get():
                exe_path = os.path.join(self.install_dir.get(), EXE_NAME)
                if os.path.exists(exe_path):
                    try:
                        subprocess.Popen([exe_path], cwd=self.install_dir.get())
                    except Exception:
                        pass
            self.root.destroy()
            return

        if self.installing:
            return

        target_dir = self.install_dir.get().strip()
        if not target_dir:
            messagebox.showerror("Error", "Please select a valid installation folder.")
            return

        payload_zip = resource_path("wingame_payload.zip")
        if not os.path.exists(payload_zip):
            messagebox.showerror("Missing Payload", f"Installer payload not found:\n{payload_zip}")
            return

        self.installing = True
        self.btn_install.configure(state="disabled", text="Installing...")
        self.btn_browse.configure(state="disabled")
        self.entry_dir.configure(state="disabled")
        self.btn_cancel.configure(state="disabled")

        threading.Thread(target=self._run_install, args=(target_dir, payload_zip), daemon=True).start()

    def _run_install(self, target_dir: str, payload_zip: str):
        try:
            # 1. Stop any running Wingame instance so files can be updated cleanly
            self._set_progress(5, "Closing any running Wingame instances...")
            subprocess.run(["taskkill", "/F", "/IM", EXE_NAME], capture_output=True, creationflags=NO_WINDOW)

            # 2. Prepare destination folder
            self._set_progress(10, f"Preparing {target_dir}...")
            os.makedirs(target_dir, exist_ok=True)

            # 3. Extract --onedir payload with smooth progress
            with zipfile.ZipFile(payload_zip, "r") as zf:
                members = zf.infolist()
                total = max(1, len(members))
                for idx, member in enumerate(members, start=1):
                    zf.extract(member, target_dir)
                    if idx % 10 == 0 or idx == total:
                        pct = 10 + (idx / total) * 70.0
                        self._set_progress(pct, f"Extracting files ({idx}/{total})...")

            exe_path = os.path.join(target_dir, EXE_NAME)
            ico_dst = os.path.join(target_dir, "Wingame-logo.ico")
            ico_src = resource_path("Wingame-logo.ico")
            if os.path.exists(ico_src):
                shutil.copy2(ico_src, ico_dst)
            icon_for_shortcut = ico_dst if os.path.exists(ico_dst) else exe_path

            # 4. Create bulletproof self-elevating uninstaller (.ps1 + .bat) & register Windows Uninstall entry
            self._set_progress(85, "Creating uninstaller & Windows registry entry...")
            uninst_ps1 = os.path.join(target_dir, "Uninstall_Wingame.ps1")
            uninst_bat = os.path.join(target_dir, "Uninstall_Wingame.bat")
            parent_dir = os.path.dirname(target_dir.rstrip("\\/"))
            ps_target = target_dir.replace("'", "''")
            ps_parent = parent_dir.replace("'", "''")
            ps_pub = PUBLISHER.replace("'", "''")
            ps_app = APP_NAME.replace("'", "''")

            with open(uninst_ps1, "w", encoding="utf-8") as f:
                f.write(
                    "Start-Sleep -Milliseconds 700\n"
                    "Stop-Process -Name 'Wingame' -Force -ErrorAction SilentlyContinue\n"
                    "Start-Sleep -Seconds 1\n"
                    "schtasks /Delete /TN 'Wingame AutoStart' /F 2>$null | Out-Null\n"
                    "Remove-ItemProperty -Path 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run' -Name 'Wingame' -ErrorAction SilentlyContinue\n"
                    "Remove-Item -Path 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\Wingame' -Force -ErrorAction SilentlyContinue\n"
                    "Remove-Item -Path 'HKLM:\\SOFTWARE\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\Wingame' -Force -ErrorAction SilentlyContinue\n"
                    f"$desk1 = Join-Path ([Environment]::GetFolderPath('Desktop')) '{ps_app}.lnk'\n"
                    f"$desk2 = Join-Path $env:PUBLIC 'Desktop\\{ps_app}.lnk'\n"
                    f"$sm = Join-Path $env:ProgramData 'Microsoft\\Windows\\Start Menu\\Programs\\{ps_pub}'\n"
                    "Remove-Item -LiteralPath $desk1 -Force -ErrorAction SilentlyContinue\n"
                    "Remove-Item -LiteralPath $desk2 -Force -ErrorAction SilentlyContinue\n"
                    "Remove-Item -LiteralPath $sm -Recurse -Force -ErrorAction SilentlyContinue\n"
                    f"$target = '{ps_target}'\n"
                    "for ($i = 0; $i -lt 5; $i++) {\n"
                    "    if (Test-Path -LiteralPath $target) {\n"
                    "        Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction SilentlyContinue\n"
                    "        Start-Sleep -Milliseconds 600\n"
                    "    }\n"
                    "}\n"
                    f"$parent = '{ps_parent}'\n"
                    "if ((Test-Path -LiteralPath $parent) -and (@(Get-ChildItem -LiteralPath $parent -Force).Count -eq 0)) {\n"
                    "    Remove-Item -LiteralPath $parent -Force -ErrorAction SilentlyContinue\n"
                    "}\n"
                    "Add-Type -AssemblyName System.Windows.Forms\n"
                    "if (-not (Test-Path -LiteralPath $target)) {\n"
                    "    [System.Windows.Forms.MessageBox]::Show('Wingame and all its files have been completely uninstalled.', 'Wingame Uninstaller', 'OK', 'Information') | Out-Null\n"
                    "} else {\n"
                    "    [System.Windows.Forms.MessageBox]::Show('Some files could not be removed because they are still in use. Please restart and delete: ' + $target, 'Wingame Uninstaller', 'OK', 'Warning') | Out-Null\n"
                    "}\n"
                    "Remove-Item -LiteralPath $MyInvocation.MyCommand.Path -Force -ErrorAction SilentlyContinue\n"
                )

            with open(uninst_bat, "w", encoding="utf-8") as f:
                f.write(
                    "@echo off\n"
                    "title Uninstall Wingame\n"
                    "net session >nul 2>&1\n"
                    "if %errorlevel% neq 0 (\n"
                    "    powershell -NoProfile -Command \"Start-Process -FilePath '%~f0' -Verb RunAs\"\n"
                    "    exit /b\n"
                    ")\n"
                    "copy /Y \"%~dp0Uninstall_Wingame.ps1\" \"%TEMP%\\Wingame_Cleanup.ps1\" >nul\n"
                    "cd /d \"%TEMP%\"\n"
                    "start \"\" /B powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"%TEMP%\\Wingame_Cleanup.ps1\"\n"
                    "exit /b\n"
                )

            try:
                uninst_key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Wingame"
                with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, uninst_key, 0, winreg.KEY_SET_VALUE) as k:
                    winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, f"{APP_NAME} ({APP_VERSION})")
                    winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
                    winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
                    winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, target_dir)
                    winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, icon_for_shortcut)
                    winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ, f'"{uninst_bat}"')
                    winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
                    winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
            except Exception:
                pass

            # 5. Register Windows Auto-Startup (minimized)
            if self.var_startup.get():
                self._set_progress(90, "Configuring Windows auto-startup...")
                try:
                    run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
                    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as k:
                        winreg.SetValueEx(k, "Wingame", 0, winreg.REG_SZ, f'"{exe_path}" --minimized')
                except Exception:
                    pass
                # Also create an elevated Scheduled Task so Wingame starts silently with Admin rights at logon
                try:
                    subprocess.run(
                        [
                            "schtasks", "/Create",
                            "/TN", "Wingame AutoStart",
                            "/TR", f'"{exe_path}" --minimized',
                            "/SC", "ONLOGON",
                            "/RL", "HIGHEST",
                            "/F"
                        ],
                        capture_output=True,
                        creationflags=NO_WINDOW,
                        timeout=10,
                    )
                except Exception:
                    pass

            # 6. Shortcuts
            if self.var_desktop.get():
                self._set_progress(94, "Creating Desktop shortcut...")
                desktop = os.path.join(os.path.expanduser("~"), "Desktop")
                create_shortcut(
                    os.path.join(desktop, f"{APP_NAME}.lnk"),
                    exe_path, target_dir, icon_for_shortcut,
                    "Wingame - Windows Gaming & Hardware Optimizer"
                )

            if self.var_startmenu.get():
                self._set_progress(97, "Creating Start Menu shortcut...")
                sm_dir = os.path.join(
                    os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
                    "Microsoft", "Windows", "Start Menu", "Programs", PUBLISHER
                )
                create_shortcut(
                    os.path.join(sm_dir, f"{APP_NAME}.lnk"),
                    exe_path, target_dir, icon_for_shortcut,
                    "Wingame - Windows Gaming & Hardware Optimizer"
                )

            self._set_progress(100, f"✓ Wingame successfully installed to {target_dir}!")
            self.root.after(0, self._on_install_success)
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._on_install_error(err))

    def _on_install_success(self):
        self.installing = False
        self.finished = True
        self.lbl_status.configure(fg="#34D399")
        self.btn_install.configure(state="normal", text="✓ Finish", bg="#10B981", activebackground="#059669")
        self.btn_cancel.configure(state="normal", text="Close")

    def _on_install_error(self, err: str):
        self.installing = False
        self.lbl_status.configure(text=f"⚠ Installation error: {err}", fg="#F87171")
        self.btn_install.configure(state="normal", text="Retry Install")
        self.btn_browse.configure(state="normal")
        self.entry_dir.configure(state="normal")
        self.btn_cancel.configure(state="normal")
        messagebox.showerror("Installation Failed", f"Could not complete installation:\n\n{err}")

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    if not is_admin() and "--no-uac" not in sys.argv:
        relaunch_as_admin()
    WingameInstallerApp().run()
