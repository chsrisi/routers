"""Published phone-app releases for over-the-air updates (plan T4.1, OTA_UPDATES_SPEC, as
order-checker's services/client_releases.py).

`<APP_RELEASES_DIR>/latest.json` describes the newest APK; `scripts.publish_client_release`
writes it atomically after the APK itself. The file is re-read only when its modification time
or size changes, so a check costs one `stat`.
"""

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

from src.config import settings

log = logging.getLogger(__name__)

LATEST_FILE = "latest.json"
APK_MEDIA_TYPE = "application/vnd.android.package-archive"

_lock = threading.Lock()
_cache: dict[str, Any] = {"key": None, "value": None}


def releases_dir() -> Path:
    return Path(settings.app_releases_dir)


def apk_name(version_code: int) -> str:
    return f"routers-{version_code}.apk"


def latest() -> dict[str, Any] | None:
    """The published `latest.json`, or None when nothing is published (or it is unreadable,
    which is logged)."""
    path = releases_dir() / LATEST_FILE
    try:
        stat = os.stat(path)
    except FileNotFoundError:
        return None
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    with _lock:
        if _cache["key"] == key:
            return _cache["value"]
        try:
            value = json.loads(path.read_text())
            if not isinstance(value, dict) or not isinstance(value.get("version_code"), int):
                raise ValueError("latest.json has no integer version_code")
        except (OSError, ValueError) as exc:
            log.error("app release metadata unreadable: %s", exc)
            value = None
        _cache["key"], _cache["value"] = key, value
        return value


def latest_answer() -> dict[str, Any] | None:
    """What `GET /api/device/app/latest` answers, or None while nothing is published."""
    release = latest()
    if not release:
        return None
    return {
        "version_code": release["version_code"],
        "version_name": str(release.get("version_name", "")),
        "apk_url": f"/api/device/app/apk/{release['version_code']}",
        "sha256": str(release.get("sha256", "")),
        "size_bytes": release.get("size_bytes"),
        "min_supported_version_code": release.get("min_supported_version_code"),
        "notes": release.get("notes"),
        "published_at": release.get("published_at"),
    }


def apk_path(version_code: int) -> Path | None:
    path = releases_dir() / apk_name(version_code)
    return path if path.is_file() else None
