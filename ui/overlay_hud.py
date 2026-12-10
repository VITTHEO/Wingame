"""
Wingame Anti-Cheat Safe Floating Mini HUD Overlay — Pro Edition (BETA-0.20A).

100% Zero-Injection (safe with Vanguard, Easy Anti-Cheat, BattlEye & FACEIT).
Features:
  - Non-interactive / Click-Through (WS_EX_TRANSPARENT) ENABLED BY DEFAULT so mouse
    clicks pass directly into games with zero interference.
  - Real-time FPS, 1% Low FPS, Frametime (ms), and antialiased live FPS Curve graph.
  - Real-time CPU %, GPU % + Temp °C, RAM % (Free GB), Ping (ms), and Clock.
  - Full customization: toggle any metric on/off live, Horizontal Bar or Vertical
    Column layout, Compact / Normal / Large scale, 5 instant corner/edge snap
    positions, Opacity 40-100%, and Unlock-to-Drag mode.
"""

import time
import socket
import ctypes
from ctypes import wintypes
from datetime import datetime
import psutil
from PyQt6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QFrame,
    QPushButton
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QPoint, QPointF, QTimer, QRectF
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QLinearGradient, QBrush
from config import ConfigManager
from core.hardware_engine import HardwareEngine
from core.fps_engine import FpsMonitor
from ui.styles import COLORS


GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

HWND_TOPMOST = wintypes.HWND(-1)
HWND_NOTOPMOST = wintypes.HWND(-2)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040
SWP_NOOWNERZORDER = 0x0200
SW_SHOWNOACTIVATE = 4

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.GetWindowLongW.restype = ctypes.c_long
_user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
_user32.SetWindowLongW.restype = ctypes.c_long
_user32.SetWindowPos.argtypes = [
    wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, wintypes.UINT
]
_user32.SetWindowPos.restype = wintypes.BOOL
_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.ShowWindow.restype = wintypes.BOOL
_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.IsWindowVisible.restype = wintypes.BOOL
_user32.GetForegroundWindow.argtypes = []
_user32.GetForegroundWindow.restype = wintypes.HWND


def _measure_tcp_ping_ms(timeout: float = 0.7) -> int | None:
    """Fast, zero-subprocess TCP handshake RTT probe (never flashes cmd/ping.exe)."""
    for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53)):
        sock = None
        try:
            t0 = time.perf_counter()
            sock = socket.create_connection((host, port), timeout=timeout)
            return max(1, int(round((time.perf_counter() - t0) * 1000.0)))
        except Exception:
            continue
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
    return None


