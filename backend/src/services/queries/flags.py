"""Flags: saving the detectors' results, listing, review."""

from typing import Any

from sqlalchemy import select

from src.domain import detect
from src.models import Flag, Shift, row
from src.services.queries.engine import get_db
from src.timezone import utcnow


def save_result(shift_id: int, result: detect.ShiftResult) -> list[dict[str, Any]]:
    """Upserts the shift's flags by key (the review fields are never touched) and its summary;
    returns the flags that are new or changed severity (for live alerts)."""
    with get_db() as db:
        shift = db.get(Shift, shift_id)
        if shift is None:
            raise LookupError("shift")
        existing = {f.key: f for f in db.scalars(select(Flag).where(Flag.shift_id == shift_id))}
        changed: list[Flag] = []
        for out in result.flags:
            f = existing.get(out.key)
            if f is None:
                f = Flag(shift_id=shift_id, key=out.key, status="open")
                db.add(f)
                changed.append(f)
            elif f.severity != out.severity:
                changed.append(f)
            f.kind, f.severity, f.title = out.kind, out.severity, out.title
            f.t_start, f.t_end, f.detail, f.lat, f.lng = (
                out.t_start,
                out.t_end,
                out.detail,
                out.lat,
                out.lng,
            )
        shift.gps_km = result.gps_km
        shift.summary = result.summary
        shift.processed_at = utcnow()
        db.commit()
        return [row(f) for f in changed]


def list_flags(status: str | None, shift_id: int | None, limit: int) -> list[dict[str, Any]]:
    with get_db() as db:
        q = select(Flag).order_by(Flag.t_start.desc()).limit(limit)
        if status:
            q = q.where(Flag.status == status)
        if shift_id:
            q = q.where(Flag.shift_id == shift_id)
        return [row(f) for f in db.scalars(q)]


def open_flags(limit: int = 200) -> list[dict[str, Any]]:
    return list_flags("open", None, limit)


def flags_of(shift_id: int) -> list[dict[str, Any]]:
    with get_db() as db:
        return [
            row(f)
            for f in db.scalars(
                select(Flag).where(Flag.shift_id == shift_id).order_by(Flag.t_start)
            )
        ]


def review_flag(flag_id: int, status: str, note: str) -> dict[str, Any]:
    with get_db() as db:
        f = db.get(Flag, flag_id)
        if f is None:
            raise LookupError("flag")
        f.status, f.review_note = status, note
        f.reviewed_at = utcnow()
        db.commit()
        return row(f)
