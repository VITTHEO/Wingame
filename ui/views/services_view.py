import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QPushButton,
    QFrame, QMessageBox, QAbstractItemView, QDialog, QCheckBox,
    QGraphicsDropShadowEffect
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QBrush, QFont
from core.services_engine import ServicesEngine
from core.startup_engine import StartupEngine
from ui.animated_widgets import AnimatedButton
from ui.styles import COLORS


class ServiceStatCard(QFrame):
    """Modern KPI summary card for services metrics."""
    def __init__(self, title: str, initial_val: str, subtitle: str, bg_color: str, fg_color: str, icon_symbol: str, parent=None):
        super().__init__(parent)
        self.setObjectName("ServiceStatCard")
        self.setStyleSheet(f"""
            QFrame#ServiceStatCard {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
            QFrame#ServiceStatCard:hover {{
                border-color: {COLORS['primary']};
            }}
            QLabel {{
                border: none;
                background: transparent;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)

        icon_frame = QFrame()
        icon_frame.setFixedSize(46, 46)
        icon_frame.setStyleSheet(f"""
            QFrame {{
                background-color: {bg_color};
                border-radius: 12px;
                border: none;
            }}
        """)
        ic_layout = QVBoxLayout(icon_frame)
        ic_layout.setContentsMargins(0, 0, 0, 0)
        lbl_icon = QLabel(icon_symbol)
        lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_icon.setStyleSheet(f"font-size: 20px; color: {fg_color}; font-weight: bold;")
        ic_layout.addWidget(lbl_icon)
        layout.addWidget(icon_frame)

        info_box = QVBoxLayout()
        info_box.setSpacing(2)

        self.lbl_title = QLabel(title)
        self.lbl_title.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {COLORS['text_muted']}; text-transform: uppercase; letter-spacing: 0.5px;")
        info_box.addWidget(self.lbl_title)

        self.lbl_val = QLabel(initial_val)
        self.lbl_val.setStyleSheet(f"font-size: 20px; font-weight: 900; color: {COLORS['text_primary']};")
        info_box.addWidget(self.lbl_val)

        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setStyleSheet(f"font-size: 11px; color: {COLORS['text_secondary']};")
        info_box.addWidget(self.lbl_sub)

        layout.addLayout(info_box, 1)

    def set_value(self, val_text: str, sub_text: str = None):
        self.lbl_val.setText(val_text)
        if sub_text:
            self.lbl_sub.setText(sub_text)


class AutoOptimizeServicesDialog(QDialog):
    """
    Frameless, theme-matched preview dialog for 1-click Automatic Startup Services optimization.
    Lets the user pick Manual (Recommended) or Disabled, review & toggle every safe candidate,
    and automatically backs up original states for 1-click Restore.
    """
    def __init__(self, candidates: list, parent=None):
        super().__init__(parent)
        self.candidates = candidates
        self.target_mode = "demand"  # "demand" (Manual) or "disabled"
        self.selected_services = []
        self._checkboxes = []
        self._drag_pos = None

        self.setWindowTitle("Auto-Optimize Startup Services")
        self.setModal(True)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(830, 620)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        card = QFrame()
        card.setObjectName("AutoOptCard")
        card.setStyleSheet(f"""
            QFrame#AutoOptCard {{
                background-color: {COLORS['bg_main']};
                border: 1.5px solid {COLORS['border']};
                border-radius: 18px;
            }}
            QLabel {{
                border: none;
                background: transparent;
            }}
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 125 if COLORS.get("is_dark", False) else 55))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        root = QVBoxLayout(card)
        root.setContentsMargins(0, 0, 0, 18)
        root.setSpacing(0)

        # ---- Custom Themed Top Bar ----
        top_bar = QFrame()
        top_bar.setObjectName("AutoOptTopBar")
        top_bar.setStyleSheet(f"""
            QFrame#AutoOptTopBar {{
                background-color: {COLORS['bg_card']};
                border-top-left-radius: 17px;
                border-top-right-radius: 17px;
                border-bottom: 1px solid {COLORS['border']};
            }}
        """)
        tb = QHBoxLayout(top_bar)
        tb.setContentsMargins(20, 12, 14, 12)
        tb.setSpacing(10)

        lbl_ico = QLabel("⚡")
        lbl_ico.setStyleSheet(f"font-size: 16px; color: {COLORS['primary']};")
        tb.addWidget(lbl_ico)

        lbl_ht = QLabel("Auto-Optimize Boot Services")
        lbl_ht.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {COLORS['text_primary']};")
        tb.addWidget(lbl_ht)

        pill = QLabel("SAFE MODE • AUTO BACKUP")
        pill.setStyleSheet(f"""
            background-color: {COLORS['tweaks_bg']};
            color: {COLORS['tweaks_fg']};
            font-size: 10px;
            font-weight: 800;
            padding: 3px 9px;
            border-radius: 7px;
            letter-spacing: 0.4px;
        """)
        tb.addWidget(pill)
        tb.addStretch()

        btn_x = QPushButton("✕")
        btn_x.setFixedSize(28, 28)
        btn_x.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_x.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {COLORS['text_secondary']};
                border: none;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: {COLORS['danger_light']};
                color: {COLORS['danger']};
            }}
        """)
        btn_x.clicked.connect(self.reject)
        tb.addWidget(btn_x)
        root.addWidget(top_bar)

        # ---- Body ----
        body = QVBoxLayout()
        body.setContentsMargins(22, 16, 22, 0)
        body.setSpacing(12)

        # Safety Banner
        safe_box = QFrame()
        safe_box.setObjectName("SafeShieldBox")
        safe_box.setStyleSheet(f"""
            QFrame#SafeShieldBox {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
            }}
        """)
        sb = QHBoxLayout(safe_box)
        sb.setContentsMargins(14, 10, 14, 10)
        sb.setSpacing(10)
        lbl_sh = QLabel("🛡️")
        lbl_sh.setFixedSize(32, 32)
        lbl_sh.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_sh.setStyleSheet(f"background-color: {COLORS['tweaks_bg']}; color: {COLORS['tweaks_fg']}; border-radius: 8px; font-size: 16px;")
        sb.addWidget(lbl_sh)
        lbl_safe_txt = QLabel(
            "<b>Protected automatically:</b> Windows Core, Defender, Audio, Wi-Fi/Ethernet, GPU drivers (NVIDIA/AMD/Intel) "
            "& Anti-Cheats (Vanguard, EAC, BattlEye). Original startup modes are backed up so you can <b>Restore</b> in 1 click."
        )
        lbl_safe_txt.setWordWrap(True)
        lbl_safe_txt.setStyleSheet(f"font-size: 11px; color: {COLORS['text_secondary']};")
        sb.addWidget(lbl_safe_txt, 1)
        body.addWidget(safe_box)

        # Target Mode Selector (Manual vs Disabled)
        mode_row = QHBoxLayout()
        mode_row.setSpacing(10)

        self.btn_mode_manual = QPushButton("🔵  Switch to Manual (Recommended)\nLoads only when an app needs it — safest choice")
        self.btn_mode_disabled = QPushButton("⛔  Switch to Disabled\nBlocks service completely until re-enabled")

        for btn in (self.btn_mode_manual, self.btn_mode_disabled):
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(54)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {COLORS['bg_card']};
                    color: {COLORS['text_secondary']};
                    border: 1.5px solid {COLORS['border']};
                    border-radius: 12px;
                    padding: 6px 14px;
                    font-size: 12px;
                    font-weight: 700;
                    text-align: left;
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
            """)

        self.btn_mode_manual.setChecked(True)
        self.btn_mode_manual.clicked.connect(lambda: self._select_mode("demand"))
        self.btn_mode_disabled.clicked.connect(lambda: self._select_mode("disabled"))
        mode_row.addWidget(self.btn_mode_manual, 1)
        mode_row.addWidget(self.btn_mode_disabled, 1)
        body.addLayout(mode_row)

        # Selection toolbar
        sel_bar = QHBoxLayout()
        self.lbl_sel_count = QLabel("")
        self.lbl_sel_count.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {COLORS['text_primary']};")
        sel_bar.addWidget(self.lbl_sel_count)
        sel_bar.addStretch()

        btn_all = AnimatedButton("Select All", variant="secondary", compact=True)
        btn_all.clicked.connect(lambda: self._set_all_checked(True))
        sel_bar.addWidget(btn_all)

        btn_none = AnimatedButton("Unselect All", variant="secondary", compact=True)
        btn_none.clicked.connect(lambda: self._set_all_checked(False))
        sel_bar.addWidget(btn_none)
        body.addLayout(sel_bar)

        # Candidates preview table
        self.tbl = QTableWidget()
        self.tbl.setColumnCount(4)
        self.tbl.setHorizontalHeaderLabels(["", "Service", "Category", "Why It's Safe"])
        hh = self.tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tbl.setColumnWidth(0, 40)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.tbl.setColumnWidth(1, 250)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.tbl.setColumnWidth(2, 136)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(38)
        self.tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tbl.setShowGrid(False)
        self.tbl.setStyleSheet(f"""
            QTableWidget {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
                outline: none;
            }}
            QTableWidget::item {{
                padding: 4px 8px;
                border-bottom: 1px solid {COLORS['border']};
            }}
        """)

        self.tbl.setRowCount(len(candidates))
        for row, svc in enumerate(candidates):
            chk_wrap = QWidget()
            chk_wrap.setStyleSheet("background: transparent;")
            cl = QHBoxLayout(chk_wrap)
            cl.setContentsMargins(0, 0, 0, 0)
            cl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chk = QCheckBox()
            chk.setChecked(True)
            chk.stateChanged.connect(self._update_selected_count)
            cl.addWidget(chk)
            self._checkboxes.append((chk, svc))
            self.tbl.setCellWidget(row, 0, chk_wrap)

            lbl_name = QTableWidgetItem(f"{svc['display_name']} ({svc['name']})")
            lbl_name.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            lbl_name.setForeground(QBrush(QColor(COLORS["text_primary"])))
            self.tbl.setItem(row, 1, lbl_name)

            cat = svc.get("opt_category", "Safe")
            cat_w = QWidget()
            cat_w.setStyleSheet("background: transparent;")
            cat_l = QHBoxLayout(cat_w)
            cat_l.setContentsMargins(4, 2, 4, 2)
            cat_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            clbl = QLabel(cat)
            if cat == "Windows Bloat":
                clbl.setStyleSheet(f"background-color: {COLORS['ram_bg']}; color: {COLORS['ram_fg']}; border-radius: 6px; padding: 2px 8px; font-size: 10px; font-weight: 800;")
            else:
                clbl.setStyleSheet(f"background-color: {COLORS['gpu_bg']}; color: {COLORS['gpu_fg']}; border-radius: 6px; padding: 2px 8px; font-size: 10px; font-weight: 800;")
            cat_l.addWidget(clbl)
            self.tbl.setCellWidget(row, 2, cat_w)

            r_item = QTableWidgetItem(svc.get("opt_reason", ""))
            r_item.setForeground(QBrush(QColor(COLORS["text_secondary"])))
            r_item.setToolTip(svc.get("image_path", ""))
            self.tbl.setItem(row, 3, r_item)

        body.addWidget(self.tbl, 1)

        # Bottom buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_cancel = AnimatedButton("Cancel", variant="secondary", compact=True)
        btn_cancel.setFixedHeight(40)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel, 1)

        self.btn_apply = AnimatedButton("⚡ Apply to Selected Services (Manual)", variant="primary", compact=True)
        self.btn_apply.setFixedHeight(40)
        self.btn_apply.clicked.connect(self._on_apply)
        btn_row.addWidget(self.btn_apply, 2)
        body.addLayout(btn_row)

        root.addLayout(body, 1)
        self._update_selected_count()

    def _select_mode(self, mode: str):
        self.target_mode = mode
        self.btn_mode_manual.setChecked(mode == "demand")
        self.btn_mode_disabled.setChecked(mode == "disabled")
        self._update_selected_count()

    def _set_all_checked(self, checked: bool):
        for chk, _ in self._checkboxes:
            chk.blockSignals(True)
            chk.setChecked(checked)
            chk.blockSignals(False)
        self._update_selected_count()

    def _update_selected_count(self):
        cnt = sum(1 for chk, _ in self._checkboxes if chk.isChecked())
        total = len(self._checkboxes)
        mode_lbl = "Manual" if self.target_mode == "demand" else "Disabled"
        self.lbl_sel_count.setText(f"Found {total} safe Automatic-boot services • {cnt} selected")
        self.btn_apply.setText(f"⚡ Switch {cnt} Service(s) to {mode_lbl}")
        self.btn_apply.setEnabled(cnt > 0)

    def _on_apply(self):
        self.selected_services = [svc for chk, svc in self._checkboxes if chk.isChecked()]
        if self.selected_services:
            self.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)


