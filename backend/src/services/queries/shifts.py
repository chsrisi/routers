"""Shifts: open, close, list, edit."""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select

from src.models import Device, Flag, Shift, row
from src.services.queries.engine import get_db
from src.timezone import local_day, utcnow


def get_shift(shift_id: int) -> dict[str, Any] | None:
    with get_db() as db:
        s = db.get(Shift, shift_id)
        return row(s) if s else None


def open_shift_of(device_id: int) -> dict[str, Any] | None:
    with get_db() as db:
        s = db.scalar(select(Shift).where(Shift.device_id == device_id, Shift.ended_at.is_(None)))
        return row(s) if s else None


def open_shifts() -> list[dict[str, Any]]:
    with get_db() as db:
        return [row(s) for s in db.scalars(select(Shift).where(Shift.ended_at.is_(None)))]


def open_shift(device_id: int, started_at: datetime | None, auto: bool) -> dict[str, Any]:
    """Idempotent: the device's open shift if there is one, else a new one."""
    with get_db() as db:
        current = db.scalar(
            select(Shift).where(Shift.device_id == device_id, Shift.ended_at.is_(None))
        )
        if current is not None:
            return row(current)
        device = db.get(Device, device_id)
        now = utcnow()
        start = min(started_at or now, now)
        shift = Shift(
            device_id=device_id,
            driver_name=device.driver_name if device else "",
            day=local_day(start),
            started_at=start,
            started_by="auto" if auto else "manual",
        )
        db.add(shift)
        db.commit()
        return row(shift)


def close_shift(shift_id: int, ended_at: datetime | None, by: str) -> dict[str, Any]:
    """Ends the shift (no-op when it has ended already)."""
    with get_db() as db:
        shift = db.get(Shift, shift_id)
        if shift is None:
            raise LookupError("shift")
        if shift.ended_at is None:
            shift.ended_at = min(ended_at or utcnow(), utcnow())
            shift.ended_by = by
            db.commit()
        return row(shift)


def recent_shifts(device_id: int, *, since: timedelta | None = None, limit: int | None = None):
    """The device's latest shifts, newest first (detached rows, for `shift_for`)."""
    with get_db() as db:
        q = select(Shift).where(Shift.device_id == device_id).order_by(Shift.started_at.desc())
        if since is not None:
            q = q.where(Shift.started_at >= utcnow() - since)
        if limit is not None:
            q = q.limit(limit)
        return list(db.scalars(q))


def list_shifts(day_from: str | None, day_to: str | None, limit: int) -> list[dict[str, Any]]:
    """Newest first, with the number of open flags and the device's name."""
    with get_db() as db:
        q = select(Shift).order_by(Shift.started_at.desc()).limit(limit)
        if day_from:
            q = q.where(Shift.day >= day_from)
        if day_to:
            q = q.where(Shift.day <= day_to)
        counts = dict(
            db.execute(
                select(Flag.shift_id, func.count())
                .where(Flag.status == "open")
                .group_by(Flag.shift_id)
            ).all()
        )
        names = {d.id: d.name for d in db.scalars(select(Device))}
        return [
            row(s) | {"open_flags": counts.get(s.id, 0), "device_name": names.get(s.device_id)}
            for s in db.scalars(q)
        ]


def patch_shift(shift_id: int, changes: dict[str, Any]) -> dict[str, Any]:
    with get_db() as db:
        s = db.get(Shift, shift_id)
        if s is None:
            raise LookupError("shift")
        for k, v in changes.items():
            setattr(s, k, v)
        db.commit()
        return row(s)