class _HudFpsGraph(QWidget):
    """Crisp antialiased real-time FPS curve sparkline drawn directly inside the HUD."""
    def __init__(self, width: int = 76, height: int = 20, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self._values: list[float] = []
        self._ceiling: float = 144.0
        self._accent: QColor = QColor("#10B981")

    def set_dimensions(self, w: int, h: int):
        self.setFixedSize(w, h)
        self.update()

    def set_data(self, values: list[float], refresh_hz: int = 144, accent_hex: str = "#10B981"):
        self._values = list(values[-40:]) if values else []
        peak = max(self._values) if self._values else 60.0
        self._ceiling = max(60.0, float(refresh_hz), peak * 1.12)
        self._accent = QColor(accent_hex)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = self.width()
        h = self.height()

        # Subtle dark well background
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 16))
        p.drawRoundedRect(0, 0, w, h, 5, 5)

        if len(self._values) < 2:
            p.end()
            return

        pad_x = 3.0
        pad_y = 3.0
        usable_w = max(1.0, w - pad_x * 2)
        usable_h = max(1.0, h - pad_y * 2)
        n = len(self._values)

        pts = []
        for i, val in enumerate(self._values):
            x = pad_x + (i / max(1, n - 1)) * usable_w
            norm = max(0.0, min(1.0, val / max(1.0, self._ceiling)))
            y = pad_y + (1.0 - norm) * usable_h
            pts.append(QPointF(x, y))

        line_path = QPainterPath()
        line_path.moveTo(pts[0])
        for pt in pts[1:]:
            line_path.lineTo(pt)

        # Translucent area fill under the FPS curve
        fill_path = QPainterPath(line_path)
        fill_path.lineTo(QPointF(pts[-1].x(), h - 1))
        fill_path.lineTo(QPointF(pts[0].x(), h - 1))
        fill_path.closeSubpath()

        grad = QLinearGradient(0, 0, 0, h)
        top_c = QColor(self._accent)
        top_c.setAlpha(105)
        bot_c = QColor(self._accent)
        bot_c.setAlpha(8)
        grad.setColorAt(0.0, top_c)
        grad.setColorAt(1.0, bot_c)
        p.fillPath(fill_path, grad)

        pen = QPen(self._accent, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(line_path)
        p.end()


class _OverlayMetricsWorker(QThread):
    """Collects FPS, 1% Low, Frametime, CPU, GPU, RAM, Ping & Clock off the GUI thread."""
    metrics_ready = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = True
        self._tick = 0
        self._last_ping = None
        self._last_gpu = (None, None)
        self._fps_monitor = FpsMonitor(history_len=40)

    def stop(self):
        self._running = False
        self._fps_monitor.stop()
        self.wait(1800)

    def run(self):
        self._fps_monitor.start()
        try:
            psutil.cpu_percent(interval=None)
        except Exception:
            pass

        try:
            while self._running:
                try:
                    fps_snap = self._fps_monitor.get_snapshot()
                    cpu_pct = int(round(psutil.cpu_percent(interval=None)))
                    vm = psutil.virtual_memory()
                    ram_pct = int(round(vm.percent))
                    ram_used_gb = round((vm.total - vm.available) / (1024 ** 3), 1)
                    ram_total_gb = round(vm.total / (1024 ** 3), 1)

                    if self._tick % 3 == 0:
                        try:
                            gpus = HardwareEngine.get_gpu_info()
                            if gpus:
                                g = gpus[0]
                                self._last_gpu = (g.get("usage_percent"), g.get("temperature_c"))
                        except Exception:
                            pass

                    if self._tick % 4 == 0:
                        self._last_ping = _measure_tcp_ping_ms(timeout=0.65)

                    self._tick += 1
                    self.metrics_ready.emit({
                        "fps": fps_snap["fps"],
                        "low1": fps_snap["low1"],
                        "frametime_ms": fps_snap["frametime_ms"],
                        "fps_history": fps_snap["history"],
                        "fps_source": fps_snap["source"],
                        "refresh_hz": fps_snap["refresh_hz"],
                        "cpu": cpu_pct,
                        "gpu_pct": self._last_gpu[0],
                        "gpu_temp": self._last_gpu[1],
                        "ram_pct": ram_pct,
                        "ram_used_gb": ram_used_gb,
                        "ram_total_gb": ram_total_gb,
                        "ping_ms": self._last_ping,
                        "clock": datetime.now().strftime("%H:%M"),
                    })
                except Exception:
                    pass

                # 0.6s tick gives snappy real-time FPS curve with ~0.1% CPU cost
                for _ in range(6):
                    if not self._running:
                        break
                    time.sleep(0.1)
        finally:
            self._fps_monitor.stop()


class MiniHudOverlay(QWidget):
    """Floating, click-through-by-default, fully customizable gaming HUD."""
    visibility_changed = pyqtSignal(bool)
    lock_changed = pyqtSignal(bool)

    SCALE_PRESETS = {
        "compact": {"tag": 9, "val": 11, "pad_x": 9, "pad_y": 5, "gap": 7, "gw": 64, "gh": 17, "rad": 11},
        "normal":  {"tag": 10, "val": 12, "pad_x": 12, "pad_y": 7, "gap": 10, "gw": 82, "gh": 21, "rad": 14},
        "large":   {"tag": 11, "val": 14, "pad_x": 15, "pad_y": 9, "gap": 12, "gw": 104, "gh": 25, "rad": 16},
    }

    def __init__(self, config_mgr: ConfigManager | None = None, parent=None):
        super().__init__(parent)
        self.config_mgr = config_mgr or ConfigManager()
        self._drag_offset: QPoint | None = None
        # NON-INTERACTIVE (Click-Through) & ALWAYS ON TOP ENABLED BY DEFAULT
        self._locked = bool(self.config_mgr.get("overlay_locked", True))
        self._always_on_top = bool(self.config_mgr.get("overlay_always_on_top", True))
        self._opacity_pct = int(self.config_mgr.get("overlay_opacity", 90))
        self._layout_mode = str(self.config_mgr.get("overlay_layout", "horizontal"))
        self._scale_mode = str(self.config_mgr.get("overlay_scale", "normal"))
        self._worker: _OverlayMetricsWorker | None = None
        self._last_metrics: dict = {}

        # Periodic Win32 HWND_TOPMOST re-assertion (keeps HUD above borderless games without stealing focus)
        self._last_fg_hwnd = 0
        self._topmost_timer = QTimer(self)
        self._topmost_timer.setInterval(250)
        self._topmost_timer.timeout.connect(self._assert_win32_topmost)

        self.setWindowTitle("Wingame HUD")
        # IMPORTANT: Use Qt.WindowType.Window (NOT Qt.WindowType.Tool!) so Qt NEVER hides
        # or demotes the HUD when Wingame loses focus to Valorant or another game!
        # Taskbar icon hiding is handled purely via Win32 WS_EX_TOOLWINDOW.
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(4, 4, 4, 4)
        self.pill = QFrame()
        self.pill.setObjectName("HudPill")
        self._outer.addWidget(self.pill)

        self._bg_qcolor = QColor(15, 23, 42, 230)
        self._border_qcolor = QColor(59, 130, 246, 200)

        self._pill_layout = None
        self._metric_containers: dict[str, QWidget] = {}
        self._value_labels: dict[str, QLabel] = {}
        self._seps: list[QFrame] = []
        self.fps_graph: _HudFpsGraph | None = None

        self.rebuild_ui()
        self.set_opacity_percent(self._opacity_pct, save=False)
        self._restore_position()

    def _get_scale(self) -> dict:
        return self.SCALE_PRESETS.get(self._scale_mode, self.SCALE_PRESETS["normal"])

    def _clear_pill(self):
        old_lay = self.pill.layout()
        if old_lay is not None:
            while old_lay.count():
                item = old_lay.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.setParent(None)
                    w.deleteLater()
            QWidget().setLayout(old_lay)
        self._metric_containers.clear()
        self._value_labels.clear()
        self._seps.clear()
        self.fps_graph = None

    def rebuild_ui(self):
        """Rebuilds the HUD layout (Horizontal Bar or Vertical Column) & visible metrics live."""
        self._clear_pill()
        sc = self._get_scale()
        is_vert = (self._layout_mode == "vertical")

        lay = QVBoxLayout(self.pill) if is_vert else QHBoxLayout(self.pill)
        lay.setContentsMargins(sc["pad_x"], sc["pad_y"], sc["pad_x"], sc["pad_y"])
        lay.setSpacing(sc["gap"] if not is_vert else max(4, sc["gap"] - 3))
        self._pill_layout = lay

        # Header/brand pulse dot (or small header row in vertical mode)
        if is_vert:
            hdr = QWidget()
            hdr_lay = QHBoxLayout(hdr)
            hdr_lay.setContentsMargins(0, 0, 0, 2)
            hdr_lay.setSpacing(6)
            self.lbl_dot = QLabel("● WINGAME")
            hdr_lay.addWidget(self.lbl_dot)
            hdr_lay.addStretch()
            self.btn_lock = QPushButton("🔓")
            self.btn_hide = QPushButton("✕")
            for b in (self.btn_lock, self.btn_hide):
                b.setObjectName("HudCtrlBtn")
                b.setFixedSize(20, 20)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                hdr_lay.addWidget(b)
            lay.addWidget(hdr)
        else:
            self.lbl_dot = QLabel("●")
            lay.addWidget(self.lbl_dot)

        # Enabled metrics from config
        enabled_keys = []
        metric_defs = [
            ("fps", "overlay_show_fps", "FPS", "--"),
            ("low1", "overlay_show_1pct_low", "1% LOW", "--"),
            ("fps_graph", "overlay_show_fps_graph", "CURVE", None),
            ("frametime", "overlay_show_frametime", "FT", "--ms"),
            ("cpu", "overlay_show_cpu", "CPU", "--%"),
            ("gpu", "overlay_show_gpu", "GPU", "--"),
            ("ram", "overlay_show_ram", "RAM", "--%"),
            ("ping", "overlay_show_ping", "PING", "--ms"),
            ("clock", "overlay_show_clock", "TIME", "--:--"),
        ]
        for key, cfg_k, tag, init_val in metric_defs:
            if self.config_mgr.get(cfg_k, True if cfg_k not in ("overlay_show_frametime", "overlay_show_clock") else False):
                enabled_keys.append((key, tag, init_val))

        # Safety: if user turned off every single metric, still show FPS
        if not enabled_keys:
            enabled_keys.append(("fps", "FPS", "--"))

        for idx, (key, tag, init_val) in enumerate(enabled_keys):
            if idx > 0 and not is_vert:
                sep = QFrame()
                sep.setObjectName("HudSep")
                sep.setFixedSize(1, sc["val"] + 3)
                lay.addWidget(sep)
                self._seps.append(sep)

            if key == "fps_graph":
                gw = sc["gw"] + (42 if is_vert else 0)
                gh = sc["gh"] + (6 if is_vert else 0)
                self.fps_graph = _HudFpsGraph(width=gw, height=gh)
                lay.addWidget(self.fps_graph)
                self._metric_containers[key] = self.fps_graph
            else:
                box_w = QWidget()
                box_w.setStyleSheet("background: transparent;")
                bl = QHBoxLayout(box_w)
                bl.setContentsMargins(0, 0, 0, 0)
                bl.setSpacing(6 if is_vert else 4)
                lt = QLabel(tag)
                lt.setObjectName("HudTag")
                lv = QLabel(init_val)
                lv.setObjectName("HudVal")
                bl.addWidget(lt)
                if is_vert:
                    bl.addStretch()
                bl.addWidget(lv)
                lay.addWidget(box_w)
                self._metric_containers[key] = box_w
                self._value_labels[key] = lv

        # Horizontal mode trailing lock/hide controls (only visible when unlocked!)
        if not is_vert:
            self._ctrl_sep = QFrame()
            self._ctrl_sep.setObjectName("HudSep")
            self._ctrl_sep.setFixedSize(1, sc["val"] + 3)
            lay.addWidget(self._ctrl_sep)
            self._seps.append(self._ctrl_sep)

            self.btn_lock = QPushButton("🔓")
            self.btn_lock.setObjectName("HudCtrlBtn")
            self.btn_lock.setFixedSize(22, 22)
            self.btn_lock.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_lock.setToolTip("Lock HUD (No Mouse Interaction)")
            lay.addWidget(self.btn_lock)

            self.btn_hide = QPushButton("✕")
            self.btn_hide.setObjectName("HudCtrlBtn")
            self.btn_hide.setFixedSize(22, 22)
            self.btn_hide.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_hide.setToolTip("Hide HUD Overlay (Ctrl + Shift + O)")
            lay.addWidget(self.btn_hide)
        else:
            self._ctrl_sep = None

        self.btn_lock.clicked.connect(self.toggle_lock)
        self.btn_hide.clicked.connect(self.hide_overlay)

        self.apply_theme_styles()
        if self._last_metrics:
            self._on_metrics_ready(self._last_metrics)

        self.adjustSize()
        # Re-snap cleanly if using a preset position (keeps right/center edges aligned after resize)
        if self.config_mgr.get("overlay_x", None) is None:
            self.snap_to(self.config_mgr.get("overlay_snap", "top_left"), save=False)

    def paintEvent(self, _event):
        """Paints translucent rounded pill directly (avoids Win32 LWA_ALPHA + UpdateLayeredWindow DWM conflicts)."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        sc = self._get_scale()
        rect = QRectF(self.pill.geometry()).adjusted(0.75, 0.75, -0.75, -0.75)
        p.setBrush(QBrush(self._bg_qcolor))
        p.setPen(QPen(self._border_qcolor, 1.5))
        p.drawRoundedRect(rect, float(sc["rad"]), float(sc["rad"]))
        p.end()

    def apply_theme_styles(self):
        sc = self._get_scale()
        is_dark = COLORS.get("is_dark", True)
        bg = COLORS["bg_card"] if is_dark else "#0F172A"
        border = COLORS["border"] if self._locked else COLORS["primary"]
        text_main = COLORS["text_primary"] if is_dark else "#F8FAFC"
        text_muted = COLORS["text_muted"] if is_dark else "#94A3B8"
        sep_col = COLORS["border"] if is_dark else "#334155"

        alpha = max(90, min(255, int(round(255 * (self._opacity_pct / 100.0)))))
        self._bg_qcolor = QColor(bg)
        self._bg_qcolor.setAlpha(alpha)
        self._border_qcolor = QColor(border)
        self._border_qcolor.setAlpha(min(255, alpha + 20))

        self.pill.setStyleSheet(f"""
            QFrame#HudPill {{
                background: transparent;
                border: none;
            }}
            QLabel {{
                border: none;
                background: transparent;
                font-family: 'Segoe UI';
            }}
            QLabel#HudTag {{
                font-size: {sc['tag']}px;
                font-weight: 800;
                color: {text_muted};
                letter-spacing: 0.4px;
            }}
            QLabel#HudVal {{
                font-size: {sc['val']}px;
                font-weight: 800;
                color: {text_main};
            }}
            QPushButton#HudCtrlBtn {{
                background-color: transparent;
                color: {text_muted};
                border: none;
                border-radius: 6px;
                font-size: 11px;
                font-weight: 700;
            }}
            QPushButton#HudCtrlBtn:hover {{
                background-color: {COLORS['primary_light']};
                color: {COLORS['primary']};
            }}
        """)
        self.lbl_dot.setStyleSheet(
            f"font-size: {sc['tag']}px; font-weight: 900; color: {COLORS['primary']}; border: none; background: transparent;"
        )
        for s in self._seps:
            s.setStyleSheet(f"background-color: {sep_col}; border: none;")

        # Hide interactive buttons completely when locked (non-interactive click-through mode!)
        show_ctrls = not self._locked
        self.btn_lock.setText("🔒" if self._locked else "🔓")
        self.btn_lock.setVisible(show_ctrls)
        self.btn_hide.setVisible(show_ctrls)
        if getattr(self, "_ctrl_sep", None) is not None:
            self._ctrl_sep.setVisible(show_ctrls)

        self.adjustSize()
        self.update()
        if self.isVisible():
            self._assert_win32_topmost()

    def _apply_win32_click_through(self, locked: bool):
        """Enables/disables Win32 WS_EX_TRANSPARENT + WS_EX_TOPMOST + WS_EX_TOOLWINDOW cleanly on 64-bit Windows."""
        try:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, bool(locked))
            hwnd = wintypes.HWND(int(self.winId()))
            ex_style = int(_user32.GetWindowLongW(hwnd, GWL_EXSTYLE))
            ex_style |= WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
            if self._always_on_top:
                ex_style |= WS_EX_TOPMOST
            else:
                ex_style &= ~WS_EX_TOPMOST
            if locked:
                ex_style |= WS_EX_TRANSPARENT
            else:
                ex_style &= ~WS_EX_TRANSPARENT
            _user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style)
            _user32.SetWindowPos(
                hwnd,
                HWND_TOPMOST if self._always_on_top else HWND_NOTOPMOST,
                0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER | SWP_FRAMECHANGED,
            )
        except Exception:
            pass

    def _assert_win32_topmost(self):
        """Non-activating Win32 Z-order enforcement above borderless fullscreen games (every 250ms)."""
        if not self.isVisible():
            return
        try:
            hwnd = wintypes.HWND(int(self.winId()))
            if not _user32.IsWindowVisible(hwnd):
                _user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            z_flag = HWND_TOPMOST if self._always_on_top else HWND_NOTOPMOST
            _user32.SetWindowPos(
                hwnd,
                z_flag,
                0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER,
            )
        except Exception:
            pass

    def set_always_on_top(self, enabled: bool, save: bool = True):
        self._always_on_top = bool(enabled)
        if save:
            self.config_mgr.set("overlay_always_on_top", self._always_on_top)
        if self.isVisible():
            self._apply_win32_click_through(self._locked)
            if self._always_on_top:
                if not self._topmost_timer.isActive():
                    self._topmost_timer.start()
            else:
                self._topmost_timer.stop()

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_win32_click_through(self._locked)

    def set_locked(self, locked: bool, save: bool = True):
        self._locked = bool(locked)
        if save:
            self.config_mgr.set("overlay_locked", self._locked)
        self.apply_theme_styles()
        if self.isVisible():
            self._apply_win32_click_through(self._locked)
        self.lock_changed.emit(self._locked)

    def toggle_lock(self):
        self.set_locked(not self._locked, save=True)

    def is_locked(self) -> bool:
        return self._locked

    def set_opacity_percent(self, pct: int, save: bool = True):
        pct = max(40, min(100, int(pct)))
        self._opacity_pct = pct
        # Apply translucency directly in paintEvent (no setWindowOpacity LWA_ALPHA conflict!)
        self.apply_theme_styles()
        if save:
            self.config_mgr.set("overlay_opacity", pct)

    def set_layout_mode(self, mode: str, save: bool = True):
        mode = "vertical" if mode == "vertical" else "horizontal"
        self._layout_mode = mode
        if save:
            self.config_mgr.set("overlay_layout", mode)
        self.rebuild_ui()
        if self.isVisible():
            self._apply_win32_click_through(self._locked)

    def set_scale_mode(self, scale: str, save: bool = True):
        if scale not in self.SCALE_PRESETS:
            scale = "normal"
        self._scale_mode = scale
        if save:
            self.config_mgr.set("overlay_scale", scale)
        self.rebuild_ui()
        if self.isVisible():
            self._apply_win32_click_through(self._locked)

    def set_metric_visible(self, cfg_key: str, visible: bool):
        self.config_mgr.set(cfg_key, bool(visible))
        self.rebuild_ui()
        if self.isVisible():
            self._apply_win32_click_through(self._locked)

    def snap_to(self, preset: str, save: bool = True):
        """Snaps the HUD cleanly to any screen corner/edge without needing to unlock it."""
        self.adjustSize()
        screen = QApplication.primaryScreen()
        if screen is None:
            self.move(16, 16)
            return
        geo = screen.availableGeometry()
        w = max(self.width(), self.sizeHint().width())
        h = max(self.height(), self.sizeHint().height())
        margin = 14

        if preset == "top_center":
            x = geo.left() + (geo.width() - w) // 2
            y = geo.top() + margin
        elif preset == "top_right":
            x = geo.right() - w - margin
            y = geo.top() + margin
        elif preset == "bottom_left":
            x = geo.left() + margin
            y = geo.bottom() - h - margin
        elif preset == "bottom_right":
            x = geo.right() - w - margin
            y = geo.bottom() - h - margin
        else:  # top_left
            preset = "top_left"
            x = geo.left() + margin
            y = geo.top() + margin

        self.move(x, y)
        if save:
            self.config_mgr.set("overlay_snap", preset)
            self.config_mgr.set("overlay_x", None)
            self.config_mgr.set("overlay_y", None)

    def reset_position(self):
        self.snap_to("top_left", save=True)

    def _restore_position(self):
        sx = self.config_mgr.get("overlay_x", None)
        sy = self.config_mgr.get("overlay_y", None)
        screen = QApplication.primaryScreen()
        if sx is not None and sy is not None and screen is not None:
            geo = screen.availableGeometry()
            x = max(geo.left(), min(int(sx), geo.right() - 100))
            y = max(geo.top(), min(int(sy), geo.bottom() - 40))
            self.move(x, y)
        else:
            self.snap_to(self.config_mgr.get("overlay_snap", "top_left"), save=False)

    def _start_worker(self):
        if self._worker is None or not self._worker.isRunning():
            self._worker = _OverlayMetricsWorker(self)
            self._worker.metrics_ready.connect(self._on_metrics_ready)
            self._worker.start()

    def _stop_worker(self):
        if self._worker is not None:
            self._worker.stop()
            self._worker = None

    def show_overlay(self, save: bool = True):
        self.apply_theme_styles()
        self._restore_position()
        self.show()
        self._apply_win32_click_through(self._locked)
        if self._always_on_top:
            self._topmost_timer.start()
        self._start_worker()
        if save:
            self.config_mgr.set("overlay_enabled", True)
        self.visibility_changed.emit(True)

    def hide_overlay(self, save: bool = True):
        self._topmost_timer.stop()
        self._stop_worker()
        self.hide()
        if save:
            self.config_mgr.set("overlay_enabled", False)
        self.visibility_changed.emit(False)

    def toggle_overlay(self) -> bool:
        if self.isVisible():
            self.hide_overlay(save=True)
            return False
        self.show_overlay(save=True)
        return True

    def shutdown(self):
        self._topmost_timer.stop()
        self._stop_worker()
        self.hide()

    def _set_val(self, key: str, text: str, color_hex: str):
        lbl = self._value_labels.get(key)
        if lbl is None:
            return
        sc = self._get_scale()
        lbl.setText(text)
        lbl.setStyleSheet(
            f"font-size: {sc['val']}px; font-weight: 800; color: {color_hex}; border: none; background: transparent;"
        )

    def _on_metrics_ready(self, m: dict):
        self._last_metrics = m
        fps = int(m.get("fps", 0))
        low1 = int(m.get("low1", 0))
        ft = float(m.get("frametime_ms", 0.0))
        hz = int(m.get("refresh_hz", 144))

        fps_col = COLORS["success"] if fps >= 58 else (COLORS["warning"] if fps >= 35 else COLORS["danger"])
        self._set_val("fps", f"{fps}", fps_col)

        low_col = COLORS["cpu_fg"] if low1 >= 45 else (COLORS["warning"] if low1 >= 25 else COLORS["danger"])
        self._set_val("low1", f"{low1}", low_col)

        ft_col = COLORS["text_primary"] if ft <= 18.0 else (COLORS["warning"] if ft <= 30.0 else COLORS["danger"])
        self._set_val("frametime", f"{ft:.1f}ms", ft_col)

        if self.fps_graph is not None:
            self.fps_graph.set_data(m.get("fps_history", []), refresh_hz=hz, accent_hex=fps_col)

        cpu = int(m.get("cpu", 0))
        cpu_col = COLORS["danger"] if cpu >= 85 else (COLORS["warning"] if cpu >= 65 else COLORS["cpu_fg"])
        self._set_val("cpu", f"{cpu}%", cpu_col)

        gpu_pct = m.get("gpu_pct")
        gpu_temp = m.get("gpu_temp")
        if gpu_temp is not None and gpu_pct is not None:
            g_col = COLORS["danger"] if gpu_temp >= 82 else (COLORS["warning"] if gpu_temp >= 70 else COLORS["gpu_fg"])
            self._set_val("gpu", f"{int(gpu_pct)}% {int(gpu_temp)}°C", g_col)
        elif gpu_temp is not None:
            g_col = COLORS["danger"] if gpu_temp >= 82 else COLORS["gpu_fg"]
            self._set_val("gpu", f"{int(gpu_temp)}°C", g_col)
        else:
            self._set_val("gpu", "iGPU", COLORS["gpu_fg"])

        ram_pct = int(m.get("ram_pct", 0))
        ram_used = m.get("ram_used_gb", 0.0)
        ram_total = m.get("ram_total_gb", 0.0)
        r_col = COLORS["danger"] if ram_pct >= 88 else (COLORS["warning"] if ram_pct >= 75 else COLORS["ram_fg"])
        self._set_val("ram", f"{ram_used:.1f} / {ram_total:.1f}G", r_col)

        ping_ms = m.get("ping_ms")
        if ping_ms is not None:
            p_col = COLORS["danger"] if ping_ms >= 95 else (COLORS["warning"] if ping_ms >= 50 else COLORS["success"])
            self._set_val("ping", f"{ping_ms}ms", p_col)
        else:
            self._set_val("ping", "Offline", COLORS["text_muted"])

        self._set_val("clock", str(m.get("clock", datetime.now().strftime("%H:%M"))), COLORS["text_secondary"])
        # Only resize when width/height actually grows beyond current size so Qt doesn't spam SetWindowPos
        hint = self.sizeHint()
        if abs(hint.width() - self.width()) > 14 or abs(hint.height() - self.height()) > 6:
            self.resize(hint)
            if self.isVisible():
                self._assert_win32_topmost()

    def mousePressEvent(self, event):
        if not self._locked and event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not self._locked and self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag_offset is not None:
            self._drag_offset = None
            pos = self.pos()
            self.config_mgr.set("overlay_x", pos.x())
            self.config_mgr.set("overlay_y", pos.y())
            event.accept()
            return
        super().mouseReleaseEvent(event)
