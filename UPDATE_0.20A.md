# 🚀 Wingame — Update `BETA-0.20A` (Official Release Notes & Changelog)

**Version**: `BETA-0.20A` (`0.20.0.0` on Microsoft Store)  
**Publisher**: `VIT THEO`  
**Microsoft Store**: [Get Wingame® on Microsoft Store (`9NCQNRZ9NKRR`)](https://apps.microsoft.com/detail/9NCQNRZ9NKRR)  
**GitHub Repository**: `https://github.com/VITTHEO/Wingame`  
**Official Website**: `https://ez.websr.gg/wingame/`  
**Live Stats Dashboard**: `https://ez.websr.gg/wingame/stats/`  
**License**: GNU GPL-3.0

---

## 📋 What's New in `BETA-0.20A` (English)

### ✨ Major New Features & Full Bento UI Expansion
- **🖥️ Floating Mini HUD Overlay Studio (100% Anti-Cheat Safe — `ui/overlay_hud.py`, `core/fps_engine.py`)**:
  - **Zero DirectX/DLL Injection**: Works cleanly over Borderless / Windowed Fullscreen games (100% safe with Riot Vanguard, Easy Anti-Cheat, BattlEye & FACEIT) with reinforced Win32 **`HWND_TOPMOST`** Z-order enforcement (`Always On Top` ON by default, never steals focus).
  - **Non-Interactive Click-Through by Default (`WS_EX_TRANSPARENT`)**: Mouse clicks pass straight into your game automatically; toggle Click-Through OFF anytime in Settings or System Tray to drag freely, or use **5 instant snap positions** (`↖ TL`, `⬆ TC`, `↗ TR`, `↙ BL`, `↘ BR`).
  - **Live FPS, 1% Low, Frametime (ms) & Real-Time FPS Curve**: Hybrid ETW `Microsoft-Windows-DXGI` Present telemetry (PresentMon-style in Admin mode) + native DWM fallback, plus an antialiased live FPS sparkline graph.
  - **Full Live Customization (9 Toggleable Metrics)**: Independently toggle **FPS**, **1% Low**, **FPS Curve**, **Frametime**, **CPU %**, **GPU % & Temp °C**, **RAM (Used / Total GB)**, **Ping (ms)**, and **Clock** — plus **Horizontal Bar / Vertical Column** layout, **Compact / Normal / Large** scale, **Opacity (40–100%)**, Dashboard quick button, and new global hotkey **`Ctrl + Shift + O`**.
- **🗑️ Windows App Debloater (`core/debloater_engine.py`, `ui/views/debloater_view.py`)**:
  - Dedicated Bento tab inspired by Sparkle & Winhance to scan and cleanly uninstall preinstalled Windows UWP bloatware asynchronously (zero UI freeze, with Registry fallback).
  - **Built-In Safety Shield**: Automatically protects Microsoft Store, Wingame (`VITTHEO.Wingame`), Windows Security/Defender, OS Core, GPU/Audio drivers, Calculator, Photos & Xbox `GamingServices`.
  - Includes **`⚡ Select Safe Bloatware`**, category filters (`Safe Bloatware`, `Bloatware & News`, `Media & Social`, `Office`, `Xbox`, `Extras`), frameless confirmation dialog, and live background removal progress.
- **🎨 Unified 5-Theme Bento Redesign (`Startup`, `Auto-Killer` & `Settings`)**:
  - Extended Wingame's clean Bento visual language to **Startup Manager** (segmented `Startup Apps / Boot Services` switcher, themed badges), **Auto-Killer** (unified Bento control bar + 2-column Targets / Kill Feed split), and **Settings** (2-column Bento grid with **Mini HUD Overlay Studio** & full-width **4-shortcut Hotkeys bar**).
  - Eliminated all remaining hardcoded light-mode colors across all 5 live themes (`Light`, `Dark`, `Purple`, `Mint`, `Red`).

---

## 📋 Nouveautés de la `BETA-0.20A` (Français)

### ✨ Nouveautés majeures & Refonte Bento complète
- **🖥️ Mini HUD Overlay Studio (100 % Anti-Cheat Safe — `Ctrl + Shift + O`)** :
  - **Zéro injection DirectX/DLL** : s'affiche proprement par-dessus tes jeux en **Fenêtré plein écran (Borderless)** avec renforcement Win32 **`Always On Top` (`HWND_TOPMOST`)** activé par défaut (100 % safe face à Riot Vanguard, EAC et BattlEye).
  - **Non-interagissable par défaut (`Click-Through`)** : la souris passe à travers automatiquement en jeu ; **5 positions rapides en 1 clic** (`↖ TL`, `⬆ TC`, `↗ TR`, `↙ BL`, `↘ BR`) ou déverrouillage libre depuis Settings / System Tray.
  - **FPS, 1% Low, Frametime (ms) & Courbe de FPS en direct** : moteur hybride ETW DXGI (style PresentMon en Admin) + fallback DWM natif, avec courbe antialiasée en direct.
  - **Personnalisation complète en direct** : active/désactive indépendamment **FPS**, **1% Low**, **Courbe FPS**, **Frametime**, **CPU %**, **GPU % & Temp °C**, **RAM (Utilisée / Max Go)**, **Ping (ms)** et **Horloge**, plus **Barre Horizontale / Colonne Verticale**, **3 tailles** (`Compact / Normal / Large`) et **Opacité (`40–100 %`)**.
- **🗑️ Windows App Debloater (style Sparkle / Winhance)** :
  - Nouvel onglet Bento pour scanner en arrière-plan (zéro freeze) et désinstaller proprement les bloatwares Windows préinstallés.
  - **Bouclier de protection intégré** : Microsoft Store, Wingame, Defender, OS Core, pilotes GPU/Audio, Calculatrice, Photos et `GamingServices` restent protégés.
  - Bouton **`⚡ Select Safe Bloatware`**, filtres par catégorie, confirmation sans bordure et barre de progression en direct.
- **🎨 Refonte Bento 5 thèmes sur `Startup`, `Auto-Killer` & `Settings`** :
  - Harmonisation complète avec le style Bento du Cleaner, zéro couleur claire codée en dur sur les 5 thèmes, et nouvelle grille **Settings Bento 2 colonnes**.

---

## 🔐 Verified SHA-256 Checksums (`BETA-0.20A`)

```text
575FC116AA675F582368F909ADB290179DAE53FF4033D641CAF50D6B1D71F36E  Wingame_Installer.exe
6D969309F11E3A134C133EA94370FF9FAB20854C7A4B0CFEFF135B5AC859C9EF  Wingame_Portable_BETA-0.20A.zip
7CDF92F40190166C223A6A74AB2BE8A136600F39F2D937AB8FD0B21843B1CBDA  Wingame_Source_BETA-0.20A.zip
E7B62E58B84E0E1765C9268124655715FBA5EC7EF540EBDB923876036A04B1D7  Wingame_BETA-0.20A_Store_x64.msix
```

---

## 🛠️ Modified & Created Files

| File | Change |
| :--- | :--- |
| `core/fps_engine.py` | **NEW** — Anti-cheat safe hybrid ETW DXGI (`Present_Start`) + packed Win32 DWM FPS, 1% Low & Frametime engine |
| `ui/overlay_hud.py` | **NEW** — Floating Mini HUD Overlay (Click-Through & Always On Top by default, live FPS curve, 9 toggleable metrics, Horizontal/Vertical, 3 scales, 5 snap positions, RAM Used/Max GB) |
| `core/debloater_engine.py` | **NEW** — Async UWP bloatware scanner (PowerShell + Registry fallback), strict system/Store/Wingame safety shield & removal worker |
| `ui/views/debloater_view.py` | **NEW** — Single-screen Bento Windows App Debloater UI with category filters, `Select Safe Bloatware` & frameless confirm dialog |
| `ui/views/startup_view.py` | **REDESIGNED** — Unified 5-theme Bento Startup Manager with segmented `Startup Apps / Boot Services` switcher |
| `ui/views/auto_killer_view.py` | **REDESIGNED** — Unified 5-theme Bento Auto-Killer with single hero control bar & 2-column Targets / Kill Feed split |
| `ui/views/settings_view.py` | **REDESIGNED** — 2-column Bento Settings with **Mini HUD Overlay Studio** & full-width 4-hotkey bar |
| `ui/main_window.py`, `ui/views/hardware_home_view.py`, `core/hotkey_engine.py`, `config.py` | Wired `Debloater` tab, `MiniHudOverlay` lifecycle, Dashboard quick toggle, Tray controls & `Ctrl + Shift + O` global hotkey |
| `core/update_engine.py`, `installer_app.py`, `microsoft/msix/AppxManifest.xml`, `microsoft/msix/build_store_msix.py` | Bumped release version to `BETA-0.20A` (`0.20.0.0`) |
