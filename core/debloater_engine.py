"""
Wingame Windows App Debloater Engine (BETA-0.20A).
Inspired by Sparkle & Winhance: scans installed UWP / Microsoft Store packages
via PowerShell off the GUI thread, protects essential Windows/Store/Wingame/Driver
packages, and cleanly uninstalls user-selected bloatware with live progress.
"""

import json
import subprocess
import winreg
from PyQt6.QtCore import QThread, pyqtSignal

CREATE_NO_WINDOW = 0x08000000

# Packages that must NEVER be listed or removed (Store, Wingame, Core OS, Drivers, Frameworks)
PROTECTED_APPX_KEYWORDS = (
    "vittheo.wingame",
    "microsoft.windowsstore",
    "microsoft.storepurchaseapp",
    "microsoft.desktopappinstaller",
    "microsoft.sechealthui",
    "microsoft.windows.shellexperiencehost",
    "microsoft.windows.startmenuexperiencehost",
    "microsoft.windows.search",
    "microsoft.ui.xaml",
    "microsoft.vclibs",
    "microsoft.net.",
    "microsoft.windowsappruntime",
    "microsoft.directxruntime",
    "microsoft.services.store",
    "microsoft.aad.brokerplugin",
    "microsoft.accountscontrol",
    "microsoft.lockapp",
    "microsoft.creddialoghost",
    "microsoft.ecapp",
    "microsoft.windowsterminal",
    "microsoft.windows.cloudexperiencehost",
    "microsoft.windows.oobenetwork",
    "microsoft.windows.contentdeliverymanager",
    "microsoft.windows.assignedaccesslockapp",
    "microsoft.windows.apprep.chxapp",
    "microsoft.windows.peopleexperiencehost",
    "microsoft.windows.pinningconfirmationdialog",
    "microsoft.windows.sechealthui",
    "microsoft.windows.xgpuejectdialog",
    "microsoft.win32webviewhost",
    "microsoft.asynctextservice",
    "microsoft.bioenrollment",
    "microsoft.microsoftedge",
    "microsoft.gamingservices",
    "microsoft.xboxidentityprovider",
    "microsoft.windowscalculator",
    "microsoft.windows.photos",
    "microsoft.paint",
    "microsoft.windowsnotepad",
    "microsoft.screensketch",
    "microsoft.heifimageextension",
    "microsoft.hevcvideoextension",
    "microsoft.vp9videoextensions",
    "microsoft.webmediaextensions",
    "microsoft.webpimageextension",
    "microsoft.rawimageextension",
    "microsoft.av1videoextension",
    "microsoft.mpeg2videoextension",
    "nvidia",
    "amd",
    "advancedmicrodevices",
    "intel",
    "realtek",
    "dolby",
    "synaptics",
    "elan",
    "killer",
    "asus",
    "msi",
    "lenovo",
    "hp.",
    "dell",
)

