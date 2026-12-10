"""
Wingame Startup Manager — Bento Redesign (BETA-0.20A).
100% dynamic 5-theme COLORS styling, sleek Bento KPI tiles, segmented tab pill
switcher (Startup Apps / Boot Services), and zero-clutter single-screen layout.
"""

import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QStackedWidget,
    QFrame, QMessageBox, QPushButton, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QBrush, QFont
from core.startup_engine import StartupEngine
from core.services_engine import ServicesEngine
from ui.animated_widgets import AnimatedButton
from ui.styles import COLORS


class StartupStatCard(QFrame):
    """Theme-aware Bento KPI tile for startup metrics."""
    def __init__(self, title: str, initial_val: str, subtitle: str, bg_key: str, fg_key: str, icon_symbol: str, parent=None):
        super().__init__(parent)
        self.setObjectName("StartupBentoKpi")
        self.setStyleSheet(f"""
            QFrame#StartupBentoKpi {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        lbl_icon = QLabel(icon_symbol)
        lbl_icon.setFixedSize(42, 42)
        lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_icon.setStyleSheet(f"""
            background-color: {COLORS[bg_key]};
            color: {COLORS[fg_key]};
            border-radius: 11px;
            font-size: 19px;
            font-weight: 800;
        """)
        layout.addWidget(lbl_icon)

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

    def set_value(self, val_text: str, sub_text: str = None):
        self.lbl_val.setText(val_text)
        if sub_text:
            self.lbl_sub.setText(sub_text)


class StartupView(QWidget):
    add_to_blacklist_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cached_apps = []
        self.cached_services = []
        self.active_filter = "all"
        self._active_mode = 0  # 0 = Apps, 1 = Boot Services
        self._setup_ui()
        self.refresh_all()

    def _pill_qss(self) -> str:
        return f"""
            QPushButton {{
                background-color: {COLORS['bg_table_header']};
                color: {COLORS['text_secondary']};
                border: 1px solid {COLORS['border']};
                border-radius: 9px;
                padding: 6px 13px;
                font-weight: 700;
                font-size: 12px;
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

    def _table_qss(self) -> str:
        return f"""
            QTableWidget {{
                background-color: {COLORS['bg_table_header']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
                outline: none;
                color: {COLORS['text_primary']};
            }}
            QTableWidget::item {{
                padding: 7px 12px;
                border-bottom: 1px solid {COLORS['border']};
                color: {COLORS['text_primary']};
            }}
            QTableWidget::item:selected {{
                background-color: {COLORS['primary_light']};
                color: {COLORS['primary']};
            }}
        """

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(14)

        # ---- HEADER ----
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        lbl_title = QLabel("Startup Manager")
        lbl_title.setStyleSheet(f"font-size: 24px; font-weight: 900; color: {COLORS['text_primary']};")
        lbl_sub = QLabel("Manage Windows boot applications and automatic services for faster startup and free RAM")
        lbl_sub.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        top_bar.addLayout(title_box, 1)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Search startup apps or services...")
        self.search_input.setFixedWidth(250)
        self.search_input.textChanged.connect(self._filter_current_tab)
        top_bar.addWidget(self.search_input)

        self.btn_refresh = AnimatedButton("🔄 Refresh", variant="secondary", compact=True)
        self.btn_refresh.setFixedHeight(34)
        self.btn_refresh.clicked.connect(self.refresh_all)
        top_bar.addWidget(self.btn_refresh)
        layout.addLayout(top_bar)

        # ---- BENTO KPI ROW ----
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)

        self.card_total = StartupStatCard(
            "TOTAL APPLICATIONS", "0 Apps", "Registry & Startup folders", "cpu_bg", "cpu_fg", "🚀"
        )
        self.card_enabled = StartupStatCard(
            "ENABLED AT BOOT", "0 Active", "Launches automatically on boot", "tweaks_bg", "tweaks_fg", "⚡"
        )
        self.card_disabled = StartupStatCard(
            "OPTIMIZED / BLOCKED", "0 Disabled", "Boot time & background RAM saved", "ram_bg", "ram_fg", "🛡️"
        )
        stats_row.addWidget(self.card_total, 1)
        stats_row.addWidget(self.card_enabled, 1)
        stats_row.addWidget(self.card_disabled, 1)
        layout.addLayout(stats_row)

        # ---- MAIN BENTO CARD ----
        main_card = QFrame()
        main_card.setObjectName("StartupBentoMain")
        main_card.setStyleSheet(f"""
            QFrame#StartupBentoMain {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        mc_lay = QVBoxLayout(main_card)
        mc_lay.setContentsMargins(16, 14, 16, 14)
        mc_lay.setSpacing(12)

        # Top Bento Switcher + Filter Row
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        # Segmented Mode Switcher
        seg_wrap = QFrame()
        seg_wrap.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['bg_table_header']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
            }}
        """)
        seg_lay = QHBoxLayout(seg_wrap)
        seg_lay.setContentsMargins(4, 4, 4, 4)
        seg_lay.setSpacing(4)

        mode_qss = f"""
            QPushButton {{
                background: transparent;
                color: {COLORS['text_secondary']};
                border: none;
                border-radius: 7px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 800;
            }}
            QPushButton:hover {{ color: {COLORS['text_primary']}; }}
            QPushButton:checked {{
                background-color: {COLORS['primary']};
                color: #FFFFFF;
            }}
        """
        self.btn_mode_apps = QPushButton("🚀 Startup Apps")
        self.btn_mode_apps.setCheckable(True)
        self.btn_mode_apps.setChecked(True)
        self.btn_mode_apps.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mode_apps.setStyleSheet(mode_qss)
        self.btn_mode_apps.clicked.connect(lambda: self._switch_mode(0))

        self.btn_mode_svcs = QPushButton("⚙ Boot Services")
        self.btn_mode_svcs.setCheckable(True)
        self.btn_mode_svcs.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mode_svcs.setStyleSheet(mode_qss)
        self.btn_mode_svcs.clicked.connect(lambda: self._switch_mode(1))

        seg_lay.addWidget(self.btn_mode_apps)
        seg_lay.addWidget(self.btn_mode_svcs)
        toolbar.addWidget(seg_wrap)

        toolbar.addSpacing(8)

        # App Filter Pills (visible in Apps mode)
        self.filter_container = QWidget()
        f_lay = QHBoxLayout(self.filter_container)
        f_lay.setContentsMargins(0, 0, 0, 0)
        f_lay.setSpacing(6)

        self.btn_f_all = QPushButton("All")
        self.btn_f_enabled = QPushButton("● Enabled")
        self.btn_f_disabled = QPushButton("○ Disabled")
        self.filter_buttons = [self.btn_f_all, self.btn_f_enabled, self.btn_f_disabled]
        for b in self.filter_buttons:
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(self._pill_qss())
            f_lay.addWidget(b)
        self.btn_f_all.setChecked(True)
        self.btn_f_all.clicked.connect(lambda: self._set_app_filter("all"))
        self.btn_f_enabled.clicked.connect(lambda: self._set_app_filter("enabled"))
        self.btn_f_disabled.clicked.connect(lambda: self._set_app_filter("disabled"))
        toolbar.addWidget(self.filter_container)

        toolbar.addStretch()

        self.lbl_count = QLabel("0 items")
        self.lbl_count.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 12px; font-weight: 600;")
        toolbar.addWidget(self.lbl_count)
        mc_lay.addLayout(toolbar)

        # Stacked Views (0 = Apps, 1 = Services)
        self.stack = QStackedWidget()

        # --- PAGE 0: APPS ---
        page_apps = QWidget()
        p0 = QVBoxLayout(page_apps)
        p0.setContentsMargins(0, 0, 0, 0)
        p0.setSpacing(12)

        self.table_apps = QTableWidget()
        self.table_apps.setColumnCount(4)
        self.table_apps.setHorizontalHeaderLabels([
            "Application Name", "Location", "Executable Path", "Status"
        ])
        h1 = self.table_apps.horizontalHeader()
        h1.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.table_apps.setColumnWidth(0, 220)
        h1.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table_apps.setColumnWidth(1, 210)
        h1.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        h1.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table_apps.setColumnWidth(3, 128)
        self.table_apps.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_apps.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table_apps.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_apps.verticalHeader().setVisible(False)
        self.table_apps.verticalHeader().setDefaultSectionSize(44)
        self.table_apps.setShowGrid(False)
        self.table_apps.setStyleSheet(self._table_qss())
        p0.addWidget(self.table_apps, 1)

        act_row1 = QHBoxLayout()
        act_row1.setSpacing(8)
        lbl_hint = QLabel("💡 Select an application to enable, disable, or route to Auto-Killer")
        lbl_hint.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px; font-weight: 600;")
        act_row1.addWidget(lbl_hint)
        act_row1.addStretch()

        self.btn_toggle_app = AnimatedButton("🔄 Enable / Disable", variant="primary", compact=True)
        self.btn_toggle_app.setFixedHeight(34)
        self.btn_toggle_app.clicked.connect(self._on_toggle_app_clicked)
        act_row1.addWidget(self.btn_toggle_app)

        self.btn_open_app = AnimatedButton("📂 Open Location", variant="secondary", compact=True)
        self.btn_open_app.setFixedHeight(34)
        self.btn_open_app.clicked.connect(self._on_open_app_clicked)
        act_row1.addWidget(self.btn_open_app)

        self.btn_kill_app = AnimatedButton("🎯 Add to Auto-Kill", variant="danger", compact=True)
        self.btn_kill_app.setFixedHeight(34)
        self.btn_kill_app.clicked.connect(self._on_add_app_to_autokill)
        act_row1.addWidget(self.btn_kill_app)
        p0.addLayout(act_row1)
        self.stack.addWidget(page_apps)

        # --- PAGE 1: BOOT SERVICES ---
        page_svcs = QWidget()
        p1 = QVBoxLayout(page_svcs)
        p1.setContentsMargins(0, 0, 0, 0)
        p1.setSpacing(12)

        self.table_svcs = QTableWidget()
        self.table_svcs.setColumnCount(4)
        self.table_svcs.setHorizontalHeaderLabels([
            "Service Name", "Display Name", "Executable Image Path", "Startup Mode"
        ])
        h2 = self.table_svcs.horizontalHeader()
        h2.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.table_svcs.setColumnWidth(0, 180)
        h2.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.table_svcs.setColumnWidth(1, 240)
        h2.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        h2.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table_svcs.setColumnWidth(3, 136)
        self.table_svcs.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_svcs.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table_svcs.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_svcs.verticalHeader().setVisible(False)
        self.table_svcs.verticalHeader().setDefaultSectionSize(44)
        self.table_svcs.setShowGrid(False)
        self.table_svcs.setStyleSheet(self._table_qss())
        p1.addWidget(self.table_svcs, 1)

        act_row2 = QHBoxLayout()
        act_row2.setSpacing(8)
        lbl_s_hint = QLabel("💡 For 1-click safe batch optimization with backup/restore, use the Services tab")
        lbl_s_hint.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px; font-weight: 600;")
        act_row2.addWidget(lbl_s_hint)
        act_row2.addStretch()

        self.btn_disable_svc = AnimatedButton("⚙ Disable at Startup", variant="primary", compact=True)
        self.btn_disable_svc.setFixedHeight(34)
        self.btn_disable_svc.clicked.connect(self._on_disable_service_clicked)
        act_row2.addWidget(self.btn_disable_svc)

        self.btn_stop_svc = AnimatedButton("🛑 Stop Service", variant="danger", compact=True)
        self.btn_stop_svc.setFixedHeight(34)
        self.btn_stop_svc.clicked.connect(self._on_stop_service_clicked)
        act_row2.addWidget(self.btn_stop_svc)

        self.btn_open_svc = AnimatedButton("📂 Open Location", variant="secondary", compact=True)
        self.btn_open_svc.setFixedHeight(34)
        self.btn_open_svc.clicked.connect(self._on_open_svc_clicked)
        act_row2.addWidget(self.btn_open_svc)
        p1.addLayout(act_row2)
        self.stack.addWidget(page_svcs)

        mc_lay.addWidget(self.stack, 1)
        layout.addWidget(main_card, 1)

    def _switch_mode(self, idx: int):
        self._active_mode = idx
        self.btn_mode_apps.setChecked(idx == 0)
        self.btn_mode_svcs.setChecked(idx == 1)
        self.filter_container.setVisible(idx == 0)
        self.stack.setCurrentIndex(idx)
        self._filter_current_tab()

    def _set_app_filter(self, filter_mode: str):
        self.active_filter = filter_mode
        self.btn_f_all.setChecked(filter_mode == "all")
        self.btn_f_enabled.setChecked(filter_mode == "enabled")
        self.btn_f_disabled.setChecked(filter_mode == "disabled")
        self._populate_apps(self.cached_apps)

    def refresh_all(self):
        self.cached_apps = StartupEngine.get_startup_apps()
        self.cached_services = ServicesEngine.get_all_services(filter_startup_only=True)
        self._update_kpi_cards()
        self._populate_apps(self.cached_apps)
        self._populate_services(self.cached_services)
        self._filter_current_tab()

    def _update_kpi_cards(self):
        total = len(self.cached_apps)
        enabled = sum(1 for a in self.cached_apps if a.get("enabled", False))
        disabled = total - enabled
        self.card_total.set_value(f"{total} Apps", f"{len(self.cached_services)} Automatic Boot Services")
        self.card_enabled.set_value(f"{enabled} Active", "Launching at Windows startup")
        self.card_disabled.set_value(f"{disabled} Disabled", "Boot time & background RAM saved")

    def _create_badge_widget(self, text: str, bg_color: str, fg_color: str) -> QWidget:
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        c_layout = QHBoxLayout(container)
        c_layout.setContentsMargins(4, 4, 4, 4)
        c_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(f"""
            background-color: {bg_color};
            color: {fg_color};
            border: 1px solid {COLORS['border']};
            border-radius: 7px;
            padding: 3px 10px;
            font-size: 11px;
            font-weight: 800;
        """)
        c_layout.addWidget(lbl)
        return container

    def _populate_apps(self, apps):
        filter_text = self.search_input.text().lower().strip()
        filtered = []
        for a in apps:
            if self.active_filter == "enabled" and not a.get("enabled", False):
                continue
            if self.active_filter == "disabled" and a.get("enabled", False):
                continue
            if filter_text:
                if not (
                    filter_text in a["name"].lower()
                    or filter_text in a.get("path", "").lower()
                    or filter_text in a.get("location", "").lower()
                ):
                    continue
            filtered.append(a)

        self.table_apps.setUpdatesEnabled(False)
        self.table_apps.setRowCount(len(filtered))

        for row, a in enumerate(filtered):
            display_name = a["name"]
            if display_name.lower().endswith(".lnk"):
                display_name = display_name[:-4]
            name_item = QTableWidgetItem(f"  {display_name}")
            name_item.setData(Qt.ItemDataRole.UserRole, a)
            name_item.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            name_item.setForeground(QBrush(QColor(COLORS["text_primary"])))
            self.table_apps.setItem(row, 0, name_item)

            loc = a.get("location", "Registry")
            if "HKCU" in loc or "User" in loc:
                loc_widget = self._create_badge_widget(loc, COLORS["cpu_bg"], COLORS["cpu_fg"])
            elif "HKLM" in loc or "System" in loc:
                loc_widget = self._create_badge_widget(loc, COLORS["ram_bg"], COLORS["ram_fg"])
            elif "Folder" in loc:
                loc_widget = self._create_badge_widget(loc, COLORS["storage_bg"], COLORS["storage_fg"])
            else:
                loc_widget = self._create_badge_widget(loc, COLORS["bg_card_hover"], COLORS["text_secondary"])
            self.table_apps.setCellWidget(row, 1, loc_widget)

            path_str = a.get("path") or a.get("command") or "(Managed by Windows)"
            path_item = QTableWidgetItem(path_str)
            path_item.setToolTip(path_str)
            path_item.setForeground(QBrush(QColor(COLORS["text_secondary"])))
            self.table_apps.setItem(row, 2, path_item)

            if a.get("enabled", False):
                status_widget = self._create_badge_widget("● ENABLED", COLORS["tweaks_bg"], COLORS["tweaks_fg"])
            else:
                status_widget = self._create_badge_widget("○ DISABLED", COLORS["danger_light"], COLORS["danger"])
            self.table_apps.setCellWidget(row, 3, status_widget)

        self.table_apps.setUpdatesEnabled(True)
        if self._active_mode == 0:
            enabled_total = sum(1 for a in apps if a.get("enabled", False))
            self.lbl_count.setText(f"Showing {len(filtered)} of {len(apps)} apps ({enabled_total} active)")

    def _populate_services(self, services):
        filter_text = self.search_input.text().lower().strip()
        filtered = [
            s for s in services
            if not filter_text or (
                filter_text in s["name"].lower()
                or filter_text in s["display_name"].lower()
                or filter_text in s["image_path"].lower()
            )
        ]

        self.table_svcs.setUpdatesEnabled(False)
        self.table_svcs.setRowCount(len(filtered))

        for row, s in enumerate(filtered):
            name_item = QTableWidgetItem(f"  {s['name']}")
            name_item.setData(Qt.ItemDataRole.UserRole, s)
            name_item.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            name_item.setForeground(QBrush(QColor(COLORS["text_primary"])))
            self.table_svcs.setItem(row, 0, name_item)

            disp_item = QTableWidgetItem(s["display_name"])
            disp_item.setForeground(QBrush(QColor(COLORS["text_secondary"])))
            self.table_svcs.setItem(row, 1, disp_item)

            path_item = QTableWidgetItem(s["image_path"])
            path_item.setToolTip(s["image_path"])
            path_item.setForeground(QBrush(QColor(COLORS["text_muted"])))
            self.table_svcs.setItem(row, 2, path_item)

            mode_name = s.get("start_type_name", "Unknown")
            if "Auto" in mode_name:
                mode_widget = self._create_badge_widget(mode_name, COLORS["tweaks_bg"], COLORS["tweaks_fg"])
            elif "Manual" in mode_name:
                mode_widget = self._create_badge_widget(mode_name, COLORS["cpu_bg"], COLORS["cpu_fg"])
            elif "Disabled" in mode_name:
                mode_widget = self._create_badge_widget(mode_name, COLORS["danger_light"], COLORS["danger"])
            else:
                mode_widget = self._create_badge_widget(mode_name, COLORS["storage_bg"], COLORS["storage_fg"])
            self.table_svcs.setCellWidget(row, 3, mode_widget)

        self.table_svcs.setUpdatesEnabled(True)
        if self._active_mode == 1:
            self.lbl_count.setText(f"Showing {len(filtered)} of {len(services)} automatic boot services")

    def _filter_current_tab(self):
        if self._active_mode == 0:
            self._populate_apps(self.cached_apps)
        else:
            self._populate_services(self.cached_services)

    def _get_selected_app(self):
        row = self.table_apps.currentRow()
        if row < 0:
            return None
        item = self.table_apps.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _get_selected_service(self):
        row = self.table_svcs.currentRow()
        if row < 0:
            return None
        item = self.table_svcs.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _on_toggle_app_clicked(self):
        app = self._get_selected_app()
        if not app:
            QMessageBox.information(self, "No Selection", "Please select a startup application from the table.")
            return
        success, msg = StartupEngine.toggle_startup_state(app)
        if success:
            self.refresh_all()
        else:
            QMessageBox.warning(self, "Permission Notice", f"{msg}\n\nRunning Wingame as Administrator may be required for system-wide keys.")

    def _on_open_app_clicked(self):
        app = self._get_selected_app()
        if not app:
            QMessageBox.information(self, "No Selection", "Please select a startup application first.")
            return
        path = app.get("path") or app.get("command") or ""
        success, msg = StartupEngine.open_file_location(path)
        if not success:
            QMessageBox.warning(self, "Location Unavailable", msg)

    def _on_add_app_to_autokill(self):
        app = self._get_selected_app()
        if not app:
            QMessageBox.information(self, "No Selection", "Please select a startup application first.")
            return
        name = app.get("name", "")
        path = app.get("path", "")
        target = os.path.basename(path) if (path and path.lower().endswith(".exe")) else f"{name}.exe"
        self.add_to_blacklist_requested.emit(target)

    def _on_disable_service_clicked(self):
        svc = self._get_selected_service()
        if not svc:
            QMessageBox.information(self, "No Selection", "Please select a service from the table.")
            return
        name = svc.get("name", "")
        reply = QMessageBox.question(
            self, "Confirm Disable Service",
            f"Are you sure you want to disable startup for service '{name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            success, msg = ServicesEngine.disable_service(name)
            if success:
                QMessageBox.information(self, "Service Disabled", msg)
                self.refresh_all()
            else:
                QMessageBox.warning(self, "Notice", f"{msg}\n\nMake sure Wingame is running with Administrator privileges.")

    def _on_stop_service_clicked(self):
        svc = self._get_selected_service()
        if not svc:
            QMessageBox.information(self, "No Selection", "Please select a service from the table.")
            return
        name = svc.get("name", "")
        success, msg = ServicesEngine.stop_service(name)
        if success:
            QMessageBox.information(self, "Service Stopped", msg)
            self.refresh_all()
        else:
            QMessageBox.warning(self, "Notice", f"{msg}\n\nMake sure Wingame is running with Administrator privileges.")

    def _on_open_svc_clicked(self):
        svc = self._get_selected_service()
        if not svc:
            QMessageBox.information(self, "No Selection", "Please select a service first.")
            return
        path = svc.get("image_path", "")
        success, msg = StartupEngine.open_file_location(path)
        if not success:
            QMessageBox.warning(self, "Location Unavailable", msg)
