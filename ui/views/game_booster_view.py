import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QFrame, QComboBox,
    QFileDialog, QMessageBox, QSplitter, QFileIconProvider
)
from PyQt6.QtCore import Qt, pyqtSignal, QFileInfo, QSize, QTimer, QRectF
from PyQt6.QtGui import QFont, QIcon, QPixmap, QPainter, QColor, QLinearGradient, QPainterPath
from config import ConfigManager
from core.game_engine import GameEngine, DEFAULT_GAME_SETTINGS
from ui.animated_widgets import AnimatedButton, AnimatedToggleSwitch
from ui.styles import COLORS


_PLATFORM_BADGE_COLORS = {
    "Steam": ("#1B2838", "#66C0F4"),
    "Riot Games": ("#3B0D11", "#FF4655"),
    "Epic Games": ("#1E293B", "#E2E8F0"),
    "Local Game": ("#1E1B4B", "#A78BFA"),
}


class GameBoosterView(QWidget):
    game_launched = pyqtSignal(str)
    watcher_toggled = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config_mgr = ConfigManager()
        self.games = []
        self.selected_game = None
        self.icon_provider = QFileIconProvider()
        self._setup_ui()
        self.refresh_games()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(16)

        # ---------------- HEADER BAR ----------------
        top_bar = QHBoxLayout()
        top_bar.setSpacing(12)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        lbl_title = QLabel("Game Booster & Library")
        lbl_title.setStyleSheet(f"font-size: 24px; font-weight: 800; color: {COLORS['text_primary']};")
        lbl_sub = QLabel("Auto-detects Steam, Riot, Epic & local games. Customize per-game boost profiles and toggle Game Watcher.")
        lbl_sub.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        top_bar.addLayout(title_box, 1)

        self.btn_add_local = AnimatedButton("+ Add Local Game", variant="primary", compact=True)
        self.btn_add_local.setMinimumWidth(145)
        self.btn_add_local.setFixedHeight(34)
        self.btn_add_local.clicked.connect(self._on_add_local_game_clicked)
        top_bar.addWidget(self.btn_add_local)

        self.btn_refresh = AnimatedButton("🔄 Scan Games", variant="secondary", compact=True)
        self.btn_refresh.setMinimumWidth(125)
        self.btn_refresh.setFixedHeight(34)
        self.btn_refresh.clicked.connect(self.refresh_games)
        top_bar.addWidget(self.btn_refresh)

        layout.addLayout(top_bar)

        # ---------------- GAME WATCHER ON/OFF BANNER ----------------
        watcher_on = self.config_mgr.get("game_watcher_enabled", False)
        self.status_banner = QFrame()
        self.status_banner.setObjectName("GameWatcherBanner")
        self.status_banner.setFixedHeight(48)
        self.status_banner.setStyleSheet(f"""
            QFrame#GameWatcherBanner {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
            }}
            QLabel {{
                border: none;
                background: transparent;
                padding: 0px;
            }}
        """)
        sb_layout = QHBoxLayout(self.status_banner)
        sb_layout.setContentsMargins(16, 6, 16, 6)
        sb_layout.setSpacing(12)

        self.lbl_active_boost = QLabel("")
        sb_layout.addWidget(self.lbl_active_boost, 1)

        lbl_watch_tag = QLabel("Game Watcher")
        lbl_watch_tag.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {COLORS['text_secondary']};")
        sb_layout.addWidget(lbl_watch_tag)

        self.sw_watcher = AnimatedToggleSwitch(checked=watcher_on)
        self.sw_watcher.toggled.connect(self._on_watcher_switch_toggled)
        sb_layout.addWidget(self.sw_watcher)

        self._refresh_watcher_banner(watcher_on)
        layout.addWidget(self.status_banner)

        # ---------------- MAIN SPLITTER ----------------
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(14)
        splitter.setStyleSheet("QSplitter::handle { background-color: transparent; }")

        # LEFT PANE: Games Library Card
        left_card = QFrame()
        left_card.setObjectName("GameLibraryCard")
        left_card.setStyleSheet(f"""
            QFrame#GameLibraryCard {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
            QLabel {{
                border: none;
                background: transparent;
                padding: 0px;
            }}
        """)
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(14, 14, 14, 14)
        left_layout.setSpacing(10)

        lib_hdr = QHBoxLayout()
        lbl_lib = QLabel("Installed Games")
        lbl_lib.setStyleSheet(f"font-size: 13px; font-weight: 800; color: {COLORS['text_primary']};")
        self.lbl_game_count = QLabel("0 games")
        self.lbl_game_count.setStyleSheet(f"""
            background-color: {COLORS['primary_light']};
            color: {COLORS['primary']};
            font-size: 11px;
            font-weight: 800;
            padding: 2px 9px;
            border-radius: 8px;
        """)
        lib_hdr.addWidget(lbl_lib)
        lib_hdr.addStretch()
        lib_hdr.addWidget(self.lbl_game_count)
        left_layout.addLayout(lib_hdr)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Search installed games...")
        self.search_input.textChanged.connect(self._filter_games_list)
        left_layout.addWidget(self.search_input)

        self.list_games = QListWidget()
        self.list_games.setIconSize(QSize(34, 34))
        self.list_games.setSpacing(4)
        self.list_games.setStyleSheet(f"""
            QListWidget {{
                background-color: {COLORS['bg_table_header']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
                padding: 6px;
                outline: none;
            }}
            QListWidget::item {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
                padding: 8px 10px;
                color: {COLORS['text_primary']};
                font-weight: 700;
                font-size: 13px;
            }}
            QListWidget::item:hover {{
                background-color: {COLORS['bg_card_hover']};
                border-color: {COLORS['primary']};
            }}
            QListWidget::item:selected {{
                background-color: {COLORS['primary_light']};
                border: 1px solid {COLORS['primary']};
                color: {COLORS['primary']};
            }}
        """)
        self.list_games.currentRowChanged.connect(self._on_game_selected)
        left_layout.addWidget(self.list_games, 1)

        splitter.addWidget(left_card)

        # RIGHT PANE: Selected Game Profile Detail Card (Strictly scoped CSS!)
        self.right_widget = QFrame()
        self.right_widget.setObjectName("GameDetailCard")
        self.right_widget.setStyleSheet(f"""
            QFrame#GameDetailCard {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
            QFrame#GameDetailCard QLabel {{
                border: none;
                background: transparent;
                padding: 0px;
            }}
        """)
        self.right_layout = QVBoxLayout(self.right_widget)
        self.right_layout.setContentsMargins(24, 22, 24, 22)
        self.right_layout.setSpacing(18)

        # Header Row: Crisp 64x64 Icon + Game Title + Platform Pill + Remove Custom
        header_card = QHBoxLayout()
        header_card.setSpacing(16)

        icon_wrap = QFrame()
        icon_wrap.setObjectName("GameIconBox")
        icon_wrap.setFixedSize(64, 64)
        icon_wrap.setStyleSheet(f"""
            QFrame#GameIconBox {{
                background-color: {COLORS['bg_table_header']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
        """)
        iw_lay = QVBoxLayout(icon_wrap)
        iw_lay.setContentsMargins(6, 6, 6, 6)
        self.lbl_game_icon_large = QLabel()
        self.lbl_game_icon_large.setFixedSize(52, 52)
        self.lbl_game_icon_large.setAlignment(Qt.AlignmentFlag.AlignCenter)
        iw_lay.addWidget(self.lbl_game_icon_large)
        header_card.addWidget(icon_wrap)

        titles_vbox = QVBoxLayout()
        titles_vbox.setSpacing(5)
        self.lbl_selected_title = QLabel("Select a game to configure")
        self.lbl_selected_title.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {COLORS['text_primary']};")
        self.lbl_selected_title.setWordWrap(True)
        titles_vbox.addWidget(self.lbl_selected_title)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self.lbl_platform_pill = QLabel("Platform")
        self.lbl_platform_pill.setStyleSheet(f"""
            background-color: {COLORS['primary_light']};
            color: {COLORS['primary']};
            font-size: 11px;
            font-weight: 800;
            padding: 2px 9px;
            border-radius: 6px;
        """)
        self.lbl_selected_meta = QLabel("No executable selected")
        self.lbl_selected_meta.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']}; font-weight: 500;")
        meta_row.addWidget(self.lbl_platform_pill)
        meta_row.addWidget(self.lbl_selected_meta, 1)
        titles_vbox.addLayout(meta_row)

        header_card.addLayout(titles_vbox, 1)

        self.btn_remove_custom = AnimatedButton("🗑️ Remove", variant="danger", compact=True)
        self.btn_remove_custom.setFixedHeight(32)
        self.btn_remove_custom.setMinimumWidth(95)
        self.btn_remove_custom.setVisible(False)
        self.btn_remove_custom.clicked.connect(self._on_remove_custom_clicked)
        header_card.addWidget(self.btn_remove_custom, 0, Qt.AlignmentFlag.AlignTop)

        self.right_layout.addLayout(header_card)

        # Primary Launch Button
        self.btn_launch = AnimatedButton("⚡ Launch Game With Boost", variant="primary")
        self.btn_launch.setFixedHeight(44)
        self.btn_launch.clicked.connect(self._on_launch_clicked)
        self.right_layout.addWidget(self.btn_launch)

        # Profile Settings Card (Strictly scoped CSS!)
        settings_frame = QFrame()
        settings_frame.setObjectName("GameSettingsBox")
        settings_frame.setStyleSheet(f"""
            QFrame#GameSettingsBox {{
                background-color: {COLORS['bg_table_header']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
            }}
            QFrame#GameSettingsBox QLabel {{
                border: none;
                background: transparent;
                padding: 0px;
            }}
        """)
        sf_layout = QVBoxLayout(settings_frame)
        sf_layout.setContentsMargins(18, 16, 18, 16)
        sf_layout.setSpacing(14)

        lbl_sec = QLabel("OPTIMIZATION PROFILE")
        lbl_sec.setStyleSheet(f"font-size: 10px; font-weight: 800; color: {COLORS['text_muted']}; letter-spacing: 0.7px;")
        sf_layout.addWidget(lbl_sec)

        # 1. CPU Priority Row
        prio_row = QHBoxLayout()
        prio_row.setSpacing(12)
        prio_info = QVBoxLayout()
        prio_info.setSpacing(1)
        lbl_p = QLabel("CPU Process Priority")
        lbl_p.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {COLORS['text_primary']};")
        lbl_p_sub = QLabel("Priority class assigned to the game process when detected")
        lbl_p_sub.setStyleSheet(f"font-size: 11px; color: {COLORS['text_secondary']};")
        prio_info.addWidget(lbl_p)
        prio_info.addWidget(lbl_p_sub)
        prio_row.addLayout(prio_info, 1)

        self.combo_prio = QComboBox()
        self.combo_prio.addItems(["Normal", "AboveNormal", "High", "Realtime"])
        self.combo_prio.setFixedWidth(150)
        prio_row.addWidget(self.combo_prio)
        sf_layout.addLayout(prio_row)

        sf_layout.addWidget(self._make_divider())

        # 2. Modern Toggle Rows
        self.sw_autokill = AnimatedToggleSwitch(checked=True)
        sf_layout.addLayout(self._make_toggle_row(
            "Activate Auto-Killer (250ms loop) while playing",
            "Continuously terminates blacklisted background apps for stable frame times.",
            self.sw_autokill
        ))
        sf_layout.addWidget(self._make_divider())

        self.sw_explorer = AnimatedToggleSwitch(checked=False)
        sf_layout.addLayout(self._make_toggle_row(
            "Kill Windows Explorer while playing",
            "Frees desktop shell RAM/DWM overhead (auto-restores explorer.exe when the game closes).",
            self.sw_explorer
        ))
        sf_layout.addWidget(self._make_divider())

        self.sw_clean_ram = AnimatedToggleSwitch(checked=True)
        sf_layout.addLayout(self._make_toggle_row(
            "Auto-Clean & Trim RAM on game startup",
            "Purges standby memory lists right when the game launches for extra headroom.",
            self.sw_clean_ram
        ))

        self.right_layout.addWidget(settings_frame)

        # Inline Toast Confirmation
        self.lbl_profile_toast = QLabel("")
        self.lbl_profile_toast.setStyleSheet(f"""
            background-color: {COLORS['tweaks_bg']};
            color: {COLORS['tweaks_fg']};
            border-radius: 8px;
            padding: 8px 12px;
            font-size: 12px;
            font-weight: 700;
        """)
        self.lbl_profile_toast.setVisible(False)
        self.right_layout.addWidget(self.lbl_profile_toast)

        # Save Profile Button
        self.btn_save_profile = AnimatedButton("💾 Save Optimization Profile", variant="secondary")
        self.btn_save_profile.setFixedHeight(38)
        self.btn_save_profile.clicked.connect(self._on_save_profile_clicked)
        self.right_layout.addWidget(self.btn_save_profile)

        self.right_layout.addStretch()
        splitter.addWidget(self.right_widget)

        splitter.setSizes([350, 560])
        layout.addWidget(splitter, 1)

    def _make_divider(self) -> QFrame:
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
        return sep

    def _make_toggle_row(self, title: str, desc: str, switch: AnimatedToggleSwitch) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        info = QVBoxLayout()
        info.setSpacing(1)
        lt = QLabel(title)
        lt.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {COLORS['text_primary']};")
        ld = QLabel(desc)
        ld.setStyleSheet(f"font-size: 11px; color: {COLORS['text_secondary']};")
        ld.setWordWrap(True)
        info.addWidget(lt)
        info.addWidget(ld)
        row.addLayout(info, 1)
        row.addWidget(switch, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return row

    def _refresh_watcher_banner(self, enabled: bool):
        if enabled:
            self.lbl_active_boost.setText("● GAME WATCHER ACTIVE — Automatically boosts detected games on launch")
            self.lbl_active_boost.setStyleSheet(f"color: {COLORS['success']}; font-weight: 800; font-size: 12px;")
        else:
            self.lbl_active_boost.setText("○ GAME WATCHER PAUSED — Auto-boost disabled (you can still launch games manually)")
            self.lbl_active_boost.setStyleSheet(f"color: {COLORS['warning']}; font-weight: 800; font-size: 12px;")

    def _on_watcher_switch_toggled(self, checked: bool):
        self.config_mgr.set("game_watcher_enabled", checked)
        self._refresh_watcher_banner(checked)
        self.watcher_toggled.emit(checked)

    def _make_fallback_pixmap(self, name: str, platform: str, size: int = 52) -> QPixmap:
        bg_hex, fg_hex = _PLATFORM_BADGE_COLORS.get(platform, ("#1E293B", COLORS["primary"]))
        pm = QPixmap(size, size)
        pm.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        grad = QLinearGradient(0, 0, size, size)
        grad.setColorAt(0.0, QColor(bg_hex))
        grad.setColorAt(1.0, QColor(fg_hex).darker(180))
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, size, size), size * 0.22, size * 0.22)
        painter.fillPath(path, grad)
        painter.setPen(QColor(fg_hex))
        letter = (name.strip()[:1] or "G").upper()
        painter.setFont(QFont("Segoe UI", max(12, int(size * 0.44)), QFont.Weight.ExtraBold))
        painter.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, letter)
        painter.end()
        return pm

    @staticmethod
    def _crop_transparent_margins(pm: QPixmap) -> QPixmap:
        """
        Crops empty transparent margins around Windows SHIL_JUMBO icons.
        Older executables (e.g. Borderlands 2, VALORANT) often return a 32x32 or 48x48
        icon pinned to the top-left corner of a 256x256 transparent canvas; cropping
        before scaling restores crisp full-size icons.
        """
        try:
            img = pm.toImage().convertToFormat(pm.toImage().Format.Format_RGBA8888)
            w, h = img.width(), img.height()
            if w <= 0 or h <= 0:
                return pm
            ptr = img.constBits()
            ptr.setsize(img.sizeInBytes())
            alpha = bytes(ptr)[3::4]

            min_x, min_y = w, h
            max_x, max_y = -1, -1
            for y in range(h):
                row = alpha[y * w:(y + 1) * w]
                if any(b > 12 for b in row):
                    if y < min_y:
                        min_y = y
                    if y > max_y:
                        max_y = y
                    # Find first and last opaque pixel in this row
                    for x, b in enumerate(row):
                        if b > 12:
                            if x < min_x:
                                min_x = x
                            break
                    for x in range(w - 1, -1, -1):
                        if row[x] > 12:
                            if x > max_x:
                                max_x = x
                            break

            if max_x < min_x or max_y < min_y:
                return pm

            cw = max_x - min_x + 1
            ch = max_y - min_y + 1
            # Add a tiny 1px breathing margin if possible, then crop to a centered square
            side = max(cw, ch)
            pad_x = (side - cw) // 2
            pad_y = (side - ch) // 2
            cropped = img.copy(min_x, min_y, cw, ch)
            square = QPixmap(side, side)
            square.fill(Qt.GlobalColor.transparent)
            p = QPainter(square)
            p.drawImage(pad_x, pad_y, cropped)
            p.end()
            return square
        except Exception:
            return pm

    def _extract_game_pixmap(self, exe_path: str, name: str, platform: str, size: int = 52) -> QPixmap:
        """Extracts a crisp, auto-cropped executable icon with clean monogram fallback."""
        if exe_path and os.path.exists(exe_path):
            try:
                icon = self.icon_provider.icon(QFileInfo(exe_path))
                if not icon.isNull():
                    # Request largest native bitmap (keeps full 32x32/48x48 pixels inside 256x256 jumbo frames)
                    avail = icon.availableSizes()
                    best_sz = max(avail, key=lambda s: s.width() * s.height()) if avail else QSize(256, 256)
                    req_w = max(best_sz.width(), size)
                    req_h = max(best_sz.height(), size)
                    pm = icon.pixmap(req_w, req_h)
                    if not pm.isNull() and pm.width() >= 16:
                        pm = self._crop_transparent_margins(pm)
                        return pm.scaled(
                            size, size,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation
                        )
            except Exception:
                pass
        return self._make_fallback_pixmap(name, platform, size=size)

    def refresh_games(self):
        self.games = GameEngine.scan_installed_games()
        self._populate_list(self.games)

    def _populate_list(self, games):
        filter_text = self.search_input.text().lower().strip()
        filtered = [g for g in games if filter_text in g["name"].lower() or filter_text in g["platform"].lower()]

        self.lbl_game_count.setText(f"{len(filtered)} game{'s' if len(filtered) != 1 else ''}")
        self.list_games.clear()

        for g in filtered:
            exe_path = g.get("exe_path", "")
            pm = self._extract_game_pixmap(exe_path, g["name"], g["platform"], size=34)
            item = QListWidgetItem(QIcon(pm), f"  {g['name']}\n  {g['platform']}")
            item.setSizeHint(QSize(0, 52))
            item.setData(Qt.ItemDataRole.UserRole, g)
            self.list_games.addItem(item)

        if self.list_games.count() > 0:
            self.list_games.setCurrentRow(0)
        else:
            self.selected_game = None
            self.lbl_selected_title.setText("No games detected yet")
            self.lbl_platform_pill.setText("Library")
            self.lbl_selected_meta.setText("Click '+ Add Local Game' to add any game executable.")
            self.lbl_game_icon_large.setPixmap(self._make_fallback_pixmap("G", "Local Game", size=52))
            self.btn_remove_custom.setVisible(False)

    def _filter_games_list(self):
        self._populate_list(self.games)

    def _on_game_selected(self, row: int):
        if row < 0:
            return
        item = self.list_games.item(row)
        if not item:
            return

        self.selected_game = item.data(Qt.ItemDataRole.UserRole)
        g = self.selected_game

        self.lbl_selected_title.setText(g["name"])
        platform = g.get("platform", "Local Game")
        bg_hex, fg_hex = _PLATFORM_BADGE_COLORS.get(platform, (COLORS["primary_light"], COLORS["primary"]))
        self.lbl_platform_pill.setText(platform)
        self.lbl_platform_pill.setStyleSheet(f"""
            background-color: {bg_hex};
            color: {fg_hex};
            font-size: 11px;
            font-weight: 800;
            padding: 2px 9px;
            border-radius: 6px;
        """)
        self.lbl_selected_meta.setText(f"Executable: {g.get('exe_name') or 'Auto-detect'}")
        self.btn_remove_custom.setVisible(str(g.get("id", "")).startswith("custom_"))

        # Crisp 52x52 game icon inside the 64x64 rounded badge
        pm = self._extract_game_pixmap(g.get("exe_path", ""), g["name"], platform, size=52)
        self.lbl_game_icon_large.setPixmap(pm)

        # Settings
        settings = g.get("settings", DEFAULT_GAME_SETTINGS)
        prio = settings.get("priority", "High")
        idx = self.combo_prio.findText(prio)
        if idx >= 0:
            self.combo_prio.setCurrentIndex(idx)

        self.sw_autokill.setChecked(settings.get("auto_kill_blacklist", True))
        self.sw_explorer.setChecked(settings.get("auto_kill_explorer", False))
        self.sw_clean_ram.setChecked(settings.get("auto_clean_ram", True))

    def _show_profile_toast(self, msg: str):
        self.lbl_profile_toast.setText(msg)
        self.lbl_profile_toast.setVisible(True)
        QTimer.singleShot(2500, lambda: self.lbl_profile_toast.setVisible(False))

    def _on_save_profile_clicked(self, silent: bool = False):
        if not self.selected_game:
            return

        new_settings = {
            "priority": self.combo_prio.currentText(),
            "auto_kill_blacklist": self.sw_autokill.isChecked(),
            "auto_kill_explorer": self.sw_explorer.isChecked(),
            "auto_clean_ram": self.sw_clean_ram.isChecked()
        }

        self.selected_game["settings"] = new_settings
        GameEngine.update_game_settings(self.selected_game["id"], new_settings)
        if not silent:
            self._show_profile_toast(f"✓ Optimization profile for '{self.selected_game['name']}' saved!")

    def _on_launch_clicked(self):
        if not self.selected_game:
            return

        self._on_save_profile_clicked(silent=True)

        ok, msg = GameEngine.launch_game(self.selected_game)
        if ok:
            self.game_launched.emit(self.selected_game["name"])
            self.set_active_boost_status(self.selected_game["name"], "Game launched — Optimizations active!")
        else:
            QMessageBox.warning(self, "Launch Notice", msg)

    def _on_add_local_game_clicked(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Game Executable",
            "C:\\",
            "Executable Files (*.exe)"
        )
        if not file_path:
            return

        base_name = os.path.splitext(os.path.basename(file_path))[0]
        ok, msg = GameEngine.add_custom_game(base_name, file_path)
        if ok:
            self.refresh_games()
            self._show_profile_toast(f"✓ {msg}")
        else:
            QMessageBox.warning(self, "Notice", msg)

    def _on_remove_custom_clicked(self):
        if not self.selected_game:
            return
        ok, msg = GameEngine.remove_custom_game(self.selected_game["id"])
        if ok:
            self.refresh_games()
            self._show_profile_toast(f"✓ {msg}")

    def set_active_boost_status(self, game_name: str, action_summary: str):
        self.lbl_active_boost.setText(f"🔥 BOOSTED: {game_name.upper()} • {action_summary}")
        self.lbl_active_boost.setStyleSheet(f"color: {COLORS['success']}; font-weight: 800; font-size: 12px;")

    def set_game_closed_status(self, game_name: str):
        if self.sw_watcher.isChecked():
            self.lbl_active_boost.setText(f"✓ {game_name} closed — System restored to normal mode.")
            self.lbl_active_boost.setStyleSheet(f"color: {COLORS['primary']}; font-weight: 800; font-size: 12px;")
        else:
            self._refresh_watcher_banner(False)
