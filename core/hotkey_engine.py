"""
Windows Native Global Hotkey Engine (zero external dependencies).
Runs a dedicated Win32 message thread with user32.RegisterHotKey + GetMessageW
(0% CPU when all shortcuts register natively), plus a lightweight GetAsyncKeyState
edge-trigger fallback for any shortcut already claimed by another app.
"""

import time
import ctypes
import threading
from ctypes import wintypes
from PyQt6.QtCore import QThread, pyqtSignal
from core.logger_engine import get_logger


WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
PM_REMOVE = 0x0001

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

VK_CONTROL = 0x11
VK_SHIFT = 0x10

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
_user32.RegisterHotKey.restype = wintypes.BOOL

_user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.UnregisterHotKey.restype = wintypes.BOOL

_user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
_user32.GetMessageW.restype = wintypes.BOOL

_user32.PeekMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT
]
_user32.PeekMessageW.restype = wintypes.BOOL

_user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.PostThreadMessageW.restype = wintypes.BOOL

_user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
_user32.GetAsyncKeyState.restype = ctypes.c_short

_kernel32.GetCurrentThreadId.argtypes = []
_kernel32.GetCurrentThreadId.restype = wintypes.DWORD


class GlobalHotkeyManager(QThread):
    """
    Listens for system-wide Windows hotkeys on a dedicated Win32 message thread.
    Works reliably in Python and frozen PyInstaller .exe builds, whether Wingame is
    focused, minimized to System Tray, or while playing games.
    """
    hotkey_triggered = pyqtSignal(str)     # 'deep_ram' | 'quick_ram' | 'toggle_killer' | 'toggle_overlay'
    registration_updated = pyqtSignal(dict)  # {label: 'native' | 'fallback'}

    HOTKEY_DEFS = [
        (101, MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, ord("R"), "deep_ram", "Ctrl + Shift + R"),
        (102, MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, ord("Q"), "quick_ram", "Ctrl + Shift + Q"),
        (103, MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, ord("K"), "toggle_killer", "Ctrl + Shift + K"),
        (104, MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, ord("O"), "toggle_overlay", "Ctrl + Shift + O"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._thread_id = None
        self._ready_event = threading.Event()
        self._stop_flag = threading.Event()
        self._registered_ids = {}
        self._status_map = {}
        self._active = False
        self._logger = get_logger()

    def register_all(self) -> int:
        """Starts the dedicated Win32 hotkey thread and activates all shortcuts."""
        self.unregister_all()
        self._ready_event.clear()
        self._stop_flag.clear()
        self.start()
        self._ready_event.wait(timeout=2.0)
        return len(self._status_map)

    def unregister_all(self):
        """Cleanly stops the Win32 message loop and unregisters all shortcuts."""
        self._stop_flag.set()
        if self.isRunning():
            tid = self._thread_id
            if tid:
                try:
                    _user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
                except Exception:
                    pass
            if not self.wait(1500):
                self.terminate()
                self.wait(500)
        self._thread_id = None
        self._registered_ids.clear()
        self._status_map.clear()
        self._active = False

    def is_active(self) -> bool:
        return self._active

    def get_status(self) -> dict:
        return dict(self._status_map)

    @staticmethod
    def _is_key_down(vk: int) -> bool:
        return bool(_user32.GetAsyncKeyState(vk) & 0x8000)

    def run(self):
        self._thread_id = int(_kernel32.GetCurrentThreadId())
        msg = wintypes.MSG()
        # Force creation of this thread's Win32 message queue
        _user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)

        self._registered_ids.clear()
        self._status_map.clear()
        fallback_items = []  # (vk, action, label)

        for hk_id, mods, vk, action, label in self.HOTKEY_DEFS:
            ctypes.set_last_error(0)
            ok = bool(_user32.RegisterHotKey(None, hk_id, mods, vk))
            if not ok:
                # Retry without MOD_NOREPEAT
                ctypes.set_last_error(0)
                ok = bool(_user32.RegisterHotKey(None, hk_id, mods & ~MOD_NOREPEAT, vk))
            err = ctypes.get_last_error()
            if ok:
                self._registered_ids[hk_id] = action
                self._status_map[label] = "native"
                self._logger.info("[Hotkeys] Registered native global shortcut: %s (%s)", label, action)
            else:
                fallback_items.append((vk, action, label))
                self._status_map[label] = "fallback"
                self._logger.warning(
                    "[Hotkeys] Native RegisterHotKey failed for %s (err=%s); enabling key-state fallback.",
                    label, err
                )

        self._active = True
        self.registration_updated.emit(dict(self._status_map))
        self._ready_event.set()

        try:
            if not fallback_items:
                # Optimal 0% CPU blocking Win32 message loop
                while not self._stop_flag.is_set():
                    ret = _user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                    if ret <= 0:
                        break
                    if msg.message == WM_HOTKEY:
                        action = self._registered_ids.get(int(msg.wParam))
                        if action:
                            self._logger.info("[Hotkeys] Triggered (native): %s", action)
                            self.hotkey_triggered.emit(action)
            else:
                # Hybrid loop: drains WM_HOTKEY + edge-detects any fallback shortcuts every 35ms
                prev_down = {vk: False for vk, _, _ in fallback_items}
                last_fire = {vk: 0.0 for vk, _, _ in fallback_items}
                while not self._stop_flag.is_set():
                    while _user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
                        if msg.message == WM_QUIT:
                            self._stop_flag.set()
                            break
                        if msg.message == WM_HOTKEY:
                            action = self._registered_ids.get(int(msg.wParam))
                            if action:
                                self._logger.info("[Hotkeys] Triggered (native): %s", action)
                                self.hotkey_triggered.emit(action)

                    if self._stop_flag.is_set():
                        break

                    ctrl_shift = self._is_key_down(VK_CONTROL) and self._is_key_down(VK_SHIFT)
                    now = time.monotonic()
                    for vk, action, _label in fallback_items:
                        is_down = ctrl_shift and self._is_key_down(vk)
                        if is_down and not prev_down[vk] and (now - last_fire[vk] > 0.65):
                            last_fire[vk] = now
                            self._logger.info("[Hotkeys] Triggered (fallback): %s", action)
                            self.hotkey_triggered.emit(action)
                        prev_down[vk] = is_down

                    time.sleep(0.035)
        except Exception as e:
            self._logger.error("[Hotkeys] Loop error: %s", e)
        finally:
            for hk_id in list(self._registered_ids.keys()):
                try:
                    _user32.UnregisterHotKey(None, hk_id)
                except Exception:
                    pass
            self._registered_ids.clear()
            self._active = False