# Curated catalog: Appx Package Name (lowercase) -> metadata
# safe=True means 100% safe to auto-select with "Select Safe Bloatware"
CURATED_APPX_CATALOG = {
    # --- Bloatware & News (Safe to Remove) ---
    "microsoft.549981c3f5f10": ("Cortana", "Bloatware & News", "Legacy Windows voice assistant (deprecated by Microsoft).", True),
    "microsoft.bingnews": ("Microsoft News (Bing)", "Bloatware & News", "Background news feed & taskbar ticker bloatware.", True),
    "microsoft.bingweather": ("MSN Weather (Bing)", "Bloatware & News", "Preinstalled weather widget app.", True),
    "microsoft.bingfinance": ("MSN Money / Finance", "Bloatware & News", "Preinstalled finance & stock news app.", True),
    "microsoft.bingsports": ("MSN Sports", "Bloatware & News", "Preinstalled sports news feed app.", True),
    "microsoft.bingsearch": ("Bing Web Search Extension", "Bloatware & News", "Bing web integration extension for Windows.", True),
    "microsoft.microsoftsolitairecollection": ("Microsoft Solitaire Collection", "Bloatware & News", "Preinstalled ad-supported card games bundle.", True),
    "microsoft.getstarted": ("Tips / Get Started", "Bloatware & News", "Windows onboarding tips & promo notifications.", True),
    "microsoft.gethelp": ("Get Help", "Bloatware & News", "Microsoft automated troubleshooting assistant.", True),
    "microsoft.windowsfeedbackhub": ("Feedback Hub", "Bloatware & News", "Telemetry & Windows diagnostic feedback app.", True),
    "microsoft.mixedreality.portal": ("Mixed Reality Portal", "Bloatware & News", "VR headset portal (unneeded for standard gaming).", True),
    "microsoft.microsoft3dviewer": ("3D Viewer", "Bloatware & News", "Legacy 3D model previewer.", True),
    "microsoft.print3d": ("Print 3D", "Bloatware & News", "Legacy 3D printing utility.", True),
    "microsoft.mspaint": ("Paint 3D", "Bloatware & News", "Legacy Paint 3D app (does not affect classic Paint).", True),
    "microsoft.windowsmaps": ("Windows Maps", "Bloatware & News", "Offline maps & location background service.", True),
    "microsoft.people": ("Microsoft People", "Bloatware & News", "Legacy Windows contacts integration app.", True),
    "microsoft.skypeapp": ("Skype", "Bloatware & News", "Preinstalled Skype UWP messenger.", True),
    "microsoft.copilot": ("Microsoft Copilot App", "Bloatware & News", "AI Copilot desktop companion app.", True),
    "microsoft.powerautomatedesktop": ("Power Automate Desktop", "Bloatware & News", "Enterprise automation app preinstalled on Win11.", True),
    "microsoftcorporationii.quickassist": ("Quick Assist", "Bloatware & News", "Remote desktop support tool.", True),
    "microsoft.windows.devhome": ("Windows Dev Home", "Bloatware & News", "Developer dashboard preinstalled on Win11.", True),
    "microsoftcorporationii.microsoftfamily": ("Microsoft Family Safety", "Bloatware & News", "Parental control companion app.", True),
    "microsoft.yourphone": ("Phone Link (Your Phone)", "Bloatware & News", "Android/iPhone sync daemon running in background.", True),
    "microsoft.wallet": ("Microsoft Pay / Wallet", "Bloatware & News", "Legacy Windows payment wallet.", True),
    "microsoft.windowscommunicationsapps": ("Mail & Calendar (Legacy)", "Bloatware & News", "Deprecated Windows Mail and Calendar app.", True),

    # --- Media & Social ---
    "clipchamp.clipchamp": ("Microsoft Clipchamp", "Media & Social", "Preinstalled cloud video editor.", True),
    "microsoft.zunevideo": ("Movies & TV", "Media & Social", "Preinstalled video store & player.", True),
    "microsoft.zunemusic": ("Windows Media Player / Groove", "Media & Social", "Default UWP media player.", False),
    "spotifyab.spotifymusic": ("Spotify (Store Promo)", "Media & Social", "Preinstalled Microsoft Store Spotify app.", False),
    "bytedancep.tiktok": ("TikTok (Store Promo)", "Media & Social", "Preinstalled social media shortcut.", True),
    "facebook.instagram": ("Instagram (Store Promo)", "Media & Social", "Preinstalled social media app.", True),
    "disney.37853fc22b2ce": ("Disney+ (Store Promo)", "Media & Social", "Preinstalled streaming promo app.", True),
    "amazonvideo.primevideo": ("Prime Video (Store Promo)", "Media & Social", "Preinstalled streaming promo app.", True),
    "4df9e0f8.netflix": ("Netflix (Store Promo)", "Media & Social", "Preinstalled streaming promo app.", False),

    # --- Microsoft & Office ---
    "microsoft.microsoftofficehub": ("Microsoft 365 (Office Hub)", "Microsoft & Office", "Web launcher & subscription promo hub for Office.", True),
    "microsoft.office.onenote": ("OneNote for Windows", "Microsoft & Office", "Preinstalled note-taking UWP app.", False),
    "microsoft.outlookforwindows": ("Outlook (New WebView2)", "Microsoft & Office", "New WebView2-based Outlook mail client.", False),
    "microsoft.todos": ("Microsoft To Do", "Microsoft & Office", "Task list companion app.", True),
    "msteams": ("Microsoft Teams (Personal)", "Microsoft & Office", "Preinstalled chat & meetings app.", False),
    "microsoftteams": ("Microsoft Teams (Win11 Chat)", "Microsoft & Office", "Preinstalled Win11 taskbar chat client.", True),
    "microsoft.microsoftstickynotes": ("Sticky Notes", "Microsoft & Office", "Desktop post-it notes app.", False),
    "microsoft.whiteboard": ("Microsoft Whiteboard", "Microsoft & Office", "Collaborative drawing canvas app.", True),

    # --- Gaming & Xbox (Optional — NEVER auto-selected in Safe Bloatware!) ---
    "microsoft.gamingapp": ("Xbox App", "Gaming & Xbox", "Required only if you use Xbox Game Pass PC.", False),
    "microsoft.xboxgamingoverlay": ("Xbox Game Bar", "Gaming & Xbox", "Overlay & capture bar (can cause FPS overhead).", False),
    "microsoft.xboxgameoverlay": ("Xbox Game Overlay", "Gaming & Xbox", "Xbox overlay runtime helper.", False),
    "microsoft.xboxspeechtotextoverlay": ("Xbox Speech-to-Text Overlay", "Gaming & Xbox", "Accessibility voice overlay for Xbox.", False),
    "microsoft.xbox.tcui": ("Xbox Live In-Game Experience", "Gaming & Xbox", "Xbox Live social overlay inside Store games.", False),

    # --- System Extras (Optional) ---
    "microsoft.windowsalarms": ("Clock & Alarms", "System Extras", "Timer, focus sessions & alarms app.", False),
    "microsoft.windowssoundrecorder": ("Sound Recorder", "System Extras", "Basic microphone audio recorder.", False),
    "microsoft.windowscamera": ("Windows Camera", "System Extras", "Webcam capture app.", False),
    "microsoft.bingtranslator": ("Bing Translator", "System Extras", "Preinstalled translator app.", True),
}


