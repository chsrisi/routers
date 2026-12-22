"""Time zones (as order-checker's timezone.py). Timestamps are stored and served in UTC. The
operations zone (OPS_TZ) decides which local day an instant belongs to and when the operations
day starts and ends (OPS_START, OPS_END)."""

from datetime import UTC, datetime

from src.config import settings


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """Aware UTC; a naive value is taken as UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def local_day(t: datetime) -> str:
    """The operations day (YYYY-MM-DD) an instant belongs to."""
    return t.astimezone(settings.tz).date().isoformat()


def ops_end_on(day: str) -> datetime:
    """When the operations day `day` (YYYY-MM-DD) ends (OPS_END, local time)."""
    return datetime.combine(datetime.fromisoformat(day).date(), settings.ops_end, settings.tz)


def local_hhmm(t: datetime) -> str:
    return t.astimezone(settings.tz).strftime("%H:%M")
