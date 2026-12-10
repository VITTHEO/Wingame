"""
Wingame Settings & Preferences — 2-Column Bento Redesign (BETA-0.20A).
Includes live 5-Theme picker, Mini HUD Overlay controls (ON/OFF, Click-Through Lock,
Opacity slider, Reset Position), Global Hotkeys (including Ctrl+Shift+O), Engines,
GitHub Auto-Updater, Crash Diagnostics & System Environment.
"""

import os
import platform
import subprocess
import webbrowser
import psutil
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QFrame, QMessageBox, QScrollArea, QGridLayout, QLineEdit, QSlider, QPushButton
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from config import ConfigManager, DEFAULT_CONFIG
from core.startup_engine import StartupEngine
from core.winmemorycleaner import is_admin
from core.logger_engine import get_log_dir, build_diagnostic_report
from core.update_engine import (
    APP_VERSION, DEFAULT_GITHUB_REPO,
    UpdateCheckerThread, UpdateDownloadThread
)
from ui.animated_widgets import AnimatedButton, AnimatedToggleSwitch, ModernIntervalStepper
from ui.styles import COLORS, THEMES, get_current_theme_id


class ThemeCard(QFrame):
    """Clickable visual theme swatch card with live color preview."""
    clicked = pyqtSignal(str)

    def __init__(self, theme_id: str, theme_data: dict, is_selected: bool = False, parent=None):
        super().__init__(parent)
        self.theme_id = theme_id
        self.theme_data = theme_data
        self.is_selected = is_selected
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(96)
        self._build_ui()
        self.set_selected(is_selected)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 8, 9, 8)
        layout.setSpacing(5)

        preview = QFrame()
        preview.setFixedHeight(36)
        preview.setStyleSheet(f"""
            QFrame {{
                background-color: {self.theme_data['bg_main']};
                border: 1px solid {self.theme_data['border']};
                border-radius: 7px;
            }}
        """)
        p_layout = QHBoxLayout(preview)
        p_layout.setContentsMargins(5, 5, 5, 5)
        p_layout.setSpacing(4)

        mini_card = QFrame()
        mini_card.setStyleSheet(f"""
            QFrame {{
                background-color: {self.theme_data['bg_card']};
                border: 1px solid {self.theme_data['border']};
                border-radius: 4px;
            }}
        """)
        p_layout.addWidget(mini_card, 2)

        mini_accent = QFrame()
        mini_accent.setFixedWidth(22)
        mini_accent.setStyleSheet(f"background-color: {self.theme_data['primary']}; border-radius: 4px;")
        p_layout.addWidget(mini_accent)
        layout.addWidget(preview)

        name_row = QHBoxLayout()
        name_row.setSpacing(4)
        self.lbl_name = QLabel(f"{self.theme_data['emoji']} {self.theme_data['name']}")
        self.lbl_name.setStyleSheet(f"font-size: 12px; font-weight: 800; color: {COLORS['text_primary']};")
        name_row.addWidget(self.lbl_name)
        name_row.addStretch()

        self.lbl_check = QLabel("✓")
        self.lbl_check.setStyleSheet(f"font-size: 12px; font-weight: 900; color: {COLORS['primary']};")
        self.lbl_check.setVisible(self.is_selected)
        name_row.addWidget(self.lbl_check)
        layout.addLayout(name_row)

        lbl_desc = QLabel(self.theme_data["desc"])
        lbl_desc.setStyleSheet(f"font-size: 10px; color: {COLORS['text_secondary']};")
        layout.addWidget(lbl_desc)

    def set_selected(self, selected: bool):
        self.is_selected = selected
        self.lbl_check.setVisible(selected)
        border_col = COLORS["primary"] if selected else COLORS["border"]
        border_w = "2px" if selected else "1px"
        bg_col = COLORS["primary_light"] if selected else COLORS["bg_card"]
        self.setObjectName("ThemeCard")
        self.setStyleSheet(f"""
            QFrame#ThemeCard {{
                background-color: {bg_col};
                border: {border_w} solid {border_col};
                border-radius: 12px;
            }}
            QFrame#ThemeCard:hover {{ border: 2px solid {COLORS['primary']}; }}
            QLabel {{ border: none; background: transparent; }}
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.theme_id)
        super().mousePressEvent(event)


class SettingsView(QWidget):
    settings_saved = pyqtSignal()
    theme_changed = pyqtSignal(str)
    relaunch_admin_requested = pyqtSignal()
    overlay_toggled = pyqtSignal(bool)
    overlay_lock_toggled = pyqtSignal(bool)
    overlay_topmost_toggled = pyqtSignal(bool)
    overlay_opacity_changed = pyqtSignal(int)
    overlay_layout_changed = pyqtSignal(str)
    overlay_scale_changed = pyqtSignal(str)
    overlay_snap_requested = pyqtSignal(str)
    overlay_metric_toggled = pyqtSignal(str, bool)
    overlay_reset_pos_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config_mgr = ConfigManager()
        self.theme_cards = {}
        self._update_thread = None
        self._download_thread = None
        self._latest_update_info = None
        self._hotkey_status_map = {}
        self._setup_ui()

    def _make_bento_card(self, icon: str, title: str, subtitle: str) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("SettingsBentoCard")
        card.setStyleSheet(f"""
            QFrame#SettingsBentoCard {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(18, 15, 18, 15)
        c_layout.setSpacing(11)

        hdr = QVBoxLayout()
        hdr.setSpacing(1)
        lbl_t = QLabel(f"{icon}  {title}")
        lbl_t.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {COLORS['text_primary']};")
        lbl_s = QLabel(subtitle)
        lbl_s.setStyleSheet(f"font-size: 11px; color: {COLORS['text_secondary']};")
        hdr.addWidget(lbl_t)
        hdr.addWidget(lbl_s)
        c_layout.addLayout(hdr)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
        c_layout.addWidget(sep)
        return card, c_layout

    def _make_row(self, title: str, desc: str, right_widget: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        info = QVBoxLayout()
        info.setSpacing(1)
        lbl = QLabel(title)
        lbl.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {COLORS['text_primary']};")
        sub = QLabel(desc)
        sub.setStyleSheet(f"font-size: 11px; color: {COLORS['text_secondary']};")
        sub.setWordWrap(True)
        info.addWidget(lbl)
        info.addWidget(sub)
        row.addLayout(info, 1)
        row.addWidget(right_widget, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return row

    def _add_divider(self, layout: QVBoxLayout):
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
        layout.addWidget(sep)

    def _setup_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(26, 20, 26, 24)
        layout.setSpacing(14)

        # ---- HEADER ----
        hdr_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        lbl_title = QLabel("Settings & Preferences")
        lbl_title.setStyleSheet(f"font-size: 24px; font-weight: 900; color: {COLORS['text_primary']};")
        lbl_sub = QLabel("Themes, Mini HUD Overlay, global hotkeys, engines & diagnostics")
        lbl_sub.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        hdr_row.addLayout(title_box, 1)

        admin_ok = is_admin()
        badge_bg = COLORS["tweaks_bg"] if admin_ok else COLORS["storage_bg"]
        badge_fg = COLORS["tweaks_fg"] if admin_ok else COLORS["storage_fg"]
        lbl_admin = QLabel("🛡️ Administrator Mode" if admin_ok else "⚠️ Standard Mode")
        lbl_admin.setStyleSheet(f"""
            background-color: {badge_bg};
            color: {badge_fg};
            font-size: 11px;
            font-weight: 800;
            padding: 6px 12px;
            border-radius: 10px;
        """)
        hdr_row.addWidget(lbl_admin, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        if not admin_ok:
            self.btn_elevate = AnimatedButton("🛡️ Relaunch as Admin", variant="primary", compact=True)
            self.btn_elevate.setFixedHeight(32)
            self.btn_elevate.setMinimumWidth(155)
            self.btn_elevate.clicked.connect(self.relaunch_admin_requested.emit)
            hdr_row.addWidget(self.btn_elevate, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(hdr_row)

        # ---- FULL-WIDTH BENTO CARD 1: THEMES ----
        theme_card, theme_layout = self._make_bento_card(
            "🎨", "Appearance & Themes",
            "Switch Wingame's live color palette & native Windows 11 titlebar instantly"
        )
        theme_grid = QHBoxLayout()
        theme_grid.setSpacing(10)
        current_theme = get_current_theme_id()
        for tid, tdata in THEMES.items():
            tc = ThemeCard(tid, tdata, is_selected=(tid == current_theme))
            tc.clicked.connect(self._on_theme_card_clicked)
            self.theme_cards[tid] = tc
            theme_grid.addWidget(tc, 1)
        theme_layout.addLayout(theme_grid)
        layout.addWidget(theme_card)

        # ---- 2-COLUMN BENTO GRID (ROW 1: General | Mini HUD Overlay & Hotkeys) ----
        bento_grid = QGridLayout()
        bento_grid.setSpacing(14)
        bento_grid.setColumnStretch(0, 1)
        bento_grid.setColumnStretch(1, 1)

        # Card A: General & Background
        gen_card, gen_layout = self._make_bento_card(
            "⚙️", "General & Background",
            "System Tray, Windows autostart & privacy preferences"
        )
        self.sw_tray = AnimatedToggleSwitch(checked=self.config_mgr.get("minimize_to_tray", True))
        gen_layout.addLayout(self._make_row(
            "Minimize to System Tray on close",
            "Keep Auto-Killer, Game Watcher & RAM Cleaner active in background.",
            self.sw_tray
        ))
        self._add_divider(gen_layout)

        self.sw_autostart = AnimatedToggleSwitch(checked=StartupEngine.is_run_at_startup())
        gen_layout.addLayout(self._make_row(
            "Start with Windows (minimized)",
            "Launch Wingame silently at login to keep your PC optimized.",
            self.sw_autostart
        ))
        self._add_divider(gen_layout)

        self.sw_notifs = AnimatedToggleSwitch(checked=self.config_mgr.get("show_notifications", True))
        gen_layout.addLayout(self._make_row(
            "System Tray toast notifications",
            "Show quick feedback after hotkey purges or background actions.",
            self.sw_notifs
        ))
        self._add_divider(gen_layout)

        self.sw_skip_splash = AnimatedToggleSwitch(checked=self.config_mgr.get("skip_splash", False))
        gen_layout.addLayout(self._make_row(
            "Skip startup splash animation",
            "Jump directly into the Dashboard on launch.",
            self.sw_skip_splash
        ))
        self._add_divider(gen_layout)

        self.sw_anon_stats = AnimatedToggleSwitch(checked=self.config_mgr.get("anonymous_stats_enabled", True))
        gen_layout.addLayout(self._make_row(
            "Anonymous usage stats (opt-out)",
            "Only version, Windows edition & country code (zero IP/personal data).",
            self.sw_anon_stats
        ))
        gen_layout.addStretch()
        bento_grid.addWidget(gen_card, 0, 0)

        # Card B: Mini HUD Overlay Studio (Full Controls)
        hud_card, hud_layout = self._make_bento_card(
            "🖥️", "Mini HUD Overlay Studio",
            "Borderless / Windowed Fullscreen • 100% Anti-Cheat Safe • Click-Through by default"
        )

        self.sw_overlay = AnimatedToggleSwitch(checked=bool(self.config_mgr.get("overlay_enabled", False)))
        self.sw_overlay.toggled.connect(self.overlay_toggled.emit)
        hud_layout.addLayout(self._make_row(
            "Show Floating Mini HUD Overlay",
            "Toggle anytime in-game with Ctrl + Shift + O (0 DirectX injection).",
            self.sw_overlay
        ))
        self._add_divider(hud_layout)

        self.sw_overlay_lock = AnimatedToggleSwitch(checked=bool(self.config_mgr.get("overlay_locked", True)))
        self.sw_overlay_lock.toggled.connect(self.overlay_lock_toggled.emit)
        hud_layout.addLayout(self._make_row(
            "No Mouse Interaction (Click-Through)",
            "Enabled by default — clicks pass through into your game. Turn OFF to drag freely.",
            self.sw_overlay_lock
        ))
        self._add_divider(hud_layout)

        self.sw_overlay_topmost = AnimatedToggleSwitch(checked=bool(self.config_mgr.get("overlay_always_on_top", True)))
        self.sw_overlay_topmost.toggled.connect(self.overlay_topmost_toggled.emit)
        hud_layout.addLayout(self._make_row(
            "Always On Top (Reinforced HWND_TOPMOST)",
            "Keeps HUD above games in Windowed Fullscreen (Borderless) without stealing focus.",
            self.sw_overlay_topmost
        ))
        self._add_divider(hud_layout)

        # Metric Toggle Pills (3x3 Grid)
        lbl_m = QLabel("METRICS TO DISPLAY (LIVE)")
        lbl_m.setStyleSheet(f"font-size: 10px; font-weight: 800; color: {COLORS['text_muted']}; letter-spacing: 0.4px;")
        hud_layout.addWidget(lbl_m)

        pill_qss = f"""
            QPushButton {{
                background-color: {COLORS['bg_table_header']};
                color: {COLORS['text_secondary']};
                border: 1px solid {COLORS['border']};
                border-radius: 8px;
                padding: 5px 8px;
                font-size: 11px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {COLORS['bg_card_hover']};
                color: {COLORS['text_primary']};
            }}
            QPushButton:checked {{
                background-color: {COLORS['primary_light']};
                border-color: {COLORS['primary']};
                color: {COLORS['primary']};
            }}
        """
        m_grid = QGridLayout()
        m_grid.setSpacing(6)
        self._hud_metric_btns: dict[str, QPushButton] = {}
        metric_specs = [
            ("overlay_show_fps", "🎯 FPS", True),
            ("overlay_show_1pct_low", "📉 1% Low", True),
            ("overlay_show_fps_graph", "📈 FPS Curve", True),
            ("overlay_show_frametime", "⏱️ Frametime", False),
            ("overlay_show_cpu", "⚡ CPU %", True),
            ("overlay_show_gpu", "🖥️ GPU && °C", True),
            ("overlay_show_ram", "🧠 RAM", True),
            ("overlay_show_ping", "🌐 Ping", True),
            ("overlay_show_clock", "🕒 Clock", False),
        ]
        for idx, (cfg_k, label, default_val) in enumerate(metric_specs):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setChecked(bool(self.config_mgr.get(cfg_k, default_val)))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(pill_qss)
            b.toggled.connect(lambda state, k=cfg_k: self.overlay_metric_toggled.emit(k, state))
            self._hud_metric_btns[cfg_k] = b
            m_grid.addWidget(b, idx // 3, idx % 3)
        hud_layout.addLayout(m_grid)

        # Layout & Scale selectors
        ls_row = QHBoxLayout()
        ls_row.setSpacing(8)

        self.combo_hud_layout = QComboBox()
        self.combo_hud_layout.addItems(["▬ Horizontal Bar", "▮ Vertical Column"])
        cur_lay = self.config_mgr.get("overlay_layout", "horizontal")
        self.combo_hud_layout.setCurrentIndex(1 if cur_lay == "vertical" else 0)
        self.combo_hud_layout.currentIndexChanged.connect(
            lambda i: self.overlay_layout_changed.emit("vertical" if i == 1 else "horizontal")
        )
        ls_row.addWidget(self.combo_hud_layout, 1)

        self.combo_hud_scale = QComboBox()
        self.combo_hud_scale.addItems(["Compact Size", "Normal Size", "Large Size"])
        cur_sc = self.config_mgr.get("overlay_scale", "normal")
        sc_idx = {"compact": 0, "normal": 1, "large": 2}.get(cur_sc, 1)
        self.combo_hud_scale.setCurrentIndex(sc_idx)
        self.combo_hud_scale.currentIndexChanged.connect(
            lambda i: self.overlay_scale_changed.emit(["compact", "normal", "large"][i])
        )
        ls_row.addWidget(self.combo_hud_scale, 1)
        hud_layout.addLayout(ls_row)

        # Quick Snap Positions + Opacity Slider
        snap_row = QHBoxLayout()
        snap_row.setSpacing(5)
        lbl_sn = QLabel("Snap:")
        lbl_sn.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['text_muted']};")
        snap_row.addWidget(lbl_sn)
        self._hud_snap_btns: dict[str, QPushButton] = {}
        cur_snap = self.config_mgr.get("overlay_snap", "top_left")
        for key, lbl_txt in (
            ("top_left", "↖ TL"), ("top_center", "⬆ TC"), ("top_right", "↗ TR"),
            ("bottom_left", "↙ BL"), ("bottom_right", "↘ BR")
        ):
            sb = QPushButton(lbl_txt)
            sb.setCheckable(True)
            sb.setChecked(cur_snap == key)
            sb.setCursor(Qt.CursorShape.PointingHandCursor)
            sb.setStyleSheet(pill_qss)
            sb.clicked.connect(lambda _, k=key: self._on_snap_clicked(k))
            self._hud_snap_btns[key] = sb
            snap_row.addWidget(sb, 1)
        hud_layout.addLayout(snap_row)

        op_row = QHBoxLayout()
        op_row.setSpacing(8)
        op_val = int(self.config_mgr.get("overlay_opacity", 90))
        self.lbl_opacity = QLabel(f"Opacity: {op_val}%")
        self.lbl_opacity.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['text_primary']};")
        self.lbl_opacity.setFixedWidth(78)
        op_row.addWidget(self.lbl_opacity)

        self.slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self.slider_opacity.setRange(40, 100)
        self.slider_opacity.setValue(op_val)
        self.slider_opacity.valueChanged.connect(self._on_opacity_slider_changed)
        op_row.addWidget(self.slider_opacity, 1)
        hud_layout.addLayout(op_row)

        bento_grid.addWidget(hud_card, 0, 1)

        # Card C: Optimization Engines
        eng_card, eng_layout = self._make_bento_card(
            "🚀", "Memory & Auto-Killer Engines",
            "Tune scan frequency and WinMemoryCleaner automation mode"
        )
        interval_box = QWidget()
        ib_layout = QHBoxLayout(interval_box)
        ib_layout.setContentsMargins(0, 0, 0, 0)
        ib_layout.setSpacing(6)
        self.spin_interval = ModernIntervalStepper(
            value=self.config_mgr.get("auto_kill_interval_ms", 250),
            min_val=50, max_val=10000, step=50
        )
        lbl_ms = QLabel("ms")
        lbl_ms.setStyleSheet(f"color: {COLORS['text_primary']}; font-weight: 800; font-size: 12px;")
        ib_layout.addWidget(self.spin_interval)
        ib_layout.addWidget(lbl_ms)
        eng_layout.addLayout(self._make_row(
            "Auto-Kill Scan Interval",
            "Scan frequency for blacklisted apps (Default: 250 ms).",
            interval_box
        ))
        self._add_divider(eng_layout)

        self.sw_tree = AnimatedToggleSwitch(checked=self.config_mgr.get("kill_children", True))
        eng_layout.addLayout(self._make_row(
            "Terminate entire process tree",
            "Also terminate child subprocesses spawned by blacklisted apps.",
            self.sw_tree
        ))
        self._add_divider(eng_layout)

        self.combo_ram_mode = QComboBox()
        self.combo_ram_mode.addItems([
            "🚀 Deep Industrial (7-Area Kernel)",
            "⚡ Quick Clean (Lightweight)"
        ])
        saved_mode = self.config_mgr.get("auto_ram_mode", "industrial")
        self.combo_ram_mode.setCurrentIndex(0 if saved_mode == "industrial" else 1)
        self.combo_ram_mode.setFixedWidth(220)
        eng_layout.addLayout(self._make_row(
            "Automated RAM Cleaning Engine",
            "Choose intensity for threshold/timer RAM purges.",
            self.combo_ram_mode
        ))
        eng_layout.addStretch()
        bento_grid.addWidget(eng_card, 1, 0)

        # Card D: Updates & Crash Diagnostics
        upd_card, upd_layout = self._make_bento_card(
            "🔄", f"Updates & Diagnostics ({APP_VERSION})",
            "GitHub Release updater & 1-click crash diagnostic reports"
        )
        self.sw_auto_update = AnimatedToggleSwitch(checked=self.config_mgr.get("auto_check_updates", True))
        upd_layout.addLayout(self._make_row(
            "Check GitHub updates on startup",
            "Silently checks for new Wingame releases when opening.",
            self.sw_auto_update
        ))
        self._add_divider(upd_layout)

        self.input_github_repo = QLineEdit()
        self.input_github_repo.setText(self.config_mgr.get("github_repo", DEFAULT_GITHUB_REPO))
        self.input_github_repo.setPlaceholderText("owner/repo")
        self.input_github_repo.setFixedWidth(185)
        upd_layout.addLayout(self._make_row(
            "GitHub Repository",
            "Source repo checked for official releases.",
            self.input_github_repo
        ))

        upd_act = QHBoxLayout()
        upd_act.setSpacing(8)
        self.lbl_update_status = QLabel(f"Installed: {APP_VERSION}")
        self.lbl_update_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['text_secondary']};")
        self.lbl_update_status.setWordWrap(True)
        upd_act.addWidget(self.lbl_update_status, 1)

        self.btn_install_update = AnimatedButton("⬇️ Install", variant="primary", compact=True)
        self.btn_install_update.setFixedHeight(30)
        self.btn_install_update.setVisible(False)
        self.btn_install_update.clicked.connect(self._download_or_open_update)
        upd_act.addWidget(self.btn_install_update)

        self.btn_check_update = AnimatedButton("🔄 Check Updates", variant="secondary", compact=True)
        self.btn_check_update.setFixedHeight(30)
        self.btn_check_update.clicked.connect(self._check_for_updates)
        upd_act.addWidget(self.btn_check_update)
        upd_layout.addLayout(upd_act)
        self._add_divider(upd_layout)

        diag_row = QHBoxLayout()
        diag_row.setSpacing(8)
        lbl_d = QLabel("🩺 Crash Logs & Bug Report")
        lbl_d.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {COLORS['text_primary']};")
        diag_row.addWidget(lbl_d, 1)

        self.btn_open_logs = AnimatedButton("📂 Logs", variant="secondary", compact=True)
        self.btn_open_logs.setFixedHeight(30)
        self.btn_open_logs.clicked.connect(self._open_logs_folder)
        diag_row.addWidget(self.btn_open_logs)

        self.btn_copy_diag = AnimatedButton("📋 Copy Report", variant="primary", compact=True)
        self.btn_copy_diag.setFixedHeight(30)
        self.btn_copy_diag.clicked.connect(self._copy_diagnostic_report)
        diag_row.addWidget(self.btn_copy_diag)
        upd_layout.addLayout(diag_row)
        bento_grid.addWidget(upd_card, 1, 1)

        layout.addLayout(bento_grid)

        # ---- FULL-WIDTH BENTO STRIP: GLOBAL WIN32 GAMING HOTKEYS ----
        hk_card, hk_layout = self._make_bento_card(
            "⌨️", "Global Win32 Gaming Hotkeys",
            "0% CPU background shortcuts — work in-game or minimized to System Tray"
        )
        hk_top = QHBoxLayout()
        hk_top.setSpacing(12)
        self.sw_hotkeys = AnimatedToggleSwitch(checked=self.config_mgr.get("hotkeys_enabled", True))
        hk_top.addWidget(self.sw_hotkeys)
        self.lbl_hk_status = QLabel("● Hotkey engine ready (native Win32 listener)")
        self.lbl_hk_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['success']};")
        hk_top.addWidget(self.lbl_hk_status, 1)
        hk_layout.addLayout(hk_top)

        hk_row = QHBoxLayout()
        hk_row.setSpacing(8)
        for keys_txt, action_txt in (
            ("Ctrl + Shift + R", "🚀 Deep RAM"),
            ("Ctrl + Shift + Q", "⚡ Quick RAM"),
            ("Ctrl + Shift + K", "🎯 Auto-Killer"),
            ("Ctrl + Shift + O", "🖥️ HUD Overlay"),
        ):
            pill = QFrame()
            pill.setStyleSheet(f"""
                QFrame {{
                    background-color: {COLORS['bg_table_header']};
                    border: 1px solid {COLORS['border']};
                    border-radius: 9px;
                }}
            """)
            pl = QHBoxLayout(pill)
            pl.setContentsMargins(9, 6, 9, 6)
            pl.setSpacing(7)
            lk = QLabel(keys_txt)
            lk.setStyleSheet(f"""
                background-color: {COLORS['primary_light']};
                color: {COLORS['primary']};
                font-size: 10px;
                font-weight: 800;
                padding: 2px 7px;
                border-radius: 5px;
            """)
            la = QLabel(action_txt)
            la.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['text_primary']};")
            pl.addWidget(lk)
            pl.addWidget(la, 1)
            hk_row.addWidget(pill, 1)
        hk_layout.addLayout(hk_row)
        layout.addWidget(hk_card)

        # ---- COMPACT SYSTEM ENVIRONMENT STRIP ----
        env_card = QFrame()
        env_card.setObjectName("EnvBentoStrip")
        env_card.setStyleSheet(f"""
            QFrame#EnvBentoStrip {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        env_row = QHBoxLayout(env_card)
        env_row.setContentsMargins(16, 12, 16, 12)
        env_row.setSpacing(12)

        cpu_count = psutil.cpu_count(logical=True)
        ram_gb = round(psutil.virtual_memory().total / (1024 ** 3), 1)
        os_info = f"{platform.system()} {platform.release()} ({platform.architecture()[0]})"
        py_ver = f"Python {platform.python_version()}"
        for k, v in (
            ("OS", os_info),
            ("CPU", f"{cpu_count} Threads"),
            ("MEMORY", f"{ram_gb} GB RAM"),
            ("ENGINE", f"{py_ver} • WMC Port"),
        ):
            pill = QFrame()
            pill.setStyleSheet(f"""
                QFrame {{
                    background-color: {COLORS['bg_table_header']};
                    border: 1px solid {COLORS['border']};
                    border-radius: 10px;
                }}
            """)
            pl = QVBoxLayout(pill)
            pl.setContentsMargins(10, 7, 10, 7)
            pl.setSpacing(1)
            lk = QLabel(k)
            lk.setStyleSheet(f"font-size: 9px; font-weight: 800; color: {COLORS['text_muted']}; letter-spacing: 0.5px;")
            lv = QLabel(v)
            lv.setStyleSheet(f"font-size: 12px; font-weight: 800; color: {COLORS['text_primary']};")
            pl.addWidget(lk)
            pl.addWidget(lv)
            env_row.addWidget(pill, 1)
        layout.addWidget(env_card)

        # ---- FEEDBACK TOAST ----
        self.lbl_toast = QLabel("")
        self.lbl_toast.setStyleSheet(f"""
            background-color: {COLORS['tweaks_bg']};
            color: {COLORS['tweaks_fg']};
            border: 1px solid {COLORS['border']};
            border-radius: 10px;
            padding: 9px 14px;
            font-weight: 700;
            font-size: 12px;
        """)
        self.lbl_toast.setVisible(False)
        layout.addWidget(self.lbl_toast)

        # ---- ACTION BUTTONS ROW ----
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.btn_open_folder = AnimatedButton("📂 Open App Folder", variant="secondary", compact=True)
        self.btn_open_folder.setFixedHeight(36)
        self.btn_open_folder.clicked.connect(self._open_app_folder)
        btn_row.addWidget(self.btn_open_folder)

        self.btn_reset = AnimatedButton("🔄 Reset Defaults", variant="danger", compact=True)
        self.btn_reset.setFixedHeight(36)
        self.btn_reset.clicked.connect(self._reset_defaults)
        btn_row.addWidget(self.btn_reset)

        btn_row.addStretch()

        self.btn_save = AnimatedButton("💾 Save Configuration", variant="primary", compact=True)
        self.btn_save.setFixedHeight(36)
        self.btn_save.setMinimumWidth(180)
        self.btn_save.clicked.connect(self._save_settings)
        btn_row.addWidget(self.btn_save)
        layout.addLayout(btn_row)

        scroll.setWidget(container)
        root_layout.addWidget(scroll)

    def sync_overlay_controls(self, visible: bool, locked: bool):
        if hasattr(self, "sw_overlay"):
            self.sw_overlay.blockSignals(True)
            self.sw_overlay.setChecked(bool(visible))
            self.sw_overlay.blockSignals(False)
        if hasattr(self, "sw_overlay_lock"):
            self.sw_overlay_lock.blockSignals(True)
            self.sw_overlay_lock.setChecked(bool(locked))
            self.sw_overlay_lock.blockSignals(False)

    def _on_opacity_slider_changed(self, val: int):
        self.lbl_opacity.setText(f"Opacity: {val}%")
        self.overlay_opacity_changed.emit(val)

    def _on_snap_clicked(self, preset: str):
        for k, b in self._hud_snap_btns.items():
            b.setChecked(k == preset)
        self.overlay_snap_requested.emit(preset)

    def _show_toast(self, text: str):
        self.lbl_toast.setText(text)
        self.lbl_toast.setVisible(True)
        QTimer.singleShot(3000, lambda: self.lbl_toast.setVisible(False))

    def _on_theme_card_clicked(self, theme_id: str):
        self.config_mgr.set("theme", theme_id)
        for tid, card in self.theme_cards.items():
            card.set_selected(tid == theme_id)
        self.theme_changed.emit(theme_id)

    def _open_app_folder(self):
        folder = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        try:
            subprocess.Popen(["explorer.exe", folder])
        except Exception:
            pass

    def _open_logs_folder(self):
        try:
            subprocess.Popen(["explorer.exe", get_log_dir()])
        except Exception:
            pass

    def _copy_diagnostic_report(self):
        try:
            report = build_diagnostic_report(self._hotkey_status_map)
            cb = QApplication.clipboard()
            if cb is not None:
                cb.setText(report)
            self._show_toast("✓ Diagnostic report copied to clipboard! Paste it directly in a GitHub Issue.")
        except Exception as e:
            self._show_toast(f"⚠️ Failed to copy diagnostic report: {e}")

    def update_hotkey_status(self, status_map: dict):
        self._hotkey_status_map = dict(status_map or {})
        if not hasattr(self, "lbl_hk_status"):
            return
        if not self.config_mgr.get("hotkeys_enabled", True):
            self.lbl_hk_status.setText("○ Global hotkeys paused in Settings")
            self.lbl_hk_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['text_muted']};")
            return
        total = len(self._hotkey_status_map)
        native_cnt = sum(1 for v in self._hotkey_status_map.values() if v == "native")
        fb_cnt = sum(1 for v in self._hotkey_status_map.values() if v == "fallback")
        if total == 0:
            self.lbl_hk_status.setText("⏳ Initializing global hotkey engine...")
            self.lbl_hk_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['text_secondary']};")
        elif fb_cnt == 0:
            self.lbl_hk_status.setText(f"● {native_cnt}/{total} Global shortcuts active (Native Win32 • 0% CPU)")
            self.lbl_hk_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['success']};")
        else:
            self.lbl_hk_status.setText(f"● {total}/{total} Global shortcuts active ({native_cnt} Native, {fb_cnt} Fallback)")
            self.lbl_hk_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['primary']};")

    def _reset_defaults(self):
        reply = QMessageBox.question(
            self,
            "Reset Configuration",
            "Reset all Wingame settings to their default values?\n(Your blacklist will be restored to defaults and theme to Light.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.config_mgr.config = DEFAULT_CONFIG.copy()
            self.config_mgr.set("theme", "sparkle_light")
            self.config_mgr.set("minimize_to_tray", True)
            self.config_mgr.set("show_notifications", True)
            self.config_mgr.set("skip_splash", False)
            self.config_mgr.set("anonymous_stats_enabled", True)
            self.config_mgr.set("hotkeys_enabled", True)
            self.config_mgr.set("auto_check_updates", True)
            self.config_mgr.set("auto_ram_mode", "industrial")
            self.overlay_toggled.emit(False)
            StartupEngine.set_run_at_startup(False)
            self.theme_changed.emit("sparkle_light")
            self.settings_saved.emit()

    def _check_for_updates(self):
        repo = self.input_github_repo.text().strip() or DEFAULT_GITHUB_REPO
        self.config_mgr.set("github_repo", repo)
        self.btn_check_update.setEnabled(False)
        self.btn_check_update.setText("⏳ Checking...")
        self.btn_install_update.setVisible(False)
        self.lbl_update_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['primary']};")
        self.lbl_update_status.setText(f"Checking GitHub Releases for '{repo}'...")

        self._update_thread = UpdateCheckerThread(repo_override=repo, parent=self)
        self._update_thread.check_finished.connect(self._on_update_check_done)
        self._update_thread.start()

    def _on_update_check_done(self, info: dict):
        self.btn_check_update.setEnabled(True)
        self.btn_check_update.setText("🔄 Check Updates")
        self._latest_update_info = info
        status = info.get("status")
        msg = info.get("message", "")

        if status == "update_available":
            self.lbl_update_status.setStyleSheet(f"font-size: 11px; font-weight: 800; color: {COLORS['success']};")
            self.lbl_update_status.setText(f"🎉 {msg}")
            if info.get("installer_url"):
                self.btn_install_update.setText(f"⬇️ Install {info.get('latest_version', '')}")
            else:
                self.btn_install_update.setText("🌐 Open Release")
            self.btn_install_update.setVisible(True)
        elif status == "up_to_date":
            self.lbl_update_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['success']};")
            self.lbl_update_status.setText(f"✓ {msg}")
        else:
            self.lbl_update_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['warning']};")
            self.lbl_update_status.setText(f"ℹ️ {msg}")

    def _download_or_open_update(self):
        if not self._latest_update_info:
            return
        dl_url = self._latest_update_info.get("installer_url")
        html_url = self._latest_update_info.get("html_url")
        if not dl_url:
            if html_url:
                webbrowser.open(html_url)
            return

        fname = self._latest_update_info.get("installer_name") or "Wingame_Installer.exe"
        self.btn_install_update.setEnabled(False)
        self.btn_install_update.setText("⏳ 0%")
        self.lbl_update_status.setText(f"Downloading {fname}...")
        self._download_thread = UpdateDownloadThread(dl_url, fname, parent=self)
        self._download_thread.progress.connect(lambda p: self.btn_install_update.setText(f"⏳ {p}%"))
        self._download_thread.download_finished.connect(self._on_download_done)
        self._download_thread.start()

    def _on_download_done(self, ok: bool, path_or_err: str):
        self.btn_install_update.setEnabled(True)
        if ok and os.path.exists(path_or_err):
            self.lbl_update_status.setText("✓ Downloaded! Launching installer...")
            try:
                subprocess.Popen([path_or_err], shell=False)
            except Exception as e:
                QMessageBox.warning(self, "Launch Failed", f"Downloaded to:\n{path_or_err}\n\nError: {e}")
        else:
            self.btn_install_update.setText("⬇️ Retry")
            self.lbl_update_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['danger']};")
            self.lbl_update_status.setText(f"⚠️ Download failed: {path_or_err}")

    def _save_settings(self):
        self.config_mgr.set("auto_kill_interval_ms", self.spin_interval.value())
        self.config_mgr.set("kill_children", self.sw_tree.isChecked())
        self.config_mgr.set("minimize_to_tray", self.sw_tray.isChecked())
        self.config_mgr.set("show_notifications", self.sw_notifs.isChecked())
        self.config_mgr.set("skip_splash", self.sw_skip_splash.isChecked())
        self.config_mgr.set("anonymous_stats_enabled", self.sw_anon_stats.isChecked())
        self.config_mgr.set("hotkeys_enabled", self.sw_hotkeys.isChecked())
        self.config_mgr.set("auto_check_updates", self.sw_auto_update.isChecked())
        repo = self.input_github_repo.text().strip() or DEFAULT_GITHUB_REPO
        self.config_mgr.set("github_repo", repo)
        self.config_mgr.set("auto_ram_mode", "industrial" if self.combo_ram_mode.currentIndex() == 0 else "quick")

        st_ok, st_msg = StartupEngine.set_run_at_startup(self.sw_autostart.isChecked())
        if not st_ok:
            self.sw_autostart.setChecked(StartupEngine.is_run_at_startup())

        self.settings_saved.emit()
        if st_ok:
            self._show_toast("✓ Configuration and startup preferences saved successfully!")
        else:
            self._show_toast(f"⚠️ Settings saved — Startup notice: {st_msg}")
