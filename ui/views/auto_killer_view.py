"""
Wingame Auto-Killer & Blacklist — Bento Redesign (BETA-0.20A).
100% dynamic 5-theme COLORS styling, sleek Bento Hero control banner,
compact KPI strip, and airy 2-column Bento split (Targets + Live Kill Feed).
"""

from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QListWidget, QListWidgetItem, QTableWidget,
    QTableWidgetItem, QHeaderView, QFrame, QMessageBox, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QBrush, QFont
from config import ConfigManager
from ui.animated_widgets import AnimatedButton, AnimatedToggleSwitch, ModernIntervalStepper
from ui.styles import COLORS


class AutoKillerStatCard(QFrame):
    """Theme-aware Bento KPI card for Auto-Killer metrics."""
    def __init__(self, title: str, initial_val: str, subtitle: str, bg_key: str, fg_key: str, icon_symbol: str, parent=None):
        super().__init__(parent)
        self.setObjectName("AutoKillBentoKpi")
        self.setStyleSheet(f"""
            QFrame#AutoKillBentoKpi {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        self.lbl_icon = QLabel(icon_symbol)
        self.lbl_icon.setFixedSize(42, 42)
        self.lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_icon_colors(COLORS[bg_key], COLORS[fg_key])
        layout.addWidget(self.lbl_icon)

        info_box = QVBoxLayout()
        info_box.setSpacing(1)
        self.lbl_title = QLabel(title)
        self.lbl_title.setStyleSheet(f"font-size: 10px; font-weight: 800; color: {COLORS['text_muted']}; letter-spacing: 0.5px;")
        self.lbl_val = QLabel(initial_val)
        self.lbl_val.setStyleSheet(f"font-size: 18px; font-weight: 900; color: {COLORS['text_primary']};")
        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setStyleSheet(f"font-size: 11px; color: {COLORS['text_secondary']};")
        info_box.addWidget(self.lbl_title)
        info_box.addWidget(self.lbl_val)
        info_box.addWidget(self.lbl_sub)
        layout.addLayout(info_box, 1)

    def set_icon_colors(self, bg_hex: str, fg_hex: str):
        self.lbl_icon.setStyleSheet(f"""
            background-color: {bg_hex};
            color: {fg_hex};
            border-radius: 11px;
            font-size: 19px;
            font-weight: 800;
        """)

    def set_value(self, val_text: str, sub_text: str = None):
        self.lbl_val.setText(val_text)
        if sub_text:
            self.lbl_sub.setText(sub_text)


class AutoKillerView(QWidget):
    blacklist_updated = pyqtSignal()
    interval_changed = pyqtSignal(int)
    toggle_active = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config_mgr = ConfigManager()
        self._setup_ui()
        self.refresh_blacklist()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(14)

        # ---- HEADER ----
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        lbl_title = QLabel("Auto-Killer & Blacklist")
        lbl_title.setStyleSheet(f"font-size: 24px; font-weight: 900; color: {COLORS['text_primary']};")
        lbl_sub = QLabel("Ultra-fast background termination loop with PID immunity, process-tree cleanup & auto explorer.exe recovery")
        lbl_sub.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        layout.addLayout(title_box)

        # ---- BENTO KPI ROW ----
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)

        is_active = self.config_mgr.get("auto_kill_enabled", False)
        ms = self.config_mgr.get("auto_kill_interval_ms", 250)

        self.card_status = AutoKillerStatCard(
            "LOOP ENGINE STATUS",
            f"ACTIVE ({ms}ms)" if is_active else "PAUSED",
            "Continuous task scanner",
            "tweaks_bg" if is_active else "danger_light",
            "tweaks_fg" if is_active else "danger",
            "⚡"
        )
        targets_count = len(self.config_mgr.get("blacklist", []))
        self.card_targets = AutoKillerStatCard(
            "BLACKLISTED TARGETS",
            f"{targets_count} Targets",
            "Monitored for instant force-kill",
            "cpu_bg", "cpu_fg", "🎯"
        )
        self.card_kills = AutoKillerStatCard(
            "TOTAL ELIMINATIONS",
            "0 Kills",
            "Processes terminated cleanly",
            "ram_bg", "ram_fg", "🛡️"
        )
        stats_row.addWidget(self.card_status, 1)
        stats_row.addWidget(self.card_targets, 1)
        stats_row.addWidget(self.card_kills, 1)
        layout.addLayout(stats_row)

        # ---- BENTO CONTROL BAR ----
        ctrl_card = QFrame()
        ctrl_card.setObjectName("AutoKillCtrlBento")
        ctrl_card.setStyleSheet(f"""
            QFrame#AutoKillCtrlBento {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        ctrl_layout = QHBoxLayout(ctrl_card)
        ctrl_layout.setContentsMargins(18, 12, 18, 12)
        ctrl_layout.setSpacing(16)

        self.toggle_switch = AnimatedToggleSwitch(checked=is_active)
        self.toggle_switch.toggled.connect(self._on_switch_toggled)
        self.lbl_switch_status = QLabel(
            f"MONITORING ACTIVE ({ms}ms)" if is_active else "MONITORING PAUSED"
        )
        status_color = COLORS["success"] if is_active else COLORS["danger"]
        self.lbl_switch_status.setStyleSheet(f"font-weight: 800; color: {status_color}; font-size: 13px;")
        ctrl_layout.addWidget(self.toggle_switch)
        ctrl_layout.addWidget(self.lbl_switch_status)

        sep1 = QFrame()
        sep1.setFixedSize(1, 24)
        sep1.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
        ctrl_layout.addWidget(sep1)

        lbl_interval = QLabel("Scan Interval:")
        lbl_interval.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 12px; font-weight: 700;")
        ctrl_layout.addWidget(lbl_interval)

        self.spin_interval = ModernIntervalStepper(value=ms, min_val=50, max_val=10000, step=50)
        self.spin_interval.valueChanged.connect(self._on_interval_changed)
        ctrl_layout.addWidget(self.spin_interval)

        lbl_unit = QLabel("ms")
        lbl_unit.setStyleSheet(f"color: {COLORS['text_primary']}; font-weight: 800; font-size: 12px;")
        ctrl_layout.addWidget(lbl_unit)

        sep2 = QFrame()
        sep2.setFixedSize(1, 24)
        sep2.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
        ctrl_layout.addWidget(sep2)

        self.sw_tree = AnimatedToggleSwitch(checked=self.config_mgr.get("kill_children", True))
        self.sw_tree.toggled.connect(self._on_tree_toggled)
        lbl_tree = QLabel("Kill process tree")
        lbl_tree.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: 12px; font-weight: 700;")
        ctrl_layout.addWidget(self.sw_tree)
        ctrl_layout.addWidget(lbl_tree)
        ctrl_layout.addStretch()
        layout.addWidget(ctrl_card)

        # ---- 2-COLUMN BENTO SPLIT ----
        split_layout = QHBoxLayout()
        split_layout.setSpacing(14)

        # LEFT BENTO CARD: Blacklist
        left_card = QFrame()
        left_card.setObjectName("AutoKillLeftBento")
        left_card.setStyleSheet(f"""
            QFrame#AutoKillLeftBento {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        left_box = QVBoxLayout(left_card)
        left_box.setContentsMargins(16, 14, 16, 14)
        left_box.setSpacing(10)

        lbl_bl_title = QLabel("🎯 Blacklisted Targets")
        lbl_bl_title.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {COLORS['text_primary']};")
        left_box.addWidget(lbl_bl_title)

        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        self.txt_new_proc = QLineEdit()
        self.txt_new_proc.setPlaceholderText("Process name (e.g. EpicGamesLauncher.exe)")
        self.txt_new_proc.returnPressed.connect(self._add_process_to_blacklist)
        add_row.addWidget(self.txt_new_proc, 1)

        self.btn_add = AnimatedButton("+ Add", variant="primary", compact=True)
        self.btn_add.setFixedHeight(34)
        self.btn_add.clicked.connect(self._add_process_to_blacklist)
        add_row.addWidget(self.btn_add)
        left_box.addLayout(add_row)

        presets_row = QHBoxLayout()
        presets_row.setSpacing(6)
        lbl_presets = QLabel("Quick:")
        lbl_presets.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['text_muted']};")
        presets_row.addWidget(lbl_presets)

        for p_name in ["EpicGamesLauncher.exe", "Discord.exe", "Spotify.exe", "explorer.exe"]:
            btn_p = QPushButton(f"+ {p_name.replace('.exe', '')}")
            btn_p.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_p.setToolTip(f"Add {p_name} to Auto-Kill blacklist")
            btn_p.setStyleSheet(f"""
                QPushButton {{
                    background-color: {COLORS['bg_table_header']};
                    color: {COLORS['primary']};
                    border: 1px solid {COLORS['border']};
                    border-radius: 7px;
                    padding: 4px 9px;
                    font-size: 11px;
                    font-weight: 700;
                }}
                QPushButton:hover {{
                    background-color: {COLORS['primary_light']};
                    border-color: {COLORS['primary']};
                }}
            """)
            btn_p.clicked.connect(lambda _, n=p_name: self._quick_add_preset(n))
            presets_row.addWidget(btn_p)
        presets_row.addStretch()
        left_box.addLayout(presets_row)

        self.list_blacklist = QListWidget()
        self.list_blacklist.setStyleSheet(f"""
            QListWidget {{
                background-color: {COLORS['bg_table_header']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
                padding: 6px;
                outline: none;
            }}
            QListWidget::item {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 9px;
                padding: 9px 12px;
                margin-bottom: 5px;
                color: {COLORS['text_primary']};
                font-weight: 700;
                font-size: 12px;
            }}
            QListWidget::item:hover {{
                background-color: {COLORS['bg_card_hover']};
            }}
            QListWidget::item:selected {{
                background-color: {COLORS['primary_light']};
                border-color: {COLORS['primary']};
                color: {COLORS['primary']};
            }}
        """)
        left_box.addWidget(self.list_blacklist, 1)

        self.btn_remove = AnimatedButton("🗑️ Remove Selected Target", variant="secondary", compact=True)
        self.btn_remove.setFixedHeight(34)
        self.btn_remove.clicked.connect(self._remove_selected_from_blacklist)
        left_box.addWidget(self.btn_remove)

        split_layout.addWidget(left_card, 1)

        # RIGHT BENTO CARD: Live Execution Feed
        right_card = QFrame()
        right_card.setObjectName("AutoKillRightBento")
        right_card.setStyleSheet(f"""
            QFrame#AutoKillRightBento {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        right_box = QVBoxLayout(right_card)
        right_box.setContentsMargins(16, 14, 16, 14)
        right_box.setSpacing(10)

        log_top = QHBoxLayout()
        lbl_log_title = QLabel("⚡ Live Execution Kill Feed")
        lbl_log_title.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {COLORS['text_primary']};")
        log_top.addWidget(lbl_log_title)
        log_top.addStretch()

        self.btn_clear_log = AnimatedButton("Clear Feed", variant="secondary", compact=True)
        self.btn_clear_log.setFixedHeight(28)
        self.btn_clear_log.clicked.connect(self._clear_logs)
        log_top.addWidget(self.btn_clear_log)
        right_box.addLayout(log_top)

        self.log_table = QTableWidget()
        self.log_table.setColumnCount(4)
        self.log_table.setHorizontalHeaderLabels(["Time", "Target Executable", "PID", "Result"])
        header = self.log_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.log_table.setColumnWidth(0, 78)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.log_table.setColumnWidth(2, 74)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.log_table.setColumnWidth(3, 120)
        self.log_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.log_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.log_table.verticalHeader().setVisible(False)
        self.log_table.verticalHeader().setDefaultSectionSize(38)
        self.log_table.setShowGrid(False)
        self.log_table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {COLORS['bg_table_header']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
                outline: none;
                color: {COLORS['text_primary']};
            }}
            QTableWidget::item {{
                padding: 5px 10px;
                border-bottom: 1px solid {COLORS['border']};
                color: {COLORS['text_primary']};
            }}
        """)
        right_box.addWidget(self.log_table, 1)

        split_layout.addWidget(right_card, 1)
        layout.addLayout(split_layout, 1)

    def _quick_add_preset(self, exe_name: str):
        success, msg = self.add_target(exe_name)
        if not success:
            QMessageBox.information(self, "Preset Notice", msg)

    def refresh_blacklist(self):
        try:
            self.list_blacklist.clear()
            blacklist = self.config_mgr.get("blacklist", [])
            for name in blacklist:
                item = QListWidgetItem(f"🎯   {name}")
                item.setData(Qt.ItemDataRole.UserRole, name)
                self.list_blacklist.addItem(item)
            self.card_targets.set_value(f"{len(blacklist)} Targets", "Active blacklisted executables")
        except Exception as e:
            print(f"[AutoKillerView] refresh_blacklist error: {e}")

    def add_target(self, process_name: str) -> tuple[bool, str]:
        success, msg = self.config_mgr.add_to_blacklist(process_name)
        if success:
            self.refresh_blacklist()
            self.blacklist_updated.emit()
        return success, msg

    def _add_process_to_blacklist(self):
        try:
            name = self.txt_new_proc.text().strip()
            if not name:
                return
            success, message = self.add_target(name)
            if success:
                self.txt_new_proc.clear()
            else:
                QMessageBox.warning(self, "Invalid Target", message)
        except Exception as e:
            print(f"[AutoKillerView] _add_process_to_blacklist error: {e}")

    def _remove_selected_from_blacklist(self):
        try:
            current_item = self.list_blacklist.currentItem()
            if not current_item:
                return
            name = current_item.data(Qt.ItemDataRole.UserRole)
            if name:
                self.config_mgr.remove_from_blacklist(name)
                self.refresh_blacklist()
                self.blacklist_updated.emit()
        except Exception as e:
            print(f"[AutoKillerView] _remove_selected_from_blacklist error: {e}")

    def _on_switch_toggled(self, checked: bool):
        self.config_mgr.set("auto_kill_enabled", checked)
        ms = self.spin_interval.value()
        if checked:
            self.lbl_switch_status.setText(f"MONITORING ACTIVE ({ms}ms)")
            self.lbl_switch_status.setStyleSheet(f"font-weight: 800; color: {COLORS['success']}; font-size: 13px;")
            self.card_status.set_value(f"ACTIVE ({ms}ms)", "Continuous task scanner")
            self.card_status.set_icon_colors(COLORS["tweaks_bg"], COLORS["tweaks_fg"])
        else:
            self.lbl_switch_status.setText("MONITORING PAUSED")
            self.lbl_switch_status.setStyleSheet(f"font-weight: 800; color: {COLORS['danger']}; font-size: 13px;")
            self.card_status.set_value("PAUSED", "Click switch to resume")
            self.card_status.set_icon_colors(COLORS["danger_light"], COLORS["danger"])
        self.toggle_active.emit(checked)

    def _on_interval_changed(self, val: int):
        self.interval_changed.emit(val)
        if self.toggle_switch.isChecked():
            self.lbl_switch_status.setText(f"MONITORING ACTIVE ({val}ms)")
            self.card_status.set_value(f"ACTIVE ({val}ms)")

    def _on_tree_toggled(self, checked: bool):
        self.config_mgr.set("kill_children", checked)
        self.blacklist_updated.emit()

    def _create_badge_widget(self, text: str, bg_color: str, fg_color: str) -> QWidget:
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        c_layout = QHBoxLayout(container)
        c_layout.setContentsMargins(2, 2, 2, 2)
        c_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(f"""
            background-color: {bg_color};
            color: {fg_color};
            border: 1px solid {COLORS['border']};
            border-radius: 6px;
            padding: 2px 9px;
            font-size: 10px;
            font-weight: 800;
        """)
        c_layout.addWidget(lbl)
        return container

    def add_kill_log(self, name: str, pid: int, success: bool, message: str, time_str: str):
        try:
            self.log_table.setUpdatesEnabled(False)
            self.log_table.insertRow(0)

            time_item = QTableWidgetItem(time_str)
            time_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            time_item.setForeground(QBrush(QColor(COLORS["text_secondary"])))
            self.log_table.setItem(0, 0, time_item)

            name_item = QTableWidgetItem(f"  {name}")
            name_item.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            name_item.setForeground(QBrush(QColor(COLORS["text_primary"])))
            self.log_table.setItem(0, 1, name_item)

            pid_widget = self._create_badge_widget(str(pid), COLORS["bg_card_hover"], COLORS["text_secondary"])
            self.log_table.setCellWidget(0, 2, pid_widget)

            if success:
                res_widget = self._create_badge_widget("● KILLED", COLORS["tweaks_bg"], COLORS["tweaks_fg"])
            else:
                res_widget = self._create_badge_widget("✕ FAILED", COLORS["danger_light"], COLORS["danger"])
            self.log_table.setCellWidget(0, 3, res_widget)

            if self.log_table.rowCount() > 200:
                self.log_table.removeRow(self.log_table.rowCount() - 1)
        except Exception as e:
            print(f"[AutoKillerView] add_kill_log error: {e}")
        finally:
            self.log_table.setUpdatesEnabled(True)

    def update_stats(self, total_killed: int, scan_count: int):
        try:
            self.card_kills.set_value(f"{total_killed} Kills", "Zero CPU waste achieved")
        except Exception:
            pass

    def add_explorer_restored_log(self, message: str):
        try:
            self.log_table.setUpdatesEnabled(False)
            self.log_table.insertRow(0)

            time_item = QTableWidgetItem(datetime.now().strftime("%H:%M:%S"))
            time_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            time_item.setForeground(QBrush(QColor(COLORS["text_secondary"])))
            self.log_table.setItem(0, 0, time_item)

            name_item = QTableWidgetItem("  explorer.exe (Auto-Restored)")
            name_item.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            name_item.setForeground(QBrush(QColor(COLORS["primary"])))
            self.log_table.setItem(0, 1, name_item)

            self.log_table.setCellWidget(0, 2, self._create_badge_widget("SHELL", COLORS["primary_light"], COLORS["primary"]))
            self.log_table.setCellWidget(0, 3, self._create_badge_widget("↻ RESTORED", COLORS["cpu_bg"], COLORS["cpu_fg"]))
        except Exception as e:
            print(f"[AutoKillerView] add_explorer_restored_log error: {e}")
        finally:
            self.log_table.setUpdatesEnabled(True)

    def _clear_logs(self):
        try:
            self.log_table.setRowCount(0)
        except Exception:
            pass
