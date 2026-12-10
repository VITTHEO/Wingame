from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame,
    QSpinBox, QComboBox, QMessageBox, QScrollArea
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QThread
import psutil
from config import ConfigManager
from core.optimizer import SystemOptimizer, RamCleanWorker
from ui.animated_widgets import AnimatedButton, AnimatedToggleSwitch, CircularGauge
from ui.styles import COLORS


class _JunkScanWorker(QThread):
    finished_result = pyqtSignal(dict)

    def run(self):
        try:
            sizes = SystemOptimizer.scan_cleanable_space()
        except Exception:
            sizes = {
                "temp_mb": 0.0, "shaders_mb": 0.0, "winupdate_mb": 0.0,
                "prefetch_mb": 0.0, "recycle_mb": 0.0, "total_mb": 0.0,
            }
        self.finished_result.emit(sizes)


class _JunkCleanAllWorker(QThread):
    finished_result = pyqtSignal(dict)

    def run(self):
        total_mb = 0.0
        total_files = 0
        details = {}
        for key, fn in (
            ("temp", SystemOptimizer.clean_temp_files),
            ("shaders", SystemOptimizer.clean_shader_cache),
            ("winupdate", SystemOptimizer.clean_windows_update_cache),
            ("prefetch", SystemOptimizer.clean_prefetch),
            ("recycle", SystemOptimizer.clean_recycle_bin),
        ):
            try:
                res = fn()
                mb = float(res.get("freed_mb", 0.0))
                files = int(res.get("deleted_files", 0))
                total_mb += mb
                total_files += files
                details[key] = (mb, files)
            except Exception:
                details[key] = (0.0, 0)
        try:
            SystemOptimizer.flush_dns()
        except Exception:
            pass
        self.finished_result.emit({
            "total_mb": total_mb,
            "total_files": total_files,
            "details": details,
        })


