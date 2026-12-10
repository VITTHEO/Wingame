"""
Wingame Anti-Cheat Safe FPS, 1% Low & Frametime Engine (BETA-0.20A).

100% Zero-Injection (safe with Vanguard, Easy Anti-Cheat, BattlEye & FACEIT):
  1. Primary backend (Administrator mode): Real-time Windows ETW consumer listening
     to Microsoft-Windows-DXGI Present_Start events (same kernel telemetry used by
     Intel PresentMon & NVIDIA FrameView) filtered to the foreground process PID.
  2. Automatic fallback (Standard / Desktop idle): Native Win32 DWM
     DwmGetCompositionTimingInfo (_pack_=1, 292 bytes) measuring desktop compositor
     pacing and refresh rate without requiring elevation.
"""

import time
import ctypes
import threading
from collections import deque
from ctypes import wintypes

# ---------------------------------------------------------------------------
# Win32 Helpers (Foreground PID + DWM Timing Info)
# ---------------------------------------------------------------------------
_user32 = ctypes.windll.user32
_dwmapi = ctypes.windll.dwmapi
_advapi32 = ctypes.windll.advapi32
_kernel32 = ctypes.windll.kernel32


class UNSIGNED_RATIO(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("uiNumerator", wintypes.UINT), ("uiDenominator", wintypes.UINT)]


class DWM_TIMING_INFO(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("rateRefresh", UNSIGNED_RATIO),
        ("qpcRefreshPeriod", ctypes.c_uint64),
        ("rateCompose", UNSIGNED_RATIO),
        ("qpcVBlank", ctypes.c_uint64),
        ("cRefresh", ctypes.c_uint64),
        ("cDXRefresh", wintypes.UINT),
        ("qpcCompose", ctypes.c_uint64),
        ("cFrame", ctypes.c_uint64),
        ("cDXPresent", wintypes.UINT),
        ("cRefreshFrame", ctypes.c_uint64),
        ("cFrameSubmitted", ctypes.c_uint64),
        ("cDXPresentSubmitted", wintypes.UINT),
        ("cFrameConfirmed", ctypes.c_uint64),
        ("cDXPresentConfirmed", wintypes.UINT),
        ("cRefreshConfirmed", ctypes.c_uint64),
        ("cDXRefreshConfirmed", wintypes.UINT),
        ("cFramesLate", ctypes.c_uint64),
        ("cFramesOutstanding", wintypes.UINT),
        ("cFrameDisplayed", ctypes.c_uint64),
        ("qpcFrameDisplayed", ctypes.c_uint64),
        ("cRefreshFrameDisplayed", ctypes.c_uint64),
        ("cFrameComplete", ctypes.c_uint64),
        ("qpcFrameComplete", ctypes.c_uint64),
        ("cFramePending", ctypes.c_uint64),
        ("qpcFramePending", ctypes.c_uint64),
        ("cFramesDisplayed", ctypes.c_uint64),
        ("cFramesComplete", ctypes.c_uint64),
        ("cFramesPending", ctypes.c_uint64),
        ("cFramesAvailable", ctypes.c_uint64),
        ("cFramesDropped", ctypes.c_uint64),
        ("cFramesMissed", ctypes.c_uint64),
        ("cRefreshNextDisplayed", ctypes.c_uint64),
        ("cRefreshNextPresented", ctypes.c_uint64),
        ("cRefreshesDisplayed", ctypes.c_uint64),
        ("cRefreshesPresented", ctypes.c_uint64),
        ("cRefreshStarted", ctypes.c_uint64),
        ("cPixelsReceived", ctypes.c_uint64),
        ("cPixelsDrawn", ctypes.c_uint64),
        ("cBuffersEmpty", ctypes.c_uint64),
    ]


def get_foreground_pid() -> int:
    try:
        hwnd = _user32.GetForegroundWindow()
        if not hwnd:
            return 0
        pid = wintypes.DWORD(0)
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)
    except Exception:
        return 0


