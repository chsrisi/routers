"""Shift rules without I/O: which shift an item belongs to, readings from photos, PostGIS
values. Any layer may import this module (docs/CODE_RULES.md §1.1)."""

from datetime import datetime, timedelta
from typing import Any, Protocol

# Items are put in the shift whose time span holds their timestamp, with this slack each side.
SHIFT_SLACK = timedelta(minutes=5)


class ShiftSpan(Protocol):
    started_at: datetime
    ended_at: datetime | None


def wkt(lat: float, lng: float) -> str:
    """A PostGIS geography value for a position (EWKT, SRID 4326)."""
    return f"SRID=4326;POINT({lng} {lat})"


def shift_for[S: ShiftSpan](shifts: list[S], t: datetime, now: datetime) -> S | None:
    for s in shifts:
        end = s.ended_at or now
        if s.started_at - SHIFT_SLACK <= t <= end + SHIFT_SLACK:
            return s
    return None


def apply_photo(shift: Any, kind: str, value: str | None) -> None:
    """Copy an odometer (km) or fuel (E–F) reading from a photo onto its shift."""
    if value in (None, ""):
        return
    if kind in ("start_odo", "end_odo"):
        try:
            km = float(value)
        except ValueError:
            return
        if kind == "start_odo":
            shift.start_odo_km = km
        else:
            shift.end_odo_km = km
    elif kind == "start_fuel":
        shift.start_fuel = value
    elif kind == "end_fuel":
        shift.end_fuel = value