class ServicesView(QWidget):
    add_to_blacklist_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cached_services = []
        self.active_filter = "third_party"  # "all", "third_party", "auto", "disabled"
        self._setup_ui()
        self.refresh_services()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(16)

        # ---------------- TOP TITLE & CONTROLS BAR ----------------
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)
        title_box = QVBoxLayout()
        lbl_title = QLabel("Windows Services Optimizer")
        lbl_title.setStyleSheet(f"font-size: 24px; font-weight: 800; color: {COLORS['text_primary']};")
        lbl_sub = QLabel("Auto-optimize heavy boot services to Manual/Disabled (with 1-click Restore) or tune any service individually")
        lbl_sub.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        top_bar.addLayout(title_box, 1)

        # 1-Click Auto-Optimize & Restore buttons
        self.btn_auto_opt = AnimatedButton("⚡ Auto-Optimize Services", variant="primary")
        self.btn_auto_opt.clicked.connect(self._on_auto_optimize_clicked)
        top_bar.addWidget(self.btn_auto_opt)

        self.btn_restore_backup = AnimatedButton("↩️ Restore Backup", variant="secondary")
        self.btn_restore_backup.clicked.connect(self._on_restore_backup_clicked)
        top_bar.addWidget(self.btn_restore_backup)

        self.btn_refresh = AnimatedButton("Refresh", variant="secondary")
        self.btn_refresh.clicked.connect(self.refresh_services)
        top_bar.addWidget(self.btn_refresh)

        layout.addLayout(top_bar)

        # ---------------- 3 KPI METRIC STAT CARDS ----------------
        stats_row = QHBoxLayout()
        stats_row.setSpacing(16)

        self.card_total = ServiceStatCard(
            title="Total Registered Services",
            initial_val="0 Services",
            subtitle="Windows System & Applications",
            bg_color=COLORS["cpu_bg"],
            fg_color=COLORS["cpu_fg"],
            icon_symbol="⚙"
        )
        stats_row.addWidget(self.card_total)

        self.card_third_party = ServiceStatCard(
            title="Third-Party Services",
            initial_val="0 Apps",
            subtitle="Installed software & game launchers",
            bg_color=COLORS["gpu_bg"],
            fg_color=COLORS["gpu_fg"],
            icon_symbol="📦"
        )
        stats_row.addWidget(self.card_third_party)

        self.card_auto = ServiceStatCard(
            title="Auto-Starting Services",
            initial_val="0 Auto",
            subtitle="Running on Windows startup",
            bg_color=COLORS["storage_bg"],
            fg_color=COLORS["storage_fg"],
            icon_symbol="⚡"
        )
        stats_row.addWidget(self.card_auto)

        layout.addLayout(stats_row)

        # ---------------- FILTER CHIPS & SEARCH BAR ----------------
        filter_card = QFrame()
        filter_card.setObjectName("SvcFilterCard")
        filter_card.setStyleSheet(f"""
            QFrame#SvcFilterCard {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
                padding: 4px;
            }}
        """)
        fc_layout = QHBoxLayout(filter_card)
        fc_layout.setContentsMargins(12, 8, 12, 8)
        fc_layout.setSpacing(8)

        lbl_f = QLabel("Filter:")
        lbl_f.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {COLORS['text_muted']};")
        fc_layout.addWidget(lbl_f)

        self.btn_f_third = QPushButton("📦 Third-Party")
        self.btn_f_all = QPushButton("All")
        self.btn_f_auto = QPushButton("⚡ Automatic")
        self.btn_f_manual = QPushButton("🔵 Manual")
        self.btn_f_disabled = QPushButton("⛔ Disabled")

        self.filter_buttons = [self.btn_f_third, self.btn_f_all, self.btn_f_auto, self.btn_f_manual, self.btn_f_disabled]
        for b in self.filter_buttons:
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(f"""
                QPushButton {{
                    background-color: {COLORS['bg_table_header']};
                    color: {COLORS['text_secondary']};
                    border: 1px solid {COLORS['border']};
                    border-radius: 8px;
                    padding: 6px 12px;
                    font-weight: 600;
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
                    font-weight: 700;
                }}
            """)

        self.btn_f_third.setChecked(True)
        self.btn_f_third.clicked.connect(lambda: self._set_filter("third_party"))
        self.btn_f_all.clicked.connect(lambda: self._set_filter("all"))
        self.btn_f_auto.clicked.connect(lambda: self._set_filter("auto"))
        self.btn_f_manual.clicked.connect(lambda: self._set_filter("manual"))
        self.btn_f_disabled.clicked.connect(lambda: self._set_filter("disabled"))

        for b in self.filter_buttons:
            fc_layout.addWidget(b)
        fc_layout.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Search service name, path...")
        self.search_input.setFixedWidth(230)
        self.search_input.textChanged.connect(self._filter_table)
        fc_layout.addWidget(self.search_input)

        self.lbl_count = QLabel("0 services")
        self.lbl_count.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px; font-weight: 600;")
        fc_layout.addWidget(self.lbl_count)

        layout.addWidget(filter_card)

        # ---------------- SERVICES TABLE ----------------
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Service ID", "Display Name", "Startup Mode", "Origin", "Executable Path"])
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(0, 195)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(1, 240)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(2, 114)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(3, 122)
        h.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.setShowGrid(False)
        self.table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
                outline: none;
            }}
            QTableWidget::item {{
                padding: 8px 12px;
                border-bottom: 1px solid {COLORS['border']};
            }}
            QTableWidget::item:selected {{
                background-color: {COLORS['primary_light']};
                color: {COLORS['primary']};
            }}
        """)
        layout.addWidget(self.table)

        # ---------------- BOTTOM PER-SERVICE ACTIONS BAR ----------------
        bottom_bar = QHBoxLayout()
        bottom_bar.setSpacing(8)

        lbl_b_hint = QLabel("Selected service:")
        lbl_b_hint.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 12px; font-weight: 700;")
        bottom_bar.addWidget(lbl_b_hint)

        self.btn_set_auto = AnimatedButton("🟢 Automatic", variant="secondary", compact=True)
        self.btn_set_auto.setFixedHeight(34)
        self.btn_set_auto.clicked.connect(lambda: self._on_set_mode_clicked("auto"))
        bottom_bar.addWidget(self.btn_set_auto)

        self.btn_set_manual = AnimatedButton("🔵 Manual", variant="primary", compact=True)
        self.btn_set_manual.setFixedHeight(34)
        self.btn_set_manual.clicked.connect(lambda: self._on_set_mode_clicked("demand"))
        bottom_bar.addWidget(self.btn_set_manual)

        self.btn_disable = AnimatedButton("⛔ Disable", variant="danger", compact=True)
        self.btn_disable.setFixedHeight(34)
        self.btn_disable.clicked.connect(lambda: self._on_set_mode_clicked("disabled"))
        bottom_bar.addWidget(self.btn_disable)

        bottom_bar.addStretch()

        self.btn_stop = AnimatedButton("🛑 Stop", variant="secondary", compact=True)
        self.btn_stop.setFixedHeight(34)
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        bottom_bar.addWidget(self.btn_stop)

        self.btn_open_loc = AnimatedButton("📂 Location", variant="secondary", compact=True)
        self.btn_open_loc.setFixedHeight(34)
        self.btn_open_loc.clicked.connect(self._on_open_loc_clicked)
        bottom_bar.addWidget(self.btn_open_loc)

        self.btn_autokill = AnimatedButton("⚡ Auto-Kill", variant="secondary", compact=True)
        self.btn_autokill.setFixedHeight(34)
        self.btn_autokill.clicked.connect(self._on_autokill_clicked)
        bottom_bar.addWidget(self.btn_autokill)

        layout.addLayout(bottom_bar)
        self._update_backup_button()

    def _update_backup_button(self):
        backup = ServicesEngine.load_backup()
        cnt = len(backup)
        self.btn_restore_backup.setVisible(cnt > 0)
        if cnt > 0:
            self.btn_restore_backup.setText(f"↩️ Restore ({cnt})")

    def _set_filter(self, filter_mode: str):
        self.active_filter = filter_mode
        self.btn_f_third.setChecked(filter_mode == "third_party")
        self.btn_f_all.setChecked(filter_mode == "all")
        self.btn_f_auto.setChecked(filter_mode == "auto")
        self.btn_f_manual.setChecked(filter_mode == "manual")
        self.btn_f_disabled.setChecked(filter_mode == "disabled")
        self._filter_table()

    def refresh_services(self):
        self.cached_services = ServicesEngine.get_all_services(filter_startup_only=False)
        self._update_kpi_cards()
        self._update_backup_button()
        self._filter_table()

    def _update_kpi_cards(self):
        total = len(self.cached_services)
        third_party = sum(1 for s in self.cached_services if s.get("is_third_party", False))
        auto_count = sum(1 for s in self.cached_services if s.get("start_type_code") == 2)
        safe_cands = len(ServicesEngine.get_auto_optimize_candidates(self.cached_services))

        self.card_total.set_value(f"{total} Services", "Windows Core & Applications")
        self.card_third_party.set_value(f"{third_party} Third-Party", "Installed software & launchers")
        self.card_auto.set_value(f"{auto_count} Auto", f"{safe_cands} safe to auto-optimize")

    def _create_badge_widget(self, text: str, bg_color: str, fg_color: str, border_color: str) -> QWidget:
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
            border: 1px solid {border_color};
            border-radius: 8px;
            padding: 4px 12px;
            font-size: 11px;
            font-weight: 700;
        """)
        c_layout.addWidget(lbl)
        return container

    def _filter_table(self):
        filter_text = self.search_input.text().lower().strip()

        filtered = []
        for s in self.cached_services:
            if self.active_filter == "third_party" and not s.get("is_third_party", False):
                continue
            elif self.active_filter == "auto" and s.get("start_type_code") != 2:
                continue
            elif self.active_filter == "manual" and s.get("start_type_code") != 3:
                continue
            elif self.active_filter == "disabled" and s.get("start_type_code") != 4:
                continue

            if filter_text:
                if (
                    filter_text not in s["name"].lower()
                    and filter_text not in s["display_name"].lower()
                    and filter_text not in s["image_path"].lower()
                ):
                    continue

            filtered.append(s)

        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(len(filtered))

        for row, s in enumerate(filtered):
            name_item = QTableWidgetItem(f"  {s['name']}")
            name_item.setData(Qt.ItemDataRole.UserRole, s)
            name_item.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            name_item.setForeground(QBrush(QColor(COLORS["text_primary"])))
            self.table.setItem(row, 0, name_item)

            disp_item = QTableWidgetItem(s["display_name"])
            disp_item.setForeground(QBrush(QColor(COLORS["text_secondary"])))
            self.table.setItem(row, 1, disp_item)

            mode_code = s.get("start_type_code", 3)
            mode_name = s.get("start_type_name", "Unknown")
            if mode_code == 2:
                mode_widget = self._create_badge_widget(mode_name, "#DCFCE7", "#15803D", "#86EFAC")
            elif mode_code == 4:
                mode_widget = self._create_badge_widget(mode_name, "#FEE2E2", "#B91C1C", "#FCA5A5")
            elif mode_code == 3:
                mode_widget = self._create_badge_widget(mode_name, "#E0F2FE", "#0369A1", "#BAE6FD")
            else:
                mode_widget = self._create_badge_widget(mode_name, "#F1F5F9", "#64748B", "#CBD5E1")
            self.table.setCellWidget(row, 2, mode_widget)

            is_tp = s.get("is_third_party", False)
            if is_tp:
                origin_widget = self._create_badge_widget("Third-Party", "#CCFBF1", "#0F766E", "#99F6E4")
            else:
                origin_widget = self._create_badge_widget("Windows Core", "#F1F5F9", "#64748B", "#CBD5E1")
            self.table.setCellWidget(row, 3, origin_widget)

            path_item = QTableWidgetItem(s["image_path"])
            path_item.setToolTip(s["image_path"])
            path_item.setForeground(QBrush(QColor(COLORS["text_muted"])))
            self.table.setItem(row, 4, path_item)

        self.table.setUpdatesEnabled(True)
        self.lbl_count.setText(f"{len(filtered)} / {len(self.cached_services)}")

    def _get_selected_service(self):
        indexes = self.table.selectionModel().selectedRows()
        if indexes:
            row = indexes[0].row()
            item = self.table.item(row, 0)
            if item:
                return item.data(Qt.ItemDataRole.UserRole)
        return None

    def _on_auto_optimize_clicked(self):
        candidates = ServicesEngine.get_auto_optimize_candidates(self.cached_services)
        if not candidates:
            QMessageBox.information(
                self,
                "Already Optimized",
                "All safe non-essential boot services are already set to Manual or Disabled! "
                "Your Windows Core, Defender, Audio, Network, GPU drivers, and Anti-Cheats remain protected.",
            )
            return

        dlg = AutoOptimizeServicesDialog(candidates, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.selected_services:
            return

        result = ServicesEngine.auto_optimize_services(dlg.selected_services, target_mode=dlg.target_mode)
        ok_cnt = len(result["succeeded"])
        fail_cnt = len(result["failed"])
        mode_lbl = "Manual" if result["mode"] == "demand" else "Disabled"

        self.refresh_services()

        if ok_cnt > 0 and fail_cnt == 0:
            QMessageBox.information(
                self,
                "Services Optimized",
                f"Successfully switched {ok_cnt} Automatic boot service(s) to {mode_lbl}!\n\n"
                "Original settings were backed up automatically — use 'Restore' anytime to undo.",
            )
        elif ok_cnt > 0:
            QMessageBox.warning(
                self,
                "Partially Optimized",
                f"Switched {ok_cnt} service(s) to {mode_lbl}.\n"
                f"{fail_cnt} protected service(s) were skipped by Windows.\n\n"
                "Tip: Run Wingame as Administrator for full access.",
            )
        else:
            first_err = result["failed"][0][1] if result["failed"] else "Access denied."
            QMessageBox.warning(
                self,
                "Administrator Rights Required",
                f"Could not modify Windows services ({first_err}).\n\n"
                "Relaunch Wingame as Administrator from Settings to apply service optimizations.",
            )

    def _on_restore_backup_clicked(self):
        backup = ServicesEngine.load_backup()
        if not backup:
            self._update_backup_button()
            return

        reply = QMessageBox.question(
            self,
            "Restore Original Services",
            f"Restore {len(backup)} service(s) back to their exact original Windows startup mode?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        res = ServicesEngine.restore_backup()
        ok_cnt = len(res["restored"])
        fail_cnt = len(res["failed"])
        self.refresh_services()

        if fail_cnt == 0:
            QMessageBox.information(self, "Services Restored", f"Restored {ok_cnt} service(s) back to their original startup mode!")
        else:
            QMessageBox.warning(
                self,
                "Restore Notice",
                f"Restored {ok_cnt} service(s), {fail_cnt} failed (Administrator rights may be required).",
            )

    def _on_set_mode_clicked(self, mode: str):
        svc = self._get_selected_service()
        if not svc:
            QMessageBox.warning(self, "Selection Required", "Please select a service from the table.")
            return

        name = svc.get("name", "")
        orig_code = int(svc.get("start_type_code", 3))
        ok, msg = ServicesEngine.set_service_start_type(name, mode=mode)
        if ok:
            ServicesEngine.save_backup_entries({name: orig_code})
            QMessageBox.information(self, "Startup Mode Updated", msg)
            self.refresh_services()
        else:
            QMessageBox.warning(self, "Notice", f"{msg}\n\nTip: Administrator rights are required to modify Windows services.")

    def _on_stop_clicked(self):
        svc = self._get_selected_service()
        if not svc:
            QMessageBox.warning(self, "Selection Required", "Please select a service from the table.")
            return

        name = svc.get("name", "")
        ok, msg = ServicesEngine.stop_service(name)
        if ok:
            QMessageBox.information(self, "Service Stopped", f"Service '{name}' has been stopped.")
            self.refresh_services()
        else:
            QMessageBox.warning(self, "Notice", f"{msg}\n\nTip: Administrator rights required to stop Windows services.")

    def _on_open_loc_clicked(self):
        svc = self._get_selected_service()
        if not svc:
            QMessageBox.warning(self, "Selection Required", "Please select a service from the table.")
            return

        path = svc.get("image_path", "")
        ok, msg = StartupEngine.open_file_location(path)
        if not ok:
            QMessageBox.warning(self, "Path Notice", msg)

    def _on_autokill_clicked(self):
        svc = self._get_selected_service()
        if not svc:
            QMessageBox.warning(self, "Selection Required", "Please select a service from the table.")
            return

        path = svc.get("image_path", "")
        exe = os.path.basename(path) if path.lower().endswith(".exe") else f"{svc['name']}.exe"
        if exe.lower() == "svchost.exe":
            QMessageBox.warning(self, "Protected", "Cannot auto-kill svchost.exe directly as it hosts multiple core Windows services.")
            return

        self.add_to_blacklist_requested.emit(exe)
        QMessageBox.information(self, "Queued to Auto-Killer", f"'{exe}' has been added to the continuous Auto-Killer loop.")