def query_dwm_timing() -> tuple[float, int, int]:
    """Returns (refresh_hz, cRefresh, cFramesDropped + cFramesMissed) using packed DWM_TIMING_INFO."""
    try:
        info = DWM_TIMING_INFO()
        info.cbSize = ctypes.sizeof(DWM_TIMING_INFO)
        hr = _dwmapi.DwmGetCompositionTimingInfo(None, ctypes.byref(info))
        if hr == 0:
            hz = info.rateRefresh.uiNumerator / max(1, info.rateRefresh.uiDenominator)
            dropped = int(info.cFramesDropped) + int(info.cFramesMissed)
            return float(hz), int(info.cRefresh), dropped
    except Exception:
        pass
    return 60.0, 0, 0


# ---------------------------------------------------------------------------
# Lightweight Real-Time ETW Consumer for Microsoft-Windows-DXGI Present_Start
# ---------------------------------------------------------------------------
class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _make_guid(d1: int, d2: int, d3: int, d4_bytes: tuple[int, ...]) -> GUID:
    return GUID(d1, d2, d3, (ctypes.c_ubyte * 8)(*d4_bytes))


# Microsoft-Windows-DXGI {CA11C036-0102-4A2D-A6AD-F03CFED5D3C9}
DXGI_PROVIDER_GUID = _make_guid(0xCA11C036, 0x0102, 0x4A2D, (0xA6, 0xAD, 0xF0, 0x3C, 0xFE, 0xD5, 0xD3, 0xC9))
# Microsoft-Windows-D3D9 {783ACA0A-790E-4D7F-8451-AA850511C6B9}
D3D9_PROVIDER_GUID = _make_guid(0x783ACA0A, 0x790E, 0x4D7F, (0x84, 0x51, 0xAA, 0x85, 0x05, 0x11, 0xC6, 0xB9))

WNODE_FLAG_TRACED_GUID = 0x00020000
EVENT_TRACE_REAL_TIME_MODE = 0x00000100
EVENT_TRACE_CONTROL_STOP = 1
EVENT_CONTROL_CODE_ENABLE_PROVIDER = 1
TRACE_LEVEL_INFORMATION = 4
PROCESS_TRACE_MODE_REAL_TIME = 0x00000100
PROCESS_TRACE_MODE_EVENT_RECORD = 0x10000000
INVALID_PROCESSTRACE_HANDLE = ctypes.c_uint64(-1).value
ETW_SESSION_NAME = "WingameHudFpsSession"


class WNODE_HEADER(ctypes.Structure):
    _fields_ = [
        ("BufferSize", wintypes.ULONG),
        ("ProviderId", wintypes.ULONG),
        ("HistoricalContext", ctypes.c_uint64),
        ("TimeStamp", ctypes.c_int64),
        ("Guid", GUID),
        ("ClientContext", wintypes.ULONG),
        ("Flags", wintypes.ULONG),
    ]


class EVENT_TRACE_PROPERTIES(ctypes.Structure):
    _fields_ = [
        ("Wnode", WNODE_HEADER),
        ("BufferSize", wintypes.ULONG),
        ("MinimumBuffers", wintypes.ULONG),
        ("MaximumBuffers", wintypes.ULONG),
        ("MaximumFileSize", wintypes.ULONG),
        ("LogFileMode", wintypes.ULONG),
        ("FlushTimer", wintypes.ULONG),
        ("EnableFlags", wintypes.ULONG),
        ("AgeLimit", ctypes.c_long),
        ("NumberOfBuffers", wintypes.ULONG),
        ("FreeBuffers", wintypes.ULONG),
        ("EventsLost", wintypes.ULONG),
        ("BuffersWritten", wintypes.ULONG),
        ("LogBuffersLost", wintypes.ULONG),
        ("RealTimeBuffersLost", wintypes.ULONG),
        ("LoggerThreadId", wintypes.HANDLE),
        ("LogFileNameOffset", wintypes.ULONG),
        ("LoggerNameOffset", wintypes.ULONG),
    ]


class EVENT_DESCRIPTOR(ctypes.Structure):
    _fields_ = [
        ("Id", wintypes.USHORT),
        ("Version", ctypes.c_ubyte),
        ("Channel", ctypes.c_ubyte),
        ("Level", ctypes.c_ubyte),
        ("Opcode", ctypes.c_ubyte),
        ("Task", wintypes.USHORT),
        ("Keyword", ctypes.c_uint64),
    ]


