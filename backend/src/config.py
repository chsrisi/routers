"""Settings from secret files and the environment (see .env.example). Read once at import.

A value is looked up as in order-checker (`docs/OPERATIONS.md` "Secret management"):

1. the Docker secret `/run/secrets/<key>`
2. `SECRETS_DIR/<key>` when SECRETS_DIR is set, else `backend/.secrets/<key>` or
   `./.secrets/<key>` (local runs). Tests and the migration gate set SECRETS_DIR to an empty
   place, so a developer's local secrets never steer them at a real database.
3. the environment variable, then the default

Keys are looked up in lower case as files (`database_url`), upper case in the environment.
"""

import logging
import os
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from typing import overload
from zoneinfo import ZoneInfo

logger = logging.getLogger("routers.config")

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _secret_paths(key: str) -> list[Path]:
    name = key.lower()
    secrets_dir = os.getenv("SECRETS_DIR")
    local = (
        [Path(secrets_dir) / name]
        if secrets_dir
        else [BACKEND_DIR / ".secrets" / name, Path.cwd() / ".secrets" / name]
    )
    return [Path("/run/secrets") / name, *local]


@overload
def get_config_value(key: str) -> str | None: ...
@overload
def get_config_value(key: str, default: str) -> str: ...


def get_config_value(key: str, default: str | None = None) -> str | None:
    """A secret file's first non-empty value, else the environment, else `default`."""
    for path in _secret_paths(key):
        if path.is_file():
            try:
                value = path.read_text(encoding="utf-8").strip()
            except OSError as exc:
                # Names the setting and the file, never the value.
                logger.warning("cannot read setting %s from file %s: %s", key, path, exc)
                continue
            if value:
                return value
    value = os.getenv(key.upper())
    return default if value is None else value


def get_config_bool(key: str, default: bool) -> bool:
    value = get_config_value(key)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() not in ("0", "false", "no", "off")


def _time(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


# Development-only fallbacks; production rules refuse them (settings_guard.py).
DEV_SECRET_KEY = "dev-only-secret-key-never-use-in-production"

# development | staging | production. Unset or unknown means production rules (fail closed;
# settings_guard.py).
APP_ENV = (get_config_value("APP_ENV") or "production").strip().lower()


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: get_config_value(
            "DATABASE_URL", "postgresql+psycopg://routers:routers@localhost:5432/routers"
        )
    )
    secret_key: str = field(default_factory=lambda: get_config_value("SECRET_KEY", DEV_SECRET_KEY))
    admin_username: str = field(default_factory=lambda: get_config_value("ADMIN_USERNAME", "admin"))
    admin_password: str = field(default_factory=lambda: get_config_value("ADMIN_PASSWORD", "admin"))
    # The address the phone uses to reach this server (QR enrollment, QR_ENROLLMENT_SPEC E4),
    # e.g. the LAN address. Unset: enrollment answers 409 outside development.
    public_address: str = field(
        default_factory=lambda: (get_config_value("PUBLIC_ADDRESS") or "").strip()
    )
    # Cloudflare Access service token the phone sends through the public hostname
    # (ROUTERS_DELTA round 4, E7). The id may be in .env; the secret only as a file secret
    # (`.secrets/device_access_client_secret`, mounted by compose.tunnel.yaml). Both or neither.
    device_access_client_id: str = field(
        default_factory=lambda: (get_config_value("DEVICE_ACCESS_CLIENT_ID") or "").strip()
    )
    device_access_client_secret: str = field(
        default_factory=lambda: (get_config_value("DEVICE_ACCESS_CLIENT_SECRET") or "").strip()
    )
    # Login through order-checker (UNIFIED_LOGIN_SPEC §10, plan T2.4): its internal address on
    # the shared network (`http://oc-internal:8001`, compose.sister.yaml) and routers' service
    # key `ocs_<id>.<secret>`, only as a file secret (`.secrets/oc_service_key`). Both or
    # neither; unset, `/api/auth/sso` answers 409 and routers' own login is the only one.
    oc_internal_url: str = field(
        default_factory=lambda: (get_config_value("OC_INTERNAL_URL") or "").strip().rstrip("/")
    )
    oc_service_key: str = field(
        default_factory=lambda: (get_config_value("OC_SERVICE_KEY") or "").strip()
    )
    # Over-the-air app updates (plan T4.1): where published APKs and latest.json live, and the
    # LAN address the phone updates from (P-9: updates are LAN-only; handed out in /today).
    app_releases_dir: str = field(
        default_factory=lambda: get_config_value("APP_RELEASES_DIR", "./data/releases/app")
    )
    app_update_address: str = field(
        default_factory=lambda: (get_config_value("APP_UPDATE_ADDRESS") or "").strip().rstrip("/")
    )
    photo_dir: str = field(default_factory=lambda: get_config_value("PHOTO_DIR", "./data/photos"))
    # Operations day (the phone opens a shift at ops_start on its own, the server closes it at
    # ops_end). Local time of the operations.
    tz: ZoneInfo = field(
        default_factory=lambda: ZoneInfo(get_config_value("OPS_TZ", "Asia/Jakarta"))
    )
    ops_start: time = field(default_factory=lambda: _time(get_config_value("OPS_START", "08:00")))
    ops_end: time = field(default_factory=lambda: _time(get_config_value("OPS_END", "21:00")))
    run_scheduler: bool = field(default_factory=lambda: get_config_bool("RUN_SCHEDULER", True))
    log_level: str = field(default_factory=lambda: get_config_value("LOG_LEVEL", "INFO"))
    log_format: str = field(default_factory=lambda: get_config_value("LOG_FORMAT", "text"))


settings = Settings()
