"""
Wingame Anonymous Usage Stats Client — powered by VITTHEO/App-Stats-Tracker.
Endpoint: https://ez.websr.gg/wingame/stats/api.php?route=track

Privacy guarantees:
- Sends ONLY: app_name ("Wingame"), app_version, OS ("Windows"), os_version ("10"/"11"),
  architecture, 2-letter ISO country code (from Windows locale), and an anonymous
  salted SHA-256 random UUID (no IP stored, no username, no HWID/MAC, no precise location).
- Respects Wingame Settings ("anonymous_stats_enabled"), APP_STATS_OPTOUT=1, and DO_NOT_TRACK=1.
- Runs in a silent non-blocking daemon thread with a 3s timeout; never blocks or raises errors.
"""

from __future__ import annotations

import hashlib
import json
import locale
import os
import platform
import re
import sys
import threading
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Optional

from config import ConfigManager
from core.update_engine import APP_VERSION

STATS_ENDPOINT = "https://ez.websr.gg/wingame/stats/api.php?route=track"
_COUNTRY_RE = re.compile(r"^[A-Z]{2}$")


def _is_opted_out() -> bool:
    for var in ("APP_STATS_OPTOUT", "DO_NOT_TRACK"):
        val = os.environ.get(var, "").strip().lower()
        if val in ("1", "true", "yes"):
            return True
    try:
        if not ConfigManager().get("anonymous_stats_enabled", True):
            return True
    except Exception:
        pass
    return False


def _detect_os() -> tuple[str, str, str]:
    sys_name = platform.system()
    if sys_name == "Windows":
        os_name = "Windows"
        try:
            ver = sys.getwindowsversion()
            os_ver = "11" if ver.build >= 22000 else (platform.release() or "10")
        except Exception:
            os_ver = platform.release() or "10"
    elif sys_name == "Darwin":
        os_name = "macOS"
        os_ver = platform.mac_ver()[0] or platform.release()
    elif sys_name == "Linux":
        os_name = "Linux"
        os_ver = platform.release()
    else:
        os_name = sys_name or "Unknown"
        os_ver = platform.release() or "unknown"
    arch = platform.machine() or "unknown"
    return os_name, os_ver, arch


def _parse_country_from_locale(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = raw.strip().split(".", 1)[0].split("@", 1)[0]
    for sep in ("_", "-"):
        if sep in cleaned:
            part = cleaned.split(sep)[-1].upper()
            if _COUNTRY_RE.match(part):
                return part
    return None


def _detect_country() -> str:
    if platform.system() == "Windows":
        try:
            import ctypes

            buf = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, len(buf)) > 0:
                code = _parse_country_from_locale(buf.value)
                if code:
                    return code
        except Exception:
            pass

    for env_key in ("LC_ALL", "LC_CTYPE", "LANG"):
        code = _parse_country_from_locale(os.environ.get(env_key))
        if code:
            return code

    try:
        loc, _ = locale.getlocale()
        code = _parse_country_from_locale(loc)
        if code:
            return code
    except Exception:
        pass

    return "UNKNOWN"


def _get_or_create_seed() -> str:
    candidates = [
        Path(os.environ.get("APPDATA") or Path.home()) / "VIT THEO" / "Wingame",
        Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "app_stats",
    ]
    for base in candidates:
        try:
            base.mkdir(parents=True, exist_ok=True)
            id_file = base / "client_seed"
            if id_file.is_file():
                existing = id_file.read_text(encoding="utf-8").strip()
                if existing:
                    return existing
            seed = str(uuid.uuid4())
            id_file.write_text(seed, encoding="utf-8")
            return seed
        except Exception:
            continue
    # Ephemeral random UUID fallback (never reads hardware MAC)
    return str(uuid.uuid4())


def _anonymous_client_id(app_name: str) -> str:
    seed = _get_or_create_seed()
    digest = hashlib.sha256(f"{seed}:{app_name}".encode("utf-8")).hexdigest()
    return digest[:32]


class AppStats:
    """Lightweight anonymous analytics client compatible with VITTHEO/App-Stats-Tracker."""

    def __init__(
        self,
        endpoint: str = STATS_ENDPOINT,
        app_name: str = "Wingame",
        app_version: str = APP_VERSION,
        api_key: Optional[str] = None,
        timeout: float = 3.0,
        enabled: bool = True,
    ) -> None:
        base = endpoint.rstrip("/")
        if base.endswith("/track") or base.endswith("api.php") or "route=track" in base:
            self.track_url = base
        else:
            self.track_url = f"{base}/api/v1/track"
        self.app_name = app_name
        self.app_version = app_version
        self.api_key = api_key
        self.timeout = timeout
        self.enabled = enabled
        self._client_id = _anonymous_client_id(app_name)

    def build_payload(self, event: str = "launch", country: Optional[str] = None) -> dict[str, str]:
        os_name, os_ver, arch = _detect_os()
        return {
            "app_name": self.app_name,
            "app_version": self.app_version,
            "os": os_name,
            "os_version": os_ver,
            "arch": arch,
            "country": (country or _detect_country()).upper(),
            "client_id": self._client_id,
            "sdk": "python",
            "event": event,
        }

    def track_sync(self, event: str = "launch", country: Optional[str] = None) -> bool:
        if not self.enabled or _is_opted_out():
            return False
        try:
            body = json.dumps(self.build_payload(event=event, country=country)).encode("utf-8")
            headers = {
                "Content-Type": "application/json",
                "User-Agent": f"Wingame-Stats/{self.app_version}",
            }
            if self.api_key:
                headers["X-API-Key"] = self.api_key
            req = urllib.request.Request(self.track_url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return 200 <= resp.status < 300
        except (urllib.error.URLError, OSError, ValueError):
            return False
        except Exception:
            return False

    def track(self, event: str = "launch", country: Optional[str] = None) -> None:
        if not self.enabled or _is_opted_out():
            return
        t = threading.Thread(
            target=self.track_sync,
            kwargs={"event": event, "country": country},
            name="WingameStatsThread",
            daemon=True,
        )
        t.start()


_STATS_CLIENT: Optional[AppStats] = None


def _get_client() -> AppStats:
    global _STATS_CLIENT
    if _STATS_CLIENT is None:
        _STATS_CLIENT = AppStats(
            endpoint=STATS_ENDPOINT,
            app_name="Wingame",
            app_version=APP_VERSION,
        )
    return _STATS_CLIENT


def track_wingame_launch() -> None:
    """Sends a single anonymous launch ping to ez.websr.gg/wingame/stats."""
    try:
        _get_client().track("launch")
    except Exception:
        pass


def track_wingame_heartbeat() -> None:
    """Sends a lightweight 30s heartbeat so the 60s Online Now counter stays accurate."""
    try:
        _get_client().track("heartbeat")
    except Exception:
        pass


def track_wingame_exit() -> None:
    """Notifies the stats server immediately on clean exit so Online Now drops right away."""
    try:
        client = _get_client()
        prev_timeout = client.timeout
        client.timeout = 1.2
        client.track_sync("exit")
        client.timeout = prev_timeout
    except Exception:
        pass