class CleanerTileCard(QFrame):
    """Sleek Bento tile card for Gaming & Disk Cleaner tools."""
    def __init__(
        self,
        icon: str,
        title: str,
        description: str,
        btn_text: str,
        on_click,
        accent_bg_key: str = "cpu_bg",
        accent_fg_key: str = "cpu_fg",
        variant: str = "secondary",
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("CleanerTileCard")
        self.setStyleSheet(f"""
            QFrame#CleanerTileCard {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
            QFrame#CleanerTileCard:hover {{
                border-color: {COLORS['primary']};
            }}
            QLabel {{
                border: none;
                background: transparent;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        # Top row: icon badge + title + size badge + button
        top = QHBoxLayout()
        top.setSpacing(12)

        icon_lbl = QLabel(icon)
        icon_lbl.setFixedSize(40, 40)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setStyleSheet(f"""
            background-color: {COLORS[accent_bg_key]};
            color: {COLORS[accent_fg_key]};
            border-radius: 10px;
            font-size: 18px;
        """)
        top.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)

        t_row = QHBoxLayout()
        t_row.setSpacing(8)
        lbl_title = QLabel(title)
        lbl_title.setStyleSheet(f"font-size: 13px; font-weight: 800; color: {COLORS['text_primary']};")
        t_row.addWidget(lbl_title)

        self.lbl_size_badge = QLabel("")
        self.lbl_size_badge.setVisible(False)
        t_row.addWidget(self.lbl_size_badge)
        t_row.addStretch()
        title_col.addLayout(t_row)

        lbl_desc = QLabel(description)
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet(f"font-size: 11px; color: {COLORS['text_secondary']};")
        title_col.addWidget(lbl_desc)

        top.addLayout(title_col, 1)

        self.btn = AnimatedButton(btn_text, variant=variant, compact=True)
        self.btn.setFixedSize(118, 32)
        self.btn.clicked.connect(on_click)
        top.addWidget(self.btn, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(top)

        # Compact inline outcome line
        self.lbl_card_status = QLabel("")
        self.lbl_card_status.setVisible(False)
        layout.addWidget(self.lbl_card_status)

    def set_size_badge(self, mb: float):
        txt = f"{mb / 1024:.2f} GB" if mb >= 1024 else f"{mb:.1f} MB"
        self.lbl_size_badge.setText(txt)
        bg = COLORS["tweaks_bg"] if mb < 1.0 else COLORS["storage_bg"]
        fg = COLORS["tweaks_fg"] if mb < 1.0 else COLORS["storage_fg"]
        self.lbl_size_badge.setStyleSheet(f"""
            background-color: {bg};
            color: {fg};
            font-size: 10px;
            font-weight: 800;
            padding: 2px 7px;
            border-radius: 6px;
        """)
        self.lbl_size_badge.setVisible(True)

    def set_result(self, text: str, is_success: bool = True):
        color = COLORS["success"] if is_success else COLORS["danger"]
        self.lbl_card_status.setText(text)
        self.lbl_card_status.setStyleSheet(f"color: {color}; font-weight: 700; font-size: 11px;")
        self.lbl_card_status.setVisible(True)


class _RamCardProxy:
    """Lightweight compatibility proxy exposing .btn and .set_result for hero RAM actions."""
    def __init__(self, btn, status_callback):
        self.btn = btn
        self._cb = status_callback

    def set_result(self, text: str, is_success: bool = True):
        self._cb(text, is_success)


class OptimizerView(QWidget):
    stats_refresh_requested = pyqtSignal()
    automation_settings_updated = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config_mgr = ConfigManager()
        self._setup_ui()

        # Live RAM Gauge refresh timer (every 2.5s)
        self.ram_timer = QTimer(self)
        self.ram_timer.timeout.connect(self._update_live_ram_gauge)
        self.ram_timer.start(2500)
        self._update_live_ram_gauge()

    def _setup_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(28, 22, 28, 24)
        layout.setSpacing(18)

        # ---------------- TOP HEADER & QUICK ACTIONS ----------------
        hdr = QHBoxLayout()
        hdr.setSpacing(10)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        lbl_title = QLabel("Memory & System Cleaner")
        lbl_title.setStyleSheet(f"font-size: 24px; font-weight: 800; color: {COLORS['text_primary']};")
        lbl_sub = QLabel("Dual-tier WinMemoryCleaner RAM engine, smart automation triggers & 1-click gaming junk cleaners")
        lbl_sub.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        hdr.addLayout(title_box, 1)

        self.btn_scan_junk = AnimatedButton("🔍 Scan Junk", variant="secondary")
        self.btn_scan_junk.clicked.connect(self._scan_cleanable_space)
        hdr.addWidget(self.btn_scan_junk)

        self.btn_clean_all_top = AnimatedButton("🧹 Clean All Junk", variant="primary")
        self.btn_clean_all_top.clicked.connect(self._clean_all_junk)
        hdr.addWidget(self.btn_clean_all_top)

        layout.addLayout(hdr)

        # ---------------- HERO BENTO ROW: LIVE RAM ENGINE + AUTOMATION ----------------
        hero_row = QHBoxLayout()
        hero_row.setSpacing(16)

        # === LEFT HERO CARD: LIVE RAM ENGINE ===
        ram_hero = QFrame()
        ram_hero.setObjectName("RamHeroCard")
        ram_hero.setStyleSheet(f"""
            QFrame#RamHeroCard {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
            }}
            QLabel {{
                border: none;
                background: transparent;
            }}
        """)
        rh = QVBoxLayout(ram_hero)
        rh.setContentsMargins(20, 18, 20, 18)
        rh.setSpacing(14)

        rh_top = QHBoxLayout()
        lbl_rh_eyebrow = QLabel("🧠 LIVE RAM ENGINE")
        lbl_rh_eyebrow.setStyleSheet(f"font-size: 11px; font-weight: 800; color: {COLORS['ram_fg']}; letter-spacing: 0.8px;")
        rh_top.addWidget(lbl_rh_eyebrow)
        rh_top.addStretch()

        self.lbl_ram_pill = QLabel("WinMemoryCleaner 7-Area")
        self.lbl_ram_pill.setStyleSheet(f"""
            background-color: {COLORS['ram_bg']};
            color: {COLORS['ram_fg']};
            font-size: 10px;
            font-weight: 800;
            padding: 3px 9px;
            border-radius: 8px;
        """)
        rh_top.addWidget(self.lbl_ram_pill)
        rh.addLayout(rh_top)

        # Gauge + Live Memory Breakdown
        ram_mid = QHBoxLayout()
        ram_mid.setSpacing(18)

        self.ram_gauge = CircularGauge(value=0, accent_color=COLORS["ram_fg"])
        self.ram_gauge.setFixedSize(88, 88)
        ram_mid.addWidget(self.ram_gauge)

        metrics_col = QVBoxLayout()
        metrics_col.setSpacing(4)

        self.lbl_ram_used = QLabel("0.0 / 0.0 GB Used")
        self.lbl_ram_used.setStyleSheet(f"font-size: 18px; font-weight: 900; color: {COLORS['text_primary']};")
        metrics_col.addWidget(self.lbl_ram_used)

        self.lbl_ram_avail = QLabel("Available: 0.0 GB free for games")
        self.lbl_ram_avail.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {COLORS['text_secondary']};")
        metrics_col.addWidget(self.lbl_ram_avail)

        self.lbl_ram_tip = QLabel("Quick Trim = zero stutter mid-game • Deep Purge = max Standby recovery")
        self.lbl_ram_tip.setWordWrap(True)
        self.lbl_ram_tip.setStyleSheet(f"font-size: 11px; color: {COLORS['text_muted']};")
        metrics_col.addWidget(self.lbl_ram_tip)

        ram_mid.addLayout(metrics_col, 1)
        rh.addLayout(ram_mid)

        # Dual RAM Clean Buttons (Async, Zero UI Freeze!)
        ram_btns = QHBoxLayout()
        ram_btns.setSpacing(10)

        self.btn_quick_ram = AnimatedButton("⚡ Quick Clean", variant="secondary")
        self.btn_quick_ram.setFixedHeight(38)
        self.btn_quick_ram.clicked.connect(self._clean_ram_quick)
        ram_btns.addWidget(self.btn_quick_ram, 1)

        self.btn_deep_ram = AnimatedButton("🚀 Deep Purge Now", variant="primary")
        self.btn_deep_ram.setFixedHeight(38)
        self.btn_deep_ram.clicked.connect(self._clean_ram_deep)
        ram_btns.addWidget(self.btn_deep_ram, 1)
        rh.addLayout(ram_btns)

        self.lbl_ram_status = QLabel("Ready — click Quick Clean or Deep Purge (non-blocking background engine).")
        self.lbl_ram_status.setWordWrap(True)
        self.lbl_ram_status.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {COLORS['text_muted']};")
        rh.addWidget(self.lbl_ram_status)

        # Backwards-compat proxies for card_ram_quick / card_ram_deep
        self.card_ram_quick = _RamCardProxy(self.btn_quick_ram, self._set_ram_status)
        self.card_ram_deep = _RamCardProxy(self.btn_deep_ram, self._set_ram_status)

        hero_row.addWidget(ram_hero, 1)

        # === RIGHT HERO CARD: AUTOMATED RAM TRIGGERS ===
        auto_card = QFrame()
        auto_card.setObjectName("AutoCard")
        auto_card.setStyleSheet(f"""
            QFrame#AutoCard {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 16px;
            }}
            QLabel {{
                border: none;
                background: transparent;
            }}
        """)
        ac = QVBoxLayout(auto_card)
        ac.setContentsMargins(20, 18, 20, 18)
        ac.setSpacing(12)

        ac_top = QHBoxLayout()
        lbl_ac_title = QLabel("🤖 AUTOMATED RAM CLEANER")
        lbl_ac_title.setStyleSheet(f"font-size: 11px; font-weight: 800; color: {COLORS['primary']}; letter-spacing: 0.8px;")
        ac_top.addWidget(lbl_ac_title)
        ac_top.addStretch()

        self.btn_save_auto = AnimatedButton("💾 Save Rules", variant="primary", compact=True)
        self.btn_save_auto.setFixedSize(116, 28)
        self.btn_save_auto.clicked.connect(self._save_automation_settings)
        ac_top.addWidget(self.btn_save_auto)
        ac.addLayout(ac_top)

        # Row 1: Threshold Trigger with AnimatedToggleSwitch
        r1 = QHBoxLayout()
        r1.setSpacing(10)
        self.chk_thresh = AnimatedToggleSwitch(checked=self.config_mgr.get("auto_ram_threshold_enabled", False))
        r1.addWidget(self.chk_thresh)
        lbl_th = QLabel("Clean when RAM reaches")
        lbl_th.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: 12px; font-weight: 700;")
        r1.addWidget(lbl_th)
        r1.addStretch()

        self.spin_thresh = QSpinBox()
        self.spin_thresh.setRange(40, 95)
        self.spin_thresh.setSingleStep(5)
        self.spin_thresh.setSuffix(" %")
        self.spin_thresh.setValue(self.config_mgr.get("auto_ram_threshold_percent", 80))
        self.spin_thresh.setFixedWidth(84)
        r1.addWidget(self.spin_thresh)
        ac.addLayout(r1)

        # Subtle divider
        div1 = QFrame()
        div1.setFixedHeight(1)
        div1.setStyleSheet(f"background-color: {COLORS['border']};")
        ac.addWidget(div1)

        # Row 2: Periodic Timer Trigger with AnimatedToggleSwitch
        r2 = QHBoxLayout()
        r2.setSpacing(10)
        self.chk_timer = AnimatedToggleSwitch(checked=self.config_mgr.get("auto_ram_timer_enabled", False))
        r2.addWidget(self.chk_timer)
        lbl_tm = QLabel("Clean every")
        lbl_tm.setStyleSheet(f"color: {COLORS['text_primary']}; font-size: 12px; font-weight: 700;")
        r2.addWidget(lbl_tm)
        r2.addStretch()

        self.spin_interval_val = QSpinBox()
        self.spin_interval_val.setRange(1, 999)
        self.spin_interval_val.setValue(self.config_mgr.get("auto_ram_timer_val", 5))
        self.spin_interval_val.setFixedWidth(74)
        r2.addWidget(self.spin_interval_val)

        self.combo_timer_unit = QComboBox()
        self.combo_timer_unit.addItems(["Seconds", "Minutes", "Hours"])
        unit_saved = self.config_mgr.get("auto_ram_timer_unit", "Minutes")
        idx = self.combo_timer_unit.findText(unit_saved)
        if idx >= 0:
            self.combo_timer_unit.setCurrentIndex(idx)
        self.combo_timer_unit.setFixedWidth(124)
        r2.addWidget(self.combo_timer_unit)
        ac.addLayout(r2)

        div2 = QFrame()
        div2.setFixedHeight(1)
        div2.setStyleSheet(f"background-color: {COLORS['border']};")
        ac.addWidget(div2)

        # Row 3: Cleaning Intensity Selector
        r3 = QVBoxLayout()
        r3.setSpacing(6)
        lbl_mode = QLabel("Automated Cleaning Intensity")
        lbl_mode.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 11px; font-weight: 700;")
        r3.addWidget(lbl_mode)

        self.combo_auto_mode = QComboBox()
        self.combo_auto_mode.addItems([
            "🚀 Deep Industrial Purge (WinMemoryCleaner Engine)",
            "⚡ Quick Clean (Lightweight Working Set Trim)",
        ])
        saved_mode = self.config_mgr.get("auto_ram_mode", "industrial")
        self.combo_auto_mode.setCurrentIndex(0 if saved_mode == "industrial" else 1)
        r3.addWidget(self.combo_auto_mode)
        ac.addLayout(r3)

        self.lbl_auto_status = QLabel("Automation triggers are ready.")
        self.lbl_auto_status.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px; font-weight: 600;")
        ac.addWidget(self.lbl_auto_status)

        hero_row.addWidget(auto_card, 1)
        layout.addLayout(hero_row)

        # ---------------- LIVE RESULT TOAST BANNER ----------------
        self.lbl_result = QLabel("")
        self.lbl_result.setWordWrap(True)
        self.lbl_result.setStyleSheet(f"""
            background-color: {COLORS['primary_light']};
            border: 1px solid {COLORS['primary']};
            border-radius: 10px;
            padding: 11px 16px;
            color: {COLORS['primary']};
            font-size: 12px;
            font-weight: 700;
        """)
        self.lbl_result.setVisible(False)
        layout.addWidget(self.lbl_result)

        # ---------------- GAMING & DISK CLEANERS (2-COLUMN BENTO GRID) ----------------
        disk_hdr = QHBoxLayout()
        disk_hdr.setSpacing(10)
        lbl_disk_sec = QLabel("🎮 GAMING & DISK CLEANERS")
        lbl_disk_sec.setStyleSheet(f"font-size: 12px; font-weight: 800; color: {COLORS['text_muted']}; letter-spacing: 0.8px;")
        disk_hdr.addWidget(lbl_disk_sec)

        self.lbl_scan_total = QLabel("")
        self.lbl_scan_total.setStyleSheet(f"""
            background-color: {COLORS['storage_bg']};
            color: {COLORS['storage_fg']};
            font-size: 11px;
            font-weight: 800;
            padding: 3px 10px;
            border-radius: 8px;
        """)
        self.lbl_scan_total.setVisible(False)
        disk_hdr.addWidget(self.lbl_scan_total)
        disk_hdr.addStretch()
        layout.addLayout(disk_hdr)

        grid = QGridLayout()
        grid.setSpacing(14)

        self.card_temp = CleanerTileCard(
            icon="🧹",
            title="Temporary Files",
            description="Purges Windows %TEMP% and leftover application cache junk.",
            btn_text="Clean Temp",
            on_click=self._clean_temp,
            accent_bg_key="storage_bg",
            accent_fg_key="storage_fg",
        )
        self.card_shaders = CleanerTileCard(
            icon="🎮",
            title="DirectX & GPU Shaders",
            description="Clears DirectX, NVIDIA & AMD shader caches to fix stutters.",
            btn_text="Clean Shaders",
            on_click=self._clean_shaders,
            accent_bg_key="gpu_bg",
            accent_fg_key="gpu_fg",
        )
        self.card_winupd = CleanerTileCard(
            icon="📦",
            title="Windows Update Cache",
            description="Removes leftover installer packages in SoftwareDistribution.",
            btn_text="Clean Updates",
            on_click=self._clean_winupdate,
            accent_bg_key="cpu_bg",
            accent_fg_key="cpu_fg",
        )
        self.card_prefetch = CleanerTileCard(
            icon="⚡",
            title="Windows Prefetch Cache",
            description="Clears stale C:\\Windows\\Prefetch launch trace files.",
            btn_text="Clean Prefetch",
            on_click=self._clean_prefetch,
            accent_bg_key="ram_bg",
            accent_fg_key="ram_fg",
        )
        self.card_recycle = CleanerTileCard(
            icon="🗑️",
            title="Recycle Bin",
            description="Silently empties the Windows Recycle Bin across all drives.",
            btn_text="Empty Bin",
            on_click=self._clean_recycle_bin,
            accent_bg_key="system_bg",
            accent_fg_key="system_fg",
        )
        self.card_dns = CleanerTileCard(
            icon="🌐",
            title="DNS Resolver Cache",
            description="Flushes stale DNS routes to refresh game server connections.",
            btn_text="Flush DNS",
            on_click=self._flush_dns,
            accent_bg_key="cpu_bg",
            accent_fg_key="cpu_fg",
        )
        self.card_exp = CleanerTileCard(
            icon="🖥️",
            title="Windows Explorer Shell",
            description="Restores the Windows taskbar & desktop shell safely.",
            btn_text="Start Explorer",
            on_click=self._restart_explorer,
            accent_bg_key="tweaks_bg",
            accent_fg_key="tweaks_fg",
        )
        self.card_sweep = CleanerTileCard(
            icon="✨",
            title="All-in-One Junk Sweep",
            description="Cleans Temp, Shaders, WinUpdate, Prefetch, Recycle Bin & DNS.",
            btn_text="Clean All",
            on_click=self._clean_all_junk,
            accent_bg_key="tweaks_bg",
            accent_fg_key="tweaks_fg",
            variant="primary",
        )

        tiles = [
            self.card_temp, self.card_shaders,
            self.card_winupd, self.card_prefetch,
            self.card_recycle, self.card_dns,
            self.card_exp, self.card_sweep,
        ]
        for idx_t, tile in enumerate(tiles):
            grid.addWidget(tile, idx_t // 2, idx_t % 2)

        layout.addLayout(grid)
        layout.addStretch(1)

        scroll.setWidget(container)
        root_layout.addWidget(scroll)

    def _set_ram_status(self, text: str, is_success: bool = True):
        color = COLORS["success"] if is_success else COLORS["danger"]
        self.lbl_ram_status.setText(text)
        self.lbl_ram_status.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {color};")

    def _update_live_ram_gauge(self):
        try:
            mem = psutil.virtual_memory()
            self.ram_gauge.set_value(mem.percent)
            used_gb = mem.used / (1024 ** 3)
            total_gb = mem.total / (1024 ** 3)
            avail_gb = mem.available / (1024 ** 3)
            self.lbl_ram_used.setText(f"{used_gb:.1f} / {total_gb:.1f} GB Used")
            self.lbl_ram_avail.setText(f"Available: {avail_gb:.1f} GB free for games & apps")
        except Exception:
            pass

    def _save_automation_settings(self):
        val = self.spin_interval_val.value()
        unit = self.combo_timer_unit.currentText()
        if unit == "Seconds":
            secs = val
        elif unit == "Minutes":
            secs = val * 60
        else:
            secs = val * 3600

        mode_val = "industrial" if self.combo_auto_mode.currentIndex() == 0 else "quick"

        self.config_mgr.set("auto_ram_threshold_enabled", self.chk_thresh.isChecked())
        self.config_mgr.set("auto_ram_threshold_percent", self.spin_thresh.value())
        self.config_mgr.set("auto_ram_timer_enabled", self.chk_timer.isChecked())
        self.config_mgr.set("auto_ram_timer_val", val)
        self.config_mgr.set("auto_ram_timer_unit", unit)
        self.config_mgr.set("auto_ram_timer_seconds", secs)
        self.config_mgr.set("auto_ram_mode", mode_val)

        self.automation_settings_updated.emit()
        self.lbl_auto_status.setText(
            f"✓ Saved! Mode: {'Deep WinMemoryCleaner' if mode_val == 'industrial' else 'Quick Trim'}"
        )
        self.lbl_auto_status.setStyleSheet(f"color: {COLORS['success']}; font-size: 11px; font-weight: 700;")

    def _clean_ram_quick(self):
        if getattr(self, "_ram_worker", None) is not None and self._ram_worker.isRunning():
            return
        self.btn_quick_ram.setEnabled(False)
        self.btn_deep_ram.setEnabled(False)
        self.btn_quick_ram.setText("⏳ Trimming...")
        self._set_ram_status("Running Quick Working Set trim in background...", is_success=True)

        self._ram_worker = RamCleanWorker(mode="quick", parent=self)
        self._ram_worker.finished_result.connect(self._on_ram_quick_done)
        self._ram_worker.start()

    def _on_ram_quick_done(self, res: dict):
        self.btn_quick_ram.setEnabled(True)
        self.btn_deep_ram.setEnabled(True)
        self.btn_quick_ram.setText("⚡ Quick Clean")

        freed = res.get("freed_mb", 0.0)
        procs = res.get("processes_trimmed", 0)
        init_pct = res.get("initial_percent", 0.0)
        new_pct = res.get("new_percent", 0.0)
        msg = f"✓ Quick Clean: {freed:.1f} MB freed ({init_pct:.0f}% → {new_pct:.0f}%) across {procs} processes."
        self._set_ram_status(msg, is_success=True)
        self._show_result(msg)
        self._update_live_ram_gauge()
        self.stats_refresh_requested.emit()

    def _clean_ram_deep(self):
        if getattr(self, "_ram_worker", None) is not None and self._ram_worker.isRunning():
            return
        self.btn_quick_ram.setEnabled(False)
        self.btn_deep_ram.setEnabled(False)
        self.btn_deep_ram.setText("⏳ Purging...")
        self._set_ram_status("Running Deep Industrial 7-area kernel purge in background...", is_success=True)

        self._ram_worker = RamCleanWorker(mode="industrial", parent=self)
        self._ram_worker.finished_result.connect(self._on_ram_deep_done)
        self._ram_worker.start()

    def _on_ram_deep_done(self, res: dict):
        self.btn_quick_ram.setEnabled(True)
        self.btn_deep_ram.setEnabled(True)
        self.btn_deep_ram.setText("🚀 Deep Purge Now")

        freed = res.get("freed_mb", 0.0)
        procs = res.get("processes_trimmed", 0)
        init_pct = res.get("initial_percent", 0.0)
        new_pct = res.get("new_percent", 0.0)
        areas = res.get("areas_cleaned", [])
        if areas:
            msg = f"✓ Deep Purge: {freed:.1f} MB freed ({init_pct:.0f}% → {new_pct:.0f}%) — {len(areas)} kernel areas purged."
        elif not res.get("is_admin", False):
            msg = f"✓ Deep Purge: {freed:.1f} MB freed ({init_pct:.0f}% → {new_pct:.0f}%) across {procs} procs (Run as Admin for full kernel Standby purge)."
        else:
            msg = f"✓ Deep Purge: {freed:.1f} MB freed ({init_pct:.0f}% → {new_pct:.0f}%) via WinMemoryCleaner Engine."
        self._set_ram_status(msg, is_success=True)
        self._show_result(msg)
        self._update_live_ram_gauge()
        self.stats_refresh_requested.emit()

    def _scan_cleanable_space(self):
        if getattr(self, "_scan_worker", None) is not None and self._scan_worker.isRunning():
            return
        self.btn_scan_junk.setEnabled(False)
        self.btn_scan_junk.setText("⏳ Scanning...")
        self._scan_worker = _JunkScanWorker(parent=self)
        self._scan_worker.finished_result.connect(self._on_scan_done)
        self._scan_worker.start()

    def _on_scan_done(self, sizes: dict):
        self.btn_scan_junk.setEnabled(True)
        self.btn_scan_junk.setText("🔍 Scan Junk")
        self.card_temp.set_size_badge(sizes["temp_mb"])
        self.card_shaders.set_size_badge(sizes["shaders_mb"])
        self.card_winupd.set_size_badge(sizes["winupdate_mb"])
        self.card_prefetch.set_size_badge(sizes["prefetch_mb"])
        self.card_recycle.set_size_badge(sizes["recycle_mb"])
        total = sizes["total_mb"]
        total_txt = f"{total / 1024:.2f} GB reclaimable" if total >= 1024 else f"{total:.1f} MB reclaimable"
        self.lbl_scan_total.setText(total_txt)
        self.lbl_scan_total.setVisible(True)
        self._show_result(f"🔍 Scan complete: {total_txt} found across Temp, Shaders, Windows Update, Prefetch & Recycle Bin.")

    def _clean_all_junk(self):
        if getattr(self, "_junk_all_worker", None) is not None and self._junk_all_worker.isRunning():
            return
        self.btn_clean_all_top.setEnabled(False)
        self.card_sweep.btn.setEnabled(False)
        self.btn_clean_all_top.setText("⏳ Cleaning...")
        self.card_sweep.btn.setText("⏳ Cleaning...")

        self._junk_all_worker = _JunkCleanAllWorker(parent=self)
        self._junk_all_worker.finished_result.connect(self._on_clean_all_done)
        self._junk_all_worker.start()

    def _on_clean_all_done(self, res: dict):
        self.btn_clean_all_top.setEnabled(True)
        self.card_sweep.btn.setEnabled(True)
        self.btn_clean_all_top.setText("🧹 Clean All Junk")
        self.card_sweep.btn.setText("Clean All")

        total_mb = res.get("total_mb", 0.0)
        total_files = res.get("total_files", 0)
        for card in (self.card_temp, self.card_shaders, self.card_winupd, self.card_prefetch, self.card_recycle):
            card.set_size_badge(0.0)
        self.lbl_scan_total.setText("0.0 MB reclaimable")
        self.lbl_scan_total.setVisible(True)

        sz_txt = f"{total_mb / 1024:.2f} GB" if total_mb >= 1024 else f"{total_mb:.1f} MB"
        msg = f"✓ All-in-One Junk Sweep finished: {sz_txt} freed ({total_files} files removed) + DNS cache flushed!"
        self.card_sweep.set_result(msg, is_success=True)
        self._show_result(msg)
        self.stats_refresh_requested.emit()

    def _clean_temp(self):
        res = SystemOptimizer.clean_temp_files()
        freed, files = res.get("freed_mb", 0.0), res.get("deleted_files", 0)
        msg = f"✓ Purged {freed:.1f} MB ({files} temp files removed)."
        self.card_temp.set_result(msg, is_success=True)
        self.card_temp.set_size_badge(0.0)
        self._show_result(msg)
        self.stats_refresh_requested.emit()

    def _clean_shaders(self):
        res = SystemOptimizer.clean_shader_cache()
        freed, files = res.get("freed_mb", 0.0), res.get("deleted_files", 0)
        msg = f"✓ Shader Cache cleaned: {freed:.1f} MB freed ({files} files)."
        self.card_shaders.set_result(msg, is_success=True)
        self.card_shaders.set_size_badge(0.0)
        self._show_result(msg)
        self.stats_refresh_requested.emit()

    def _clean_winupdate(self):
        res = SystemOptimizer.clean_windows_update_cache()
        freed, files = res.get("freed_mb", 0.0), res.get("deleted_files", 0)
        msg = f"✓ Windows Update Cache cleaned: {freed:.1f} MB freed ({files} files)."
        self.card_winupd.set_result(msg, is_success=True)
        self.card_winupd.set_size_badge(0.0)
        self._show_result(msg)
        self.stats_refresh_requested.emit()

    def _clean_prefetch(self):
        res = SystemOptimizer.clean_prefetch()
        freed, files = res.get("freed_mb", 0.0), res.get("deleted_files", 0)
        msg = f"✓ Prefetch cleaned: {freed:.1f} MB freed ({files} files)."
        self.card_prefetch.set_result(msg, is_success=True)
        self.card_prefetch.set_size_badge(0.0)
        self._show_result(msg)
        self.stats_refresh_requested.emit()

    def _clean_recycle_bin(self):
        res = SystemOptimizer.clean_recycle_bin()
        freed, files = res.get("freed_mb", 0.0), res.get("deleted_files", 0)
        msg = f"✓ Recycle Bin emptied: {freed:.1f} MB freed ({files} items)."
        self.card_recycle.set_result(msg, is_success=True)
        self.card_recycle.set_size_badge(0.0)
        self._show_result(msg)
        self.stats_refresh_requested.emit()

    def _flush_dns(self):
        res = SystemOptimizer.flush_dns()
        if res["success"]:
            msg = f"✓ {res['output']}"
            self.card_dns.set_result(msg, is_success=True)
        else:
            msg = f"⚠ Error: {res['output']}"
            self.card_dns.set_result(msg, is_success=False)
        self._show_result(msg)

    def _restart_explorer(self):
        res = SystemOptimizer.restart_explorer()
        if res["success"]:
            msg = f"✓ {res['output']}"
            self.card_exp.set_result(msg, is_success=True)
        else:
            msg = f"⚠ Error: {res['output']}"
            self.card_exp.set_result(msg, is_success=False)
        self._show_result(msg)

    def on_ram_auto_cleaned(self, reason: str, freed_mb: float, new_percent: float, timestamp: str):
        msg = f"[{timestamp}] [Auto-Clean] {reason} -> Freed {freed_mb:.1f} MB (RAM: {new_percent:.1f}%)"
        self._show_result(msg)
        self._update_live_ram_gauge()
        self._set_ram_status(msg, is_success=True)
        self.stats_refresh_requested.emit()

    def _show_result(self, text: str):
        self.lbl_result.setText(text)
        self.lbl_result.setVisible(True)
