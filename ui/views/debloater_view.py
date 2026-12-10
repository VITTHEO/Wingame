"""
Wingame Windows App Debloater Bento View (BETA-0.20A).
Single-screen Bento layout to scan and cleanly uninstall preinstalled Windows
bloatware apps without freezing the UI, with built-in system safety shield.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QPushButton, QCheckBox, QDialog, QGraphicsDropShadowEffect, QProgressBar
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush, QFont
from core.debloater_engine import DebloatScanWorker, DebloatRemoveWorker
from ui.animated_widgets import AnimatedButton
from ui.styles import COLORS


class _DebloatConfirmDialog(QDialog):
    """Frameless theme-aware confirmation dialog before uninstalling selected UWP apps."""
    def __init__(self, packages: list[dict], parent=None):
        super().__init__(parent)
        self.setModal(True)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(500)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        card = QFrame()
        card.setObjectName("DebloatConfirmCard")
        card.setStyleSheet(f"""
            QFrame#DebloatConfirmCard {{
                background-color: {COLORS['bg_main']};
                border: 1.5px solid {COLORS['border']};
                border-radius: 16px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(26)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 125 if COLORS.get("is_dark", True) else 50))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(12)

        lbl_t = QLabel(f"🗑️ Remove {len(packages)} Windows App(s)?")
        lbl_t.setStyleSheet(f"font-size: 17px; font-weight: 900; color: {COLORS['text_primary']};")
        lay.addWidget(lbl_t)

        lbl_s = QLabel(
            "These apps will be cleanly uninstalled via PowerShell Remove-AppxPackage. "
            "Essential Windows components, Microsoft Store, and Wingame are always protected."
        )
        lbl_s.setWordWrap(True)
        lbl_s.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        lay.addWidget(lbl_s)

        preview_names = [p["display_name"] for p in packages[:8]]
        if len(packages) > 8:
            preview_names.append(f"... and {len(packages) - 8} more")
        lbl_list = QLabel("•  " + "\n•  ".join(preview_names))
        lbl_list.setStyleSheet(f"""
            background-color: {COLORS['bg_card']};
            border: 1px solid {COLORS['border']};
            border-radius: 10px;
            padding: 10px 12px;
            font-size: 12px;
            font-weight: 700;
            color: {COLORS['text_primary']};
        """)
        lay.addWidget(lbl_list)

        lbl_note = QLabel("💡 You can reinstall any Microsoft Store app anytime from the Microsoft Store.")
        lbl_note.setStyleSheet(f"font-size: 11px; color: {COLORS['text_muted']};")
        lay.addWidget(lbl_note)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_cancel = AnimatedButton("Cancel", variant="secondary", compact=True)
        btn_cancel.setFixedHeight(36)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel, 1)

        btn_go = AnimatedButton(f"🗑️ Uninstall {len(packages)} App(s)", variant="danger", compact=True)
        btn_go.setFixedHeight(36)
        btn_go.clicked.connect(self.accept)
        btn_row.addWidget(btn_go, 1)
        lay.addLayout(btn_row)


