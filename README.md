<div align="center">

<img src="docs/screenshots/Wingame-logo.png" alt="Wingame Logo" width="220" />

# Wingame

**Modern Windows 10/11 Gaming & Hardware Optimizer (`BETA-0.20A`)**

[![Windows](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](https://www.microsoft.com/windows)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PyQt6](https://img.shields.io/badge/UI-PyQt6-41CD52?style=for-the-badge&logo=qt&logoColor=white)](https://www.riverbankcomputing.com/software/pyqt/)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg?style=for-the-badge)](https://www.gnu.org/licenses/gpl-3.0)

[![Microsoft Store](https://img.shields.io/badge/Microsoft%20Store-Download-0078D4?style=for-the-badge&logo=microsoftstore&logoColor=white)](https://apps.microsoft.com/detail/9NCQNRZ9NKRR)
[![Website](https://img.shields.io/badge/Website-ez.websr.gg%2Fwingame-8B5CF6?style=for-the-badge&logo=googlechrome&logoColor=white)](https://ez.websr.gg/wingame/)
[![Live Stats](https://img.shields.io/badge/Live%20Stats-Online-10B981?style=for-the-badge&logo=statuspage&logoColor=white)](https://ez.websr.gg/wingame/stats/)

![Views](https://komarev.com/ghpvc/?username=VITTHEO-Wingame&label=VIEWS&color=8B5CF6&style=for-the-badge)
[![Downloads](https://img.shields.io/github/downloads/VITTHEO/Wingame/total?style=for-the-badge&color=10B981&logo=github)](https://github.com/VITTHEO/Wingame/releases)
[![Stars](https://img.shields.io/github/stars/VITTHEO/Wingame?style=for-the-badge&color=F59E0B&logo=github)](https://github.com/VITTHEO/Wingame/stargazers)

<br />

<a href="https://apps.microsoft.com/detail/9NCQNRZ9NKRR">
  <img src="https://get.microsoft.com/images/en-us%20dark.svg" alt="Get Wingame from Microsoft Store" width="220" />
</a>

<br />

*All-in-one gaming performance dashboard, Floating Mini HUD Overlay (FPS, 1% Low, FPS Curve), Windows App Debloater, zero-freeze kernel RAM cleaner, 50 reversible Windows tweaks, 1-click Services Auto-Optimizer, and 5-theme Bento UI.*

</div>

---

## 🎬 Demos

### Wingame — Presentation & Short 9x16

| Presentation (16:9) | Short (9:16) |
| :---: | :---: |
| [![Wingame Presentation](https://img.youtube.com/vi/7R1BejNScWg/hqdefault.jpg)](https://www.youtube.com/watch?v=7R1BejNScWg) | [![Wingame Short 9x16](https://img.youtube.com/vi/CXWxTwlHdJk/hqdefault.jpg)](https://www.youtube.com/shorts/CXWxTwlHdJk) |

## 📸 Screenshots

### Dashboard — Light & Dark Themes
<p align="center">
  <img src="docs/screenshots/dashboard_light.png" alt="Wingame Dashboard Light" width="49%" />
  <img src="docs/screenshots/dashboard_dark.png" alt="Wingame Dashboard Dark" width="49%" />
</p>

### Redesigned Game Booster & Library (Dark Theme)
<p align="center">
  <img src="docs/screenshots/game_booster.png" alt="Wingame Game Booster" width="90%" />
</p>

### 50 Reversible Windows Tweaks & Debloat (Purple Theme)
<p align="center">
  <img src="docs/screenshots/tweaks.png" alt="Wingame Windows Tweaks" width="90%" />
</p>

### Redesigned Bento RAM & Gaming Disk Cleaner (Dark Theme)
<p align="center">
  <img src="docs/screenshots/cleaner.png" alt="Wingame Cleaner" width="90%" />
</p>

### Windows App Debloater (Dark Theme)
<p align="center">
  <img src="docs/screenshots/debloater.png" alt="Wingame Windows App Debloater" width="90%" />
</p>

### Settings, Mini HUD Overlay Studio & 5 Live Themes (Light Theme)
<p align="center">
  <img src="docs/screenshots/settings.png" alt="Wingame Settings" width="90%" />
</p>

---

## ✨ Key Features (`BETA-0.20A`)

### 🖥️ Floating Mini HUD Overlay Studio (`Ctrl + Shift + O` — 100% Anti-Cheat Safe)
- **Zero DirectX/DLL Injection**: Works cleanly over Borderless / Windowed Fullscreen games (safe with Riot Vanguard, EAC & BattlEye) with reinforced Win32 **Always On Top (`HWND_TOPMOST`)** and **Click-Through (Non-Interactive)** enabled by default.
- **9 Live Toggleable Metrics**: **FPS**, **1% Low FPS**, **Real-Time FPS Curve**, **Frametime (ms)**, **CPU %**, **GPU % & Temp °C**, **RAM (Used / Total GB)**, **Ping (ms)** & **Clock**.
- **Full Live Customization**: **Horizontal Bar / Vertical Column** layouts, **Compact / Normal / Large** sizes, **5 instant snap positions** (`TL / TC / TR / BL / BR`), **Opacity (40–100%)**, and unlock-to-drag mode.

### 🗑️ Windows App Debloater (Sparkle / Winhance Style)
- **Async UWP Scanner & Uninstaller**: Scans installed preinstalled Windows bloatware off the UI thread with **`⚡ Select Safe Bloatware`**, category filters, and frameless confirmation dialog.
- **Built-In Safety Shield**: Automatically protects Microsoft Store, Wingame, Defender, OS Core, GPU/Audio drivers, Calculator, Photos & Xbox `GamingServices`.

### 📊 Real-Time Hardware Dashboard
- Live **CPU, GPU, RAM, OS, and Storage** cards with animated circular gauges and **60-second sparkline history graphs**.
- Live **NVIDIA GPU temperature (°C) & VRAM usage** telemetry (`nvidia-smi` / NVML).
- One-click **⚡ Quick** & **🚀 Deep** RAM clean buttons right on the Memory card.

### 🧠 Zero-Freeze Dual-Tier RAM Cleaner (WinMemoryCleaner Engine Port)
- **Non-Blocking Async Execution (`RamCleanWorker`)**: All `Quick Clean`, `Deep Purge`, and `Boost Gaming Now` purges run on dedicated background `QThread` workers — **0 UI freeze** (`~1.3 ms` click latency).
- **⚡ Quick Clean**: Lightweight Working Set trim + GC with zero disk I/O — safe to trigger mid-game without stuttering.
- **🚀 Deep Industrial Purge**: Direct Python port of [WinMemoryCleaner](https://github.com/IgorMundstein/WinMemoryCleaner)'s native NT kernel engine (`NtSetSystemInformation`) targeting all **7 Windows memory areas**:
  1. Working Sets (`MemoryEmptyWorkingSets` + per-process `EmptyWorkingSet`)
  2. System File Cache (`SystemFileCacheInformation` + `SetSystemFileCacheSize`)
  3. Modified Page List (`MemoryFlushModifiedList`)
  4. Standby List (Priorities 0–7 & Low Priority)
  5. Combined Page List (`SystemCombinePhysicalMemoryInformation`)
  6. Registry Cache (`SystemRegistryReconciliationInformation`)
  7. Modified File Cache (`DeviceIoControl` + `FlushFileBuffers`)
- Automated RAM cleaner triggers by **RAM % threshold** or **periodic timer** with animated toggle switches (`AnimatedToggleSwitch`).

### ⚡ 50 Reversible Windows Tweaks & Debloat
Inspired by **Sparkle**, **RyTuneX**, and **Winhance** — every tweak reads its live state from Windows and can be reverted cleanly:
- **🎮 Gaming (17)**: Ultimate Performance Power Plan, Game Mode, Disable Xbox GameDVR, HAGS, MMCSS High Priority, 1:1 Raw Mouse Aim, Disable Fullscreen Optimizations, Disable Multi-Plane Overlay (MPO), Foreground Game CPU Scheduling (`0x26`), Disable Xbox Game Bar Overlay & Controller Hooks, Disable PCIe Link State Power Management (ASPM), Disable USB Selective Suspend, Low-Latency Mouse & Keyboard Input Queue, Disable Windows Error Reporting & Freeze Popups, **Keep Kernel & GPU Drivers in RAM (`DisablePagingExecutive`)**, **GPU Driver TDR Timeout (10s Anti-Crash)**, **Disable Voice Call Auto-Volume Ducking**.
- **🔒 Privacy & Debloat (12)**: Disable Telemetry, Disable Ads & Silent Bloatware, Disable Bing Start Search, Disable Copilot & AI Recall, Disable UWP Background Apps, Disable Activity History, Disable Lock Screen Ads & Fun Facts, Disable Taskbar Widgets & News (WebView2), Disable Microsoft Edge Startup Boost & Background, **Disable Feedback & Rating Popups**, **Disable Location Tracking**, **Disable Search Box Highlights & Doodles**.
- **⚡ System & UI (13)**: Disable CPU Power Throttling, Classic Windows 10 Context Menu, Zero Menu Delay, Disable Sticky Keys Popups, Disable Hibernation, Disable NTFS Last-Access Writes, Disable Windows Fast Startup (Clean Boot), Disable Transparency & Blur Effects, Show File Extensions in Explorer, Enable 'End Task' in Taskbar Right-Click, Disable Window Minimize/Maximize Animations, **Disable Legacy NTFS 8.3 Short Filenames**, **Disable Aero Shake to Minimize**.
- **🌐 Network & Ping (8)**: Disable Network Throttling Index, Disable Nagle's Algorithm (`TCPNoDelay` / `TcpAckFrequency`), Disable P2P Delivery Optimization, Disable Negative DNS Caching, Remove 20% Windows QoS Bandwidth Reserve, Fast TCP Socket Recycling (`MaxUserPort` / `TcpTimedWaitDelay`), **Disable Wi-Fi Sense & Hotspot Reporting**, **Optimize Windows DNS & Host Resolution Priority**.
- Includes **🛡️ Windows System Restore Point** creation, **1-Click Gaming / Privacy Presets**, and **↩️ Revert All**.

### 🧹 Redesigned Bento RAM & Gaming Disk Cleaner
- **Single-Screen Bento Layout**: Live `88×88` RAM Engine side-by-side with Automated RAM Triggers and a symmetric `2 × 4` Gaming & Disk Cleaners grid.
- **🔍 Async Scan Junk & 🧹 Clean All Junk**: Scan reclaimable space in the background before purging **Windows Temp**, **DirectX / NVIDIA / AMD Shader Cache**, **Windows Update Download Cache**, **Prefetch**, **Recycle Bin**, **DNS Cache**, and **Explorer Shell**.

### 🎮 Game Booster, 1-Click Auto-Optimize Services & Auto-Killer
- **Game Booster**: Modern theme-aware library supporting **Steam, Riot Games, Epic Games & Local games** with crisp auto-cropped game icons, per-game CPU priority & RAM clean profiles, and a **Game Watcher ON / OFF** toggle.
- **⚡ 1-Click Auto-Optimize Services**: Interactive frameless preview dialog to safely switch non-essential Automatic-boot services to **Manual (Recommended)** or **Disabled**, with per-service **`Automatic / Manual / Disable`** buttons, **automatic JSON backup + 1-click `↩️ Restore`**, and a built-in **Safety Shield** protecting Windows Core, Defender, Audio, Network, GPU drivers, Xbox GamingServices, and Anti-Cheats (Vanguard, EAC, BattlEye).
- **Auto-Killer & Startup Manager**: Ultra-fast configurable background loop (default `250 ms`) with PID immunity, process-tree termination, automatic `explorer.exe` recovery, and full Startup entries management.

### 🎨 5 Live Themes, 60 FPS Page Transitions, Native Hotkeys & Crash Logger
- **5 Instant Themes & 60 FPS Transitions**: `☀️ Light`, `🌙 Dark`, `🟣 Purple`, `🟢 Mint`, `🔴 Red` with native Windows 11 DWM titlebar theming, silky fade + slide tab transitions (`AnimatedStackedWidget`), and a sliding Sidebar indicator pill.
- **Native Win32 Global Hotkeys** *(with instant Windows Toast notifications)*:
  - `Ctrl + Shift + R` — Deep Industrial RAM Purge
  - `Ctrl + Shift + Q` — Quick RAM Clean
  - `Ctrl + Shift + K` — Toggle Auto-Killer
  - `Ctrl + Shift + O` — Toggle Floating Mini HUD Overlay
- **🩺 Crash Logger & 1-Click Diagnostic Report**: Rotating logs in `%APPDATA%\VIT THEO\Wingame\logs\wingame.log` with **Open Logs** and **Copy Bug Report** buttons in **Settings**.
- **📊 Privacy-First Anonymous Stats**: Optional launch/online ping to [ez.websr.gg/wingame/stats](https://ez.websr.gg/wingame/stats/) (version, Windows edition, 2-letter country code, anonymous SHA-256 ID — zero IPs or personal data stored; 1-click opt-out in **Settings** and respects `DO_NOT_TRACK=1`).

---

## 🚀 Installation & Usage

### Option 1 — Microsoft Store (Signed & Auto-Updated)
<a href="https://apps.microsoft.com/detail/9NCQNRZ9NKRR">
  <img src="https://get.microsoft.com/images/en-us%20dark.svg" alt="Get Wingame from Microsoft Store" width="190" />
</a>

- Install directly from the **[Microsoft Store (`9NCQNRZ9NKRR`)](https://apps.microsoft.com/detail/9NCQNRZ9NKRR)**.
- Signed by Microsoft with automatic Store updates and standard-user (`asInvoker`) execution (no UAC prompt on startup).

### Option 2 — GitHub Windows Installer (Full Admin Kernel Features)
Download **`Wingame_Installer.exe`** from the [Latest Release (`BETA-0.20A`)](https://github.com/VITTHEO/Wingame/releases/latest) and run it:
- Installs cleanly to `C:\Program Files (x86)\VIT THEO\Wingame` (fast `--onedir` build with full Administrator kernel RAM purge & `HKLM` tweaks).
- Optional automatic Windows startup (`--minimized`), Desktop & Start Menu shortcuts, built-in Uninstaller, and **GitHub Update Checker**.

### Option 3 — Portable Edition
Download **`Wingame_Portable_BETA-0.20A.zip`** from the [Latest Release](https://github.com/VITTHEO/Wingame/releases/latest), extract, and run **`Wingame.exe`**.

### Option 4 — Run from Source
#### Prerequisites
- **Windows 10 / 11** (64-bit recommended)
- **Python 3.10+**

```bash
# 1. Clone the repository
git clone https://github.com/VITTHEO/Wingame.git
cd Wingame

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run Wingame (auto-requests Administrator privileges for full kernel RAM purge & tweaks)
python main.py
```
Or simply double-click **`lancer_wingames.bat`**.

> **Why Administrator privileges on the GitHub build?**
> Windows requires `SeProfileSingleProcessPrivilege` and `SeIncreaseQuotaPrivilege` for kernel-level Standby List & System File Cache purging, as well as `HKLM` Registry tweaks and `nvidia-smi` telemetry.

---

## 🙏 Credits & Open-Source Attribution

- **[WinMemoryCleaner](https://github.com/IgorMundstein/WinMemoryCleaner)** by **Igor Mundstein** (GPL-3.0) — The native NT memory purging engine in [`core/winmemorycleaner.py`](core/winmemorycleaner.py) is a direct Python port of WinMemoryCleaner's `ComputerService.cs`, `Constants.cs`, and `Structs.cs`.
- **[App-Stats-Tracker](https://github.com/VITTHEO/App-Stats-Tracker)** by **VITTHEO** (MIT) — Lightweight privacy-first anonymous analytics dashboard & Python SDK.

---

## 📄 License

This project is licensed under the **GNU General Public License v3.0 (GPL-3.0)** — see the [GNU GPL v3.0 license](https://www.gnu.org/licenses/gpl-3.0.html) for full details.
