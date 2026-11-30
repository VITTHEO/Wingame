"""
Wingame Crash Logger & Diagnostic Report Engine (BETA-0.17A).
Writes rotating logs to %APPDATA%\\VIT THEO\\Wingame\\logs\\wingame.log
and installs global exception hooks so crashes are cleanly recorded.
"""

import os
import sys
import logging
import platform
import tempfile
import threading
import traceback
from datetime import datetime
from logging.handlers import RotatingFileHandler

import psutil


_LOGGER_NAME = "Wingame"
_initialized = False


def get_log_dir() -> str:
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    candidates = [
        os.path.join(appdata, "VIT THEO", "Wingame", "logs"),
        os.path.join(tempfile.gettempdir(), "Wingame_Logs"),
    ]
    for path in candidates:
        try:
            os.makedirs(path, exist_ok=True)
            return path
        except Exception:
            continue
    return tempfile.gettempdir()


def get_log_file() -> str:
    return os.path.join(get_log_dir(), "wingame.log")


def get_logger() -> logging.Logger:
    global _initialized
    logger = logging.getLogger(_LOGGER_NAME)
    if _initialized:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False

    try:
        handler = RotatingFileHandler(
            get_log_file(),
            maxBytes=1_048_576,  # 1 MB per file
            backupCount=3,
            encoding="utf-8",
        )
        fmt = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    except Exception:
        # Fallback to null handler if disk is read-only
        logger.addHandler(logging.NullHandler())

    _initialized = True
    return logger


def install_exception_hooks() -> None:
    """Installs global sys and threading exception hooks to log uncaught errors."""
    logger = get_logger()
    logger.info("=== Wingame session started (PID %s, Frozen=%s) ===", os.getpid(), getattr(sys, "frozen", False))

    orig_excepthook = sys.excepthook

    def _handle_exception(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            orig_excepthook(exc_type, exc_value, exc_tb)
            return
        tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logger.critical("Uncaught exception:\n%s", tb_str)
        try:
            orig_excepthook(exc_type, exc_value, exc_tb)
        except Exception:
            pass

    sys.excepthook = _handle_exception

    if hasattr(threading, "excepthook"):
        orig_thread_hook = threading.excepthook

        def _handle_thread_exception(args):
            tb_str = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
            t_name = getattr(args.thread, "name", "unknown")
            logger.critical("Uncaught thread exception (%s):\n%s", t_name, tb_str)
            try:
                orig_thread_hook(args)
            except Exception:
                pass

        threading.excepthook = _handle_thread_exception


def read_recent_logs(max_lines: int = 40) -> str:
    path = get_log_file()
    if not os.path.exists(path):
        return "(No log entries yet)"
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        tail = lines[-max_lines:] if len(lines) > max_lines else lines
        return "".join(tail).strip() or "(Log file is empty)"
    except Exception as e:
        return f"(Could not read log file: {e})"


def build_diagnostic_report(hotkey_status: dict | None = None) -> str:
    """Builds a safe, non-personal diagnostic Markdown summary for GitHub issue reports."""
    from core.update_engine import APP_VERSION
    from core.winmemorycleaner import is_admin
    from config import ConfigManager

    cfg = ConfigManager()
    mem = psutil.virtual_memory()
    hk_str = "Unknown"
    if isinstance(hotkey_status, dict) and hotkey_status:
        parts = [f"{k}={'OK' if v else 'FAIL'}" for k, v in hotkey_status.items()]
        hk_str = ", ".join(parts)

    lines = [
        "### Wingame Diagnostic Report",
        f"- **Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **Wingame Version**: `{APP_VERSION}` (Frozen: `{getattr(sys, 'frozen', False)}`)",
        f"- **OS**: {platform.system()} {platform.release()} ({platform.version()}) [{platform.architecture()[0]}]",
        f"- **Python**: {platform.python_version()}",
        f"- **Privileges**: {'Administrator' if is_admin() else 'Standard User'}",
        f"- **CPU Threads**: {psutil.cpu_count(logical=True)}",
        f"- **RAM**: {round(mem.total / (1024**3), 1)} GB ({mem.percent}% used)",
        f"- **Theme**: `{cfg.get('theme', 'sparkle_light')}`",
        f"- **Game Watcher**: `{'ON' if cfg.get('game_watcher_enabled', True) else 'OFF'}`",
        f"- **Auto-Killer**: `{'ON' if cfg.get('auto_kill_enabled', False) else 'OFF'}` ({cfg.get('auto_kill_interval_ms', 250)} ms)",
        f"- **Global Hotkeys**: `{hk_str}`",
        "",
        "#### Recent Log Entries",
        "```text",
        read_recent_logs(40),
        "```",
    ]
    return "\n".join(lines)