class _BentoKpiTile(QFrame):
    def __init__(self, icon: str, title: str, val: str, sub: str, bg_key: str, fg_key: str, parent=None):
        super().__init__(parent)
        self.setObjectName("DebloatKpi")
        self.setStyleSheet(f"""
            QFrame#DebloatKpi {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)

        ic = QLabel(icon)
        ic.setFixedSize(40, 40)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setStyleSheet(f"""
            background-color: {COLORS[bg_key]};
            color: {COLORS[fg_key]};
            border-radius: 11px;
            font-size: 18px;
        """)
        lay.addWidget(ic)

        txt = QVBoxLayout()
        txt.setSpacing(1)
        lt = QLabel(title)
        lt.setStyleSheet(f"font-size: 10px; font-weight: 800; color: {COLORS['text_muted']}; letter-spacing: 0.4px;")
        self.lbl_val = QLabel(val)
        self.lbl_val.setStyleSheet(f"font-size: 18px; font-weight: 900; color: {COLORS['text_primary']};")
        self.lbl_sub = QLabel(sub)
        self.lbl_sub.setStyleSheet(f"font-size: 11px; color: {COLORS['text_secondary']};")
        txt.addWidget(lt)
        txt.addWidget(self.lbl_val)
        txt.addWidget(self.lbl_sub)
        lay.addLayout(txt, 1)

    def set_value(self, val: str, sub: str | None = None):
        self.lbl_val.setText(val)
        if sub is not None:
            self.lbl_sub.setText(sub)


class DebloaterView(QWidget):
    """Modern Bento Windows App Debloater view (zero-freeze async scan & removal)."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._apps: list[dict] = []
        self._selected_full_names: set[str] = set()
        self._active_category: str = "All"
        self._scan_worker: DebloatScanWorker | None = None
        self._remove_worker: DebloatRemoveWorker | None = None
        self._has_scanned = False
        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 20, 26, 20)
        root.setSpacing(14)

        # ---- HEADER ----
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)
        tbox = QVBoxLayout()
        tbox.setSpacing(2)
        lbl_t = QLabel("Windows App Debloater")
        lbl_t.setStyleSheet(f"font-size: 24px; font-weight: 900; color: {COLORS['text_primary']};")
        lbl_s = QLabel("Cleanly uninstall preinstalled Windows bloatware • Store, Wingame & OS Core are protected")
        lbl_s.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        tbox.addWidget(lbl_t)
        tbox.addWidget(lbl_s)
        top_bar.addLayout(tbox, 1)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Search installed apps...")
        self.search_input.setFixedWidth(220)
        self.search_input.textChanged.connect(self._render_table)
        top_bar.addWidget(self.search_input)

        self.btn_select_safe = AnimatedButton("⚡ Select Safe Bloatware", variant="primary", compact=True)
        self.btn_select_safe.setFixedHeight(34)
        self.btn_select_safe.clicked.connect(self._select_safe_bloatware)
        top_bar.addWidget(self.btn_select_safe)

        self.btn_rescan = AnimatedButton("🔄 Rescan", variant="secondary", compact=True)
        self.btn_rescan.setFixedHeight(34)
        self.btn_rescan.clicked.connect(self.refresh_apps)
        top_bar.addWidget(self.btn_rescan)
        root.addLayout(top_bar)

        # ---- BENTO KPI ROW ----
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_installed = _BentoKpiTile(
            "📦", "INSTALLED APPS", "Scanning...", "Removable Store & UWP packages", "cpu_bg", "cpu_fg"
        )
        self.kpi_safe = _BentoKpiTile(
            "⭐", "SAFE BLOATWARE", "0 Found", "100% safe to remove without side-effects", "tweaks_bg", "tweaks_fg"
        )
        self.kpi_selected = _BentoKpiTile(
            "🗑️", "SELECTED", "0 Selected", "Checked for batch uninstallation", "ram_bg", "ram_fg"
        )
        kpi_row.addWidget(self.kpi_installed, 1)
        kpi_row.addWidget(self.kpi_safe, 1)
        kpi_row.addWidget(self.kpi_selected, 1)
        root.addLayout(kpi_row)

        # ---- MAIN BENTO TABLE CARD ----
        main_card = QFrame()
        main_card.setObjectName("DebloatMainCard")
        main_card.setStyleSheet(f"""
            QFrame#DebloatMainCard {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        mc_lay = QVBoxLayout(main_card)
        mc_lay.setContentsMargins(16, 14, 16, 14)
        mc_lay.setSpacing(10)

        # Category Filter Pills
        cat_row = QHBoxLayout()
        cat_row.setSpacing(6)
        self._cat_buttons: dict[str, QPushButton] = {}
        categories = [
            ("All", "All"),
            ("Safe", "⭐ Safe Bloatware"),
            ("Bloatware & News", "📰 Bloatware && News"),
            ("Media & Social", "🎬 Media && Social"),
            ("Microsoft & Office", "📎 Office"),
            ("Gaming & Xbox", "🎮 Xbox"),
            ("System Extras", "🛠️ Extras"),
        ]
        for key, label in categories:
            b = QPushButton(label)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(f"""
                QPushButton {{
                    background-color: {COLORS['bg_table_header']};
                    color: {COLORS['text_secondary']};
                    border: 1px solid {COLORS['border']};
                    border-radius: 8px;
                    padding: 5px 11px;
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
            """)
            b.clicked.connect(lambda _, k=key: self._set_category(k))
            self._cat_buttons[key] = b
            cat_row.addWidget(b)
        self._cat_buttons["All"].setChecked(True)
        cat_row.addStretch()

        self.btn_clear_sel = QPushButton("Clear Selection")
        self.btn_clear_sel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_sel.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {COLORS['text_muted']};
                border: none;
                font-size: 11px;
                font-weight: 700;
                padding: 4px 8px;
            }}
            QPushButton:hover {{ color: {COLORS['text_primary']}; }}
        """)
        self.btn_clear_sel.clicked.connect(self._clear_selection)
        cat_row.addWidget(self.btn_clear_sel)
        mc_lay.addLayout(cat_row)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["", "Application", "Category", "Safety", "Description"])
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 42)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(1, 220)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(2, 138)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(3, 108)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.setShowGrid(False)
        self.table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {COLORS['bg_table_header']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
                outline: none;
                color: {COLORS['text_primary']};
            }}
            QTableWidget::item {{
                padding: 6px 10px;
                border-bottom: 1px solid {COLORS['border']};
                color: {COLORS['text_primary']};
            }}
            QTableWidget::item:selected {{
                background-color: {COLORS['primary_light']};
                color: {COLORS['primary']};
            }}
        """)
        mc_lay.addWidget(self.table, 1)

        # Bottom Action & Progress Strip
        bot_row = QHBoxLayout()
        bot_row.setSpacing(12)

        self.lbl_status = QLabel("🛡️ Protected: Microsoft Store, Wingame, OS Core, GPU/Audio Drivers, Calculator & Photos.")
        self.lbl_status.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {COLORS['text_secondary']};")
        bot_row.addWidget(self.lbl_status, 1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(180)
        self.progress_bar.setFixedHeight(10)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setVisible(False)
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{
                background-color: {COLORS['bg_table_header']};
                border: 1px solid {COLORS['border']};
                border-radius: 5px;
            }}
            QProgressBar::chunk {{
                background-color: {COLORS['primary']};
                border-radius: 4px;
            }}
        """)
        bot_row.addWidget(self.progress_bar)

        self.btn_remove = AnimatedButton("🗑️ Remove Selected (0)", variant="danger", compact=True)
        self.btn_remove.setFixedHeight(36)
        self.btn_remove.setEnabled(False)
        self.btn_remove.clicked.connect(self._on_remove_clicked)
        bot_row.addWidget(self.btn_remove)

        mc_lay.addLayout(bot_row)
        root.addWidget(main_card, 1)

    def ensure_loaded(self):
        if not self._has_scanned:
            self.refresh_apps()

    def refresh_apps(self):
        if self._scan_worker is not None and self._scan_worker.isRunning():
            return
        self._has_scanned = True
        self.btn_rescan.setEnabled(False)
        self.btn_select_safe.setEnabled(False)
        self.btn_remove.setEnabled(False)
        self.kpi_installed.set_value("Scanning...", "Querying installed Store packages")
        self.lbl_status.setText("⏳ Scanning installed Windows UWP / Store apps in background...")

        self._scan_worker = DebloatScanWorker(self)
        self._scan_worker.finished_apps.connect(self._on_scan_finished)
        self._scan_worker.start()

    def _on_scan_finished(self, apps: list):
        self._apps = apps
        valid_fulls = {a["full_name"] for a in apps}
        self._selected_full_names &= valid_fulls

        self.btn_rescan.setEnabled(True)
        self.btn_select_safe.setEnabled(True)

        safe_cnt = sum(1 for a in apps if a["safe"])
        self.kpi_installed.set_value(f"{len(apps)} Apps", "Removable UWP & Store apps")
        self.kpi_safe.set_value(f"{safe_cnt} Bloatware", "Recommended safe removals")
        self.lbl_status.setText(
            f"✓ Scan complete ({len(apps)} apps found). Reinstall removed Store apps anytime from Microsoft Store."
        )
        self._update_selected_counter()
        self._render_table()

    def _set_category(self, cat: str):
        self._active_category = cat
        for k, b in self._cat_buttons.items():
            b.setChecked(k == cat)
        self._render_table()

    def _select_safe_bloatware(self):
        for a in self._apps:
            if a["safe"]:
                self._selected_full_names.add(a["full_name"])
        self._update_selected_counter()
        self._render_table()

    def _clear_selection(self):
        self._selected_full_names.clear()
        self._update_selected_counter()
        self._render_table()

    def _update_selected_counter(self):
        n = len(self._selected_full_names)
        self.kpi_selected.set_value(f"{n} Selected", "Ready for clean removal" if n else "Check apps to uninstall")
        self.btn_remove.setText(f"🗑️ Remove Selected ({n})")
        running = self._remove_worker is not None and self._remove_worker.isRunning()
        self.btn_remove.setEnabled(n > 0 and not running)

    def _on_row_checkbox_toggled(self, full_name: str, checked: bool):
        if checked:
            self._selected_full_names.add(full_name)
        else:
            self._selected_full_names.discard(full_name)
        self._update_selected_counter()

    def _render_table(self):
        q = self.search_input.text().strip().lower()
        filtered = []
        for a in self._apps:
            if self._active_category == "Safe" and not a["safe"]:
                continue
            elif self._active_category not in ("All", "Safe") and a["category"] != self._active_category:
                continue
            if q and (
                q not in a["display_name"].lower()
                and q not in a["name"].lower()
                and q not in a["description"].lower()
                and q not in a["category"].lower()
            ):
                continue
            filtered.append(a)

        self.table.setRowCount(len(filtered))
        for row, a in enumerate(filtered):
            full_name = a["full_name"]

            # Col 0: Centered Checkbox
            chk_wrap = QWidget()
            chk_lay = QHBoxLayout(chk_wrap)
            chk_lay.setContentsMargins(0, 0, 0, 0)
            chk_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chk = QCheckBox()
            chk.setChecked(full_name in self._selected_full_names)
            chk.toggled.connect(lambda state, fn=full_name: self._on_row_checkbox_toggled(fn, state))
            chk_lay.addWidget(chk)
            self.table.setCellWidget(row, 0, chk_wrap)

            # Col 1: App Display Name
            it_name = QTableWidgetItem(a["display_name"])
            f_bold = QFont("Segoe UI", 10, QFont.Weight.Bold)
            it_name.setFont(f_bold)
            it_name.setToolTip(f"{a['name']} (v{a['version']})")
            self.table.setItem(row, 1, it_name)

            # Col 2: Category
            it_cat = QTableWidgetItem(a["category"])
            it_cat.setForeground(QBrush(QColor(COLORS["text_secondary"])))
            self.table.setItem(row, 2, it_cat)

            # Col 3: Safety Pill text
            if a["safe"]:
                it_safe = QTableWidgetItem("✓ Safe")
                it_safe.setForeground(QBrush(QColor(COLORS["success"])))
            else:
                it_safe = QTableWidgetItem("● Optional")
                it_safe.setForeground(QBrush(QColor(COLORS["warning"])))
            it_safe.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            self.table.setItem(row, 3, it_safe)

            # Col 4: Description
            it_desc = QTableWidgetItem(a["description"])
            it_desc.setForeground(QBrush(QColor(COLORS["text_secondary"])))
            it_desc.setToolTip(a["description"])
            self.table.setItem(row, 4, it_desc)

    def _on_remove_clicked(self):
        selected_pkgs = [a for a in self._apps if a["full_name"] in self._selected_full_names]
        if not selected_pkgs:
            return

        dlg = _DebloatConfirmDialog(selected_pkgs, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        self.btn_remove.setEnabled(False)
        self.btn_rescan.setEnabled(False)
        self.btn_select_safe.setEnabled(False)
        self.progress_bar.setMaximum(len(selected_pkgs))
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self.lbl_status.setText(f"⏳ Uninstalling {len(selected_pkgs)} app(s)...")

        self._remove_worker = DebloatRemoveWorker(selected_pkgs, self)
        self._remove_worker.progress.connect(self._on_remove_progress)
        self._remove_worker.finished_all.connect(self._on_remove_finished)
        self._remove_worker.start()

    def _on_remove_progress(self, done: int, total: int, name: str, ok: bool, msg: str):
        self.progress_bar.setValue(done)
        icon = "✓" if ok else "⚠"
        self.lbl_status.setText(f"{icon} ({done}/{total}) {name}: {msg}")

    def _on_remove_finished(self, ok_count: int, fail_count: int):
        self.progress_bar.setVisible(False)
        self._selected_full_names.clear()
        self.lbl_status.setText(
            f"✓ Done! Removed {ok_count} app(s)" + (f" ({fail_count} skipped/protected)." if fail_count else " cleanly.")
        )
        self.refresh_apps()