def is_protected_appx(name: str, is_framework: bool = False, non_removable: bool = False) -> bool:
    if is_framework or non_removable:
        return True
    low = (name or "").strip().lower()
    if not low:
        return True
    return any(k in low for k in PROTECTED_APPX_KEYWORDS)


class DebloaterEngine:
    @staticmethod
    def _scan_packages_via_registry() -> list[dict]:
        """Fast fallback reading installed Appx packages directly from HKCU Repository."""
        pkgs = []
        reg_path = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path, 0, winreg.KEY_READ) as root_k:
                idx = 0
                while True:
                    try:
                        full_name = winreg.EnumKey(root_k, idx)
                        idx += 1
                    except OSError:
                        break
                    # PackageFullName format: Name_Version_Arch_ResourceId_PublisherId
                    parts = full_name.split("_")
                    if len(parts) >= 2:
                        pkgs.append({
                            "Name": parts[0],
                            "PackageFullName": full_name,
                            "Version": parts[1],
                            "Publisher": "",
                        })
        except Exception:
            pass
        return pkgs

    @staticmethod
    def scan_installed_apps() -> list[dict]:
        """Scans installed removable UWP/Store apps and enriches them with safety metadata."""
        ps_cmd = (
            "Get-AppxPackage | Where-Object { -not $_.IsFramework -and -not $_.NonRemovable } "
            "| Select-Object Name, PackageFullName, Version, Publisher "
            "| ConvertTo-Json -Compress"
        )
        parsed = []
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=25,
                creationflags=CREATE_NO_WINDOW,
            )
            raw = (proc.stdout or "").strip()
            if raw:
                data = json.loads(raw)
                parsed = [data] if isinstance(data, dict) else (data if isinstance(data, list) else [])
        except Exception:
            parsed = []

        if not parsed:
            parsed = DebloaterEngine._scan_packages_via_registry()
        if not parsed:
            return []

        results = []
        seen = set()
        for item in parsed:
            name = str(item.get("Name", "")).strip()
            full_name = str(item.get("PackageFullName", "")).strip()
            version = str(item.get("Version", "")).strip()
            if not name or not full_name:
                continue
            low = name.lower()
            if low in seen or is_protected_appx(low):
                continue
            seen.add(low)

            if low in CURATED_APPX_CATALOG:
                display, category, desc, safe = CURATED_APPX_CATALOG[low]
                results.append({
                    "name": name,
                    "full_name": full_name,
                    "display_name": display,
                    "category": category,
                    "description": desc,
                    "safe": safe,
                    "version": version,
                    "curated": True,
                })
            else:
                # Include non-Microsoft third-party Store bloatware or optional extras cleanly
                if low.startswith("microsoft.windows.") or low.startswith("windows."):
                    continue
                pretty = name.split(".")[-1] if "." in name else name
                results.append({
                    "name": name,
                    "full_name": full_name,
                    "display_name": pretty,
                    "category": "System Extras",
                    "description": f"Installed Microsoft Store package ({name}).",
                    "safe": False,
                    "version": version,
                    "curated": False,
                })

        # Sort: Curated Safe Bloatware first -> Curated Optional -> Other Extras, alphabetical inside each
        results.sort(key=lambda x: (0 if x["safe"] else (1 if x["curated"] else 2), x["category"], x["display_name"].lower()))
        return results

    @staticmethod
    def remove_appx_package(full_name: str) -> tuple[bool, str]:
        """Removes a single UWP package safely via PowerShell."""
        clean_full = (full_name or "").strip().replace("'", "''")
        if not clean_full:
            return False, "Empty package name."
        if is_protected_appx(clean_full):
            return False, "Blocked by Wingame Safety Shield (protected system package)."

        ps_cmd = f"Remove-AppxPackage -Package '{clean_full}' -ErrorAction Stop"
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=35,
                creationflags=CREATE_NO_WINDOW,
            )
            if proc.returncode == 0:
                return True, "Removed cleanly"
            err = (proc.stderr or proc.stdout or "Removal failed").strip().splitlines()
            return False, err[0][:140] if err else "Removal failed"
        except Exception as e:
            return False, str(e)[:140]


class DebloatScanWorker(QThread):
    finished_apps = pyqtSignal(list)

    def run(self):
        apps = DebloaterEngine.scan_installed_apps()
        self.finished_apps.emit(apps)


class DebloatRemoveWorker(QThread):
    progress = pyqtSignal(int, int, str, bool, str)  # done, total, display_name, ok, msg
    finished_all = pyqtSignal(int, int)              # removed_ok, failed_count

    def __init__(self, packages: list[dict], parent=None):
        super().__init__(parent)
        self.packages = list(packages)

    def run(self):
        ok_count = 0
        fail_count = 0
        total = len(self.packages)
        for idx, pkg in enumerate(self.packages, start=1):
            ok, msg = DebloaterEngine.remove_appx_package(pkg.get("full_name", ""))
            if ok:
                ok_count += 1
            else:
                fail_count += 1
            self.progress.emit(idx, total, pkg.get("display_name", pkg.get("name", "")), ok, msg)
        self.finished_all.emit(ok_count, fail_count)