class EVENT_HEADER(ctypes.Structure):
    _fields_ = [
        ("Size", wintypes.USHORT),
        ("HeaderType", wintypes.USHORT),
        ("Flags", wintypes.USHORT),
        ("EventProperty", wintypes.USHORT),
        ("ThreadId", wintypes.ULONG),
        ("ProcessId", wintypes.ULONG),
        ("TimeStamp", ctypes.c_int64),
        ("ProviderId", GUID),
        ("EventDescriptor", EVENT_DESCRIPTOR),
        ("KernelTime", wintypes.ULONG),
        ("UserTime", wintypes.ULONG),
        ("ActivityId", GUID),
    ]


class ETW_BUFFER_CONTEXT(ctypes.Structure):
    _fields_ = [
        ("ProcessorNumber", ctypes.c_ubyte),
        ("Alignment", ctypes.c_ubyte),
        ("LoggerId", wintypes.USHORT),
    ]


class EVENT_RECORD(ctypes.Structure):
    _fields_ = [
        ("EventHeader", EVENT_HEADER),
        ("BufferContext", ETW_BUFFER_CONTEXT),
        ("ExtendedDataCount", wintypes.USHORT),
        ("UserDataLength", wintypes.USHORT),
        ("ExtendedData", ctypes.c_void_p),
        ("UserData", ctypes.c_void_p),
        ("UserContext", ctypes.c_void_p),
    ]


class SYSTEMTIME(ctypes.Structure):
    _fields_ = [
        ("wYear", wintypes.WORD), ("wMonth", wintypes.WORD), ("wDayOfWeek", wintypes.WORD),
        ("wDay", wintypes.WORD), ("wHour", wintypes.WORD), ("wMinute", wintypes.WORD),
        ("wSecond", wintypes.WORD), ("wMilliseconds", wintypes.WORD),
    ]


class TIME_ZONE_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("Bias", ctypes.c_long),
        ("StandardName", ctypes.c_wchar * 32),
        ("StandardDate", SYSTEMTIME),
        ("StandardBias", ctypes.c_long),
        ("DaylightName", ctypes.c_wchar * 32),
        ("DaylightDate", SYSTEMTIME),
        ("DaylightBias", ctypes.c_long),
    ]


class TRACE_LOGFILE_HEADER(ctypes.Structure):
    _fields_ = [
        ("BufferSize", wintypes.ULONG),
        ("Version", wintypes.ULONG),
        ("ProviderVersion", wintypes.ULONG),
        ("NumberOfProcessors", wintypes.ULONG),
        ("EndTime", ctypes.c_int64),
        ("TimerResolution", wintypes.ULONG),
        ("MaximumFileSize", wintypes.ULONG),
        ("LogFileMode", wintypes.ULONG),
        ("BuffersWritten", wintypes.ULONG),
        ("StartBuffers", wintypes.ULONG),
        ("PointerSize", wintypes.ULONG),
        ("EventsLost", wintypes.ULONG),
        ("CpuSpeedInMHz", wintypes.ULONG),
        ("LoggerName", wintypes.LPWSTR),
        ("LogFileName", wintypes.LPWSTR),
        ("TimeZone", TIME_ZONE_INFORMATION),
        ("BootTime", ctypes.c_int64),
        ("PerfFreq", ctypes.c_int64),
        ("StartTime", ctypes.c_int64),
        ("ReservedFlags", wintypes.ULONG),
        ("BuffersRead", wintypes.ULONG),
    ]


class EVENT_TRACE_HEADER(ctypes.Structure):
    _fields_ = [
        ("Size", wintypes.USHORT),
        ("FieldTypeFlags", wintypes.USHORT),
        ("Type", ctypes.c_ubyte),
        ("Level", ctypes.c_ubyte),
        ("Version", wintypes.USHORT),
        ("ThreadId", wintypes.ULONG),
        ("ProcessId", wintypes.ULONG),
        ("TimeStamp", ctypes.c_int64),
        ("Guid", GUID),
        ("KernelTime", wintypes.ULONG),
        ("UserTime", wintypes.ULONG),
    ]


class EVENT_TRACE(ctypes.Structure):
    _fields_ = [
        ("Header", EVENT_TRACE_HEADER),
        ("InstanceId", wintypes.ULONG),
        ("ParentInstanceId", wintypes.ULONG),
        ("ParentGuid", GUID),
        ("MofData", ctypes.c_void_p),
        ("MofLength", wintypes.ULONG),
        ("ClientContext", wintypes.ULONG),
    ]


