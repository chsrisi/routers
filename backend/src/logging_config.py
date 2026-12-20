"""Application logging (as order-checker's logging_config.py, console only).

JSON by default so container runtimes can index fields; ``LOG_FORMAT=text`` for readable local
output, ``LOG_LEVEL`` for verbosity. Tokens, device keys, passwords and positions must never be
passed as log fields.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from src.config import settings


class JsonFormatter(logging.Formatter):
    """Serialize standard log attributes and safe structured extras as JSON."""

    _reserved = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in self._reserved and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, separators=(",", ":"))


def configure_logging() -> None:
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    formatter: logging.Formatter = (
        logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        if settings.log_format.lower() == "text"
        else JsonFormatter()
    )
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)
