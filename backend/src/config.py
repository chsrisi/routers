"""Settings from the environment (see .env.example). Read once at import."""

import os
from dataclasses import dataclass, field
from datetime import time
from zoneinfo import ZoneInfo


def _time(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", "postgresql+psycopg://routers:routers@localhost:5432/routers"
        )
    )
    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", "dev-only-secret"))
    admin_username: str = field(default_factory=lambda: os.getenv("ADMIN_USERNAME", "admin"))
    admin_password: str = field(default_factory=lambda: os.getenv("ADMIN_PASSWORD", "admin"))
    photo_dir: str = field(default_factory=lambda: os.getenv("PHOTO_DIR", "./data/photos"))
    # Operations day (the phone opens a shift at ops_start on its own, the server closes it at
    # ops_end). Local time of the operations.
    tz: ZoneInfo = field(default_factory=lambda: ZoneInfo(os.getenv("OPS_TZ", "Asia/Jakarta")))
    ops_start: time = field(default_factory=lambda: _time(os.getenv("OPS_START", "08:00")))
    ops_end: time = field(default_factory=lambda: _time(os.getenv("OPS_END", "21:00")))
    run_scheduler: bool = field(
        default_factory=lambda: os.getenv("RUN_SCHEDULER", "1") not in ("0", "false")
    )


settings = Settings()