EVENT_RECORD_CALLBACK = ctypes.WINFUNCTYPE(None, ctypes.POINTER(EVENT_RECORD))
BUFFER_CALLBACK = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)


class EVENT_TRACE_LOGFILEW(ctypes.Structure):
    _fields_ = [
        ("LogFileName", wintypes.LPWSTR),
        ("LoggerName", wintypes.LPWSTR),
        ("CurrentTime", ctypes.c_int64),
        ("BuffersRead", wintypes.ULONG),
        ("ProcessTraceMode", wintypes.ULONG),
        ("CurrentEvent", EVENT_TRACE),
        ("LogfileHeader", TRACE_LOGFILE_HEADER),
        ("BufferCallback", BUFFER_CALLBACK),
        ("BufferSize", wintypes.ULONG),
        ("Filled", wintypes.ULONG),
        ("EventsLost", wintypes.ULONG),
        ("EventRecordCallback", EVENT_RECORD_CALLBACK),
        ("IsKernelTrace", wintypes.ULONG),
        ("Context", ctypes.c_void_p),
    ]


_advapi32.StartTraceW.argtypes = [ctypes.POINTER(ctypes.c_uint64), wintypes.LPCWSTR, ctypes.c_void_p]
_advapi32.StartTraceW.restype = wintypes.ULONG
_advapi32.ControlTraceW.argtypes = [ctypes.c_uint64, wintypes.LPCWSTR, ctypes.c_void_p, wintypes.ULONG]
_advapi32.ControlTraceW.restype = wintypes.ULONG
_advapi32.EnableTraceEx2.argtypes = [
    ctypes.c_uint64, ctypes.POINTER(GUID), wintypes.ULONG, ctypes.c_ubyte,
    ctypes.c_uint64, ctypes.c_uint64, wintypes.ULONG, ctypes.c_void_p
]
_advapi32.EnableTraceEx2.restype = wintypes.ULONG
_advapi32.OpenTraceW.argtypes = [ctypes.POINTER(EVENT_TRACE_LOGFILEW)]
_advapi32.OpenTraceW.restype = ctypes.c_uint64
_advapi32.ProcessTrace.argtypes = [ctypes.POINTER(ctypes.c_uint64), wintypes.ULONG, ctypes.c_void_p, ctypes.c_void_p]
_advapi32.ProcessTrace.restype = wintypes.ULONG
_advapi32.CloseTrace.argtypes = [ctypes.c_uint64]
_advapi32.CloseTrace.restype = wintypes.ULONG


def _alloc_trace_properties(session_name: str):
    name_bytes = (len(session_name) + 2) * 2
    total_size = ctypes.sizeof(EVENT_TRACE_PROPERTIES) + name_bytes + 64
    buf = ctypes.create_string_buffer(total_size)
    props = EVENT_TRACE_PROPERTIES.from_buffer(buf)
    props.Wnode.BufferSize = total_size
    props.Wnode.Flags = WNODE_FLAG_TRACED_GUID
    props.Wnode.ClientContext = 1  # QPC high-resolution clock
    props.LogFileMode = EVENT_TRACE_REAL_TIME_MODE
    props.BufferSize = 64
    props.MinimumBuffers = 4
    props.MaximumBuffers = 16
    props.FlushTimer = 1
    props.LoggerNameOffset = ctypes.sizeof(EVENT_TRACE_PROPERTIES)
    return buf, props


