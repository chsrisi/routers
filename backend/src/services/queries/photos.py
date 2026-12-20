"""Odometer, fuel and proof photos (the files live under PHOTO_DIR)."""

from datetime import datetime
from typing import Any

from sqlalchemy import select

from src.domain.shifts import apply_photo
from src.models import Photo, Shift, row
from src.services.queries.engine import get_db


def photo_id_for_client(client_id: str) -> int | None:
    with get_db() as db:
        return db.scalar(select(Photo.id).where(Photo.client_id == client_id))


def photo_kinds(shift_id: int) -> list[str]:
    with get_db() as db:
        return sorted(set(db.scalars(select(Photo.kind).where(Photo.shift_id == shift_id))))


def photos_of(shift_id: int) -> list[dict[str, Any]]:
    with get_db() as db:
        return [
            row(p, "path")
            for p in db.scalars(select(Photo).where(Photo.shift_id == shift_id).order_by(Photo.t))
        ]


def photo_path(photo_id: int) -> str | None:
    with get_db() as db:
        return db.scalar(select(Photo.path).where(Photo.id == photo_id))


def add_photo(
    *,
    client_id: str,
    device_id: int,
    shift_id: int,
    kind: str,
    value: str | None,
    t: datetime,
    lat: float | None,
    lng: float | None,
    path: str,
) -> int:
    """Stores the photo and copies its reading onto the shift; returns the photo's id."""
    with get_db() as db:
        photo = Photo(
            client_id=client_id,
            device_id=device_id,
            shift_id=shift_id,
            kind=kind,
            value=value,
            t=t,
            lat=lat,
            lng=lng,
            path=path,
        )
        db.add(photo)
        shift = db.get(Shift, shift_id)
        if shift is not None:
            apply_photo(shift, kind, value)
        db.commit()
        return photo.id
