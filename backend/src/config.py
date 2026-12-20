"""Settings from secret files and the environment (see .env.example). Read once at import.

A value is looked up as in order-checker (`docs/OPERATIONS.md` "Secret management"):

1. `SECRETS_DIR/<key>` when SECRETS_DIR is set
2. the Docker secret `/run/secrets/<key>`
3. `backend/.secrets/<key>` or `./.secrets/<key>` (local runs)
4. the environment variable, then the default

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
    paths = [
        Path("/run/secrets") / name,
        BACKEND_DIR / ".secrets" / name,
        Path.cwd() / ".secrets" / name,
    ]
    secrets_dir = os.getenv("SECRETS_DIR")
    if secrets_dir:
        paths.insert(0, Path(secrets_dir) / name)
    return paths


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
                logger.warning("cannot read secret %s from %s: %s", key, path, exc)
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