class FpsMonitor:
    """
    Hybrid Anti-Cheat Safe FPS / 1% Low / Frametime monitor.
    Uses ETW DXGI Present_Start events when Admin (real game FPS), with
    automatic DWM timing fallback when idle or in Standard Mode.
    """
    def __init__(self, history_len: int = 44):
        self._lock = threading.Lock()
        self._own_pid = int(_kernel32.GetCurrentProcessId())
        self._running = False
        self._etw_active = False
        self._session_handle = ctypes.c_uint64(0)
        self._trace_handle = INVALID_PROCESSTRACE_HANDLE
        self._etw_thread: threading.Thread | None = None
        self._dwm_thread: threading.Thread | None = None
        self._cb_ref = None
        self._buf_cb_ref = None

        # High-resolution frame timestamps (seconds) & frametimes (ms) from ETW
        self._qpc_freq = self._query_qpc_freq()
        self._etw_last_ts: dict[int, int] = {}
        self._etw_frame_times = deque(maxlen=400)   # (monotonic_s, dt_ms)
        self._etw_last_event_mono = 0.0

        # DWM compositor fallback telemetry
        self._dwm_refresh_hz = 60.0
        self._dwm_frame_times = deque(maxlen=180)   # (monotonic_s, dt_ms)
        self._fps_history = deque(maxlen=history_len)

    @staticmethod
    def _query_qpc_freq() -> float:
        freq = ctypes.c_int64(0)
        _kernel32.QueryPerformanceFrequency(ctypes.byref(freq))
        return float(max(1, freq.value))

    def start(self):
        if self._running:
            return
        self._running = True
        self._start_etw_if_possible()
        self._dwm_thread = threading.Thread(target=self._dwm_poll_loop, daemon=True)
        self._dwm_thread.start()

    def stop(self):
        self._running = False
        if self._trace_handle != INVALID_PROCESSTRACE_HANDLE:
            try:
                _advapi32.CloseTrace(self._trace_handle)
            except Exception:
                pass
            self._trace_handle = INVALID_PROCESSTRACE_HANDLE
        if self._etw_active:
            try:
                buf, _props = _alloc_trace_properties(ETW_SESSION_NAME)
                _advapi32.ControlTraceW(0, ETW_SESSION_NAME, buf, EVENT_TRACE_CONTROL_STOP)
            except Exception:
                pass
            self._etw_active = False

    def _start_etw_if_possible(self):
        try:
            # Stop any stale session left from a previous crash
            buf_stop, _ = _alloc_trace_properties(ETW_SESSION_NAME)
            _advapi32.ControlTraceW(0, ETW_SESSION_NAME, buf_stop, EVENT_TRACE_CONTROL_STOP)

            buf, _props = _alloc_trace_properties(ETW_SESSION_NAME)
            handle = ctypes.c_uint64(0)
            res = _advapi32.StartTraceW(ctypes.byref(handle), ETW_SESSION_NAME, buf)
            if res != 0:
                self._etw_active = False
                return

            self._session_handle = handle
            # Enable DXGI & D3D9 Present events
            _advapi32.EnableTraceEx2(
                handle.value, ctypes.byref(DXGI_PROVIDER_GUID),
                EVENT_CONTROL_CODE_ENABLE_PROVIDER, TRACE_LEVEL_INFORMATION,
                0xFFFFFFFFFFFFFFFF, 0, 0, None
            )
            _advapi32.EnableTraceEx2(
                handle.value, ctypes.byref(D3D9_PROVIDER_GUID),
                EVENT_CONTROL_CODE_ENABLE_PROVIDER, TRACE_LEVEL_INFORMATION,
                0xFFFFFFFFFFFFFFFF, 0, 0, None
            )

            self._etw_active = True
            self._etw_thread = threading.Thread(target=self._etw_consumer_loop, daemon=True)
            self._etw_thread.start()
        except Exception:
            self._etw_active = False

    def _etw_consumer_loop(self):
        def _on_event(rec_ptr):
            if not self._running or not rec_ptr:
                return
            try:
                hdr = rec_ptr.contents.EventHeader
                ev_id = int(hdr.EventDescriptor.Id)
                # DXGI Present_Start = 42, DXGI PresentMultiplaneOverlay_Start = 55, D3D9 Present_Start = 1
                if ev_id not in (42, 55, 1):
                    return
                pid = int(hdr.ProcessId)
                if pid <= 4 or pid == self._own_pid:
                    return
                fg_pid = get_foreground_pid()
                if fg_pid and pid != fg_pid:
                    return

                ts = int(hdr.TimeStamp)
                now = time.monotonic()
                with self._lock:
                    prev = self._etw_last_ts.get(pid)
                    self._etw_last_ts[pid] = ts
                    self._etw_last_event_mono = now
                    if prev is not None and ts > prev:
                        # ETW ClientContext=1 uses QPC ticks
                        dt_ms = ((ts - prev) / self._qpc_freq) * 1000.0
                        if 0.5 <= dt_ms <= 500.0:
                            self._etw_frame_times.append((now, dt_ms))
            except Exception:
                pass

        def _on_buffer(_log_ptr):
            return 1 if self._running else 0

        self._cb_ref = EVENT_RECORD_CALLBACK(_on_event)
        self._buf_cb_ref = BUFFER_CALLBACK(_on_buffer)

        logfile = EVENT_TRACE_LOGFILEW()
        logfile.LoggerName = ETW_SESSION_NAME
        logfile.ProcessTraceMode = PROCESS_TRACE_MODE_REAL_TIME | PROCESS_TRACE_MODE_EVENT_RECORD
        logfile.EventRecordCallback = self._cb_ref
        logfile.BufferCallback = self._buf_cb_ref

        th = _advapi32.OpenTraceW(ctypes.byref(logfile))
        if th == INVALID_PROCESSTRACE_HANDLE:
            self._etw_active = False
            return

        self._trace_handle = th
        arr = (ctypes.c_uint64 * 1)(th)
        try:
            _advapi32.ProcessTrace(arr, 1, None, None)
        except Exception:
            pass
        finally:
            try:
                _advapi32.CloseTrace(th)
            except Exception:
                pass
            self._trace_handle = INVALID_PROCESSTRACE_HANDLE

    def _dwm_poll_loop(self):
        hz, prev_refresh, prev_dropped = query_dwm_timing()
        self._dwm_refresh_hz = hz
        prev_mono = time.monotonic()

        while self._running:
            time.sleep(0.25)
            if not self._running:
                break
            hz, cur_refresh, cur_dropped = query_dwm_timing()
            now = time.monotonic()
            dt = now - prev_mono
            if hz > 10.0:
                self._dwm_refresh_hz = hz
            if dt > 0.05:
                d_drop = max(0, cur_dropped - prev_dropped)
                base_hz = max(30.0, self._dwm_refresh_hz)
                eff_fps = max(1.0, base_hz - (d_drop / dt))
                est_ms = 1000.0 / eff_fps
                with self._lock:
                    self._dwm_frame_times.append((now, est_ms))
                    if d_drop > 0:
                        # Reflect stutter spike in 1% Low when compositor drops frames
                        self._dwm_frame_times.append((now, min(250.0, est_ms * (1.0 + d_drop * 0.45))))
                prev_refresh = cur_refresh
                prev_dropped = cur_dropped
                prev_mono = now

    def get_snapshot(self) -> dict:
        """
        Returns:
            {
                "fps": int,
                "low1": int,
                "frametime_ms": float,
                "history": list[float],
                "source": "ETW" | "DWM",
                "refresh_hz": int,
            }
        """
        now = time.monotonic()
        with self._lock:
            use_etw = self._etw_active and (now - self._etw_last_event_mono) < 1.5 and len(self._etw_frame_times) >= 4
            if use_etw:
                recent = [dt for t, dt in self._etw_frame_times if (now - t) <= 1.2]
                source = "ETW"
            else:
                recent = [dt for t, dt in self._dwm_frame_times if (now - t) <= 1.5]
                source = "DWM"

            if recent:
                avg_ms = sum(recent) / len(recent)
                fps = max(1, int(round(1000.0 / max(0.5, avg_ms))))
                sorted_ms = sorted(recent)
                # 1% Low FPS = 1000 / 99th-percentile frametime (highest 1% slowest frames)
                idx_99 = min(len(sorted_ms) - 1, max(0, int(len(sorted_ms) * 0.99)))
                p99_ms = max(avg_ms, sorted_ms[idx_99])
                low1 = max(1, min(fps, int(round(1000.0 / max(0.5, p99_ms)))))
                frametime_ms = round(avg_ms, 1)
            else:
                # Idle desktop (no DWM repaints) -> display monitor refresh baseline gracefully
                base_fps = max(30, int(round(self._dwm_refresh_hz)))
                fps = base_fps
                low1 = base_fps
                frametime_ms = round(1000.0 / base_fps, 1)

            self._fps_history.append(float(fps))
            hist = list(self._fps_history)

        return {
            "fps": fps,
            "low1": low1,
            "frametime_ms": frametime_ms,
            "history": hist,
            "source": source,
            "refresh_hz": int(round(self._dwm_refresh_hz)),
        }
