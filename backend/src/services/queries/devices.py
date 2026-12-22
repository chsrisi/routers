"""Phones (devices): one transaction per function, plain dicts out."""

from collections.abc import Callable
from typing import Any

from sqlalchemy import select

from src.models import Device, Shift, row
from src.services.queries.engine import get_db


def get_device(device_id: int) -> Device | None:
    """The device row (detached), for key checks."""
    with get_db() as db:
        return db.scalar(select(Device).where(Device.id == device_id))


def device_row(device_id: int) -> dict[str, Any] | None:
    with get_db() as db:
        d = db.get(Device, device_id)
        return row(d) if d else None


def list_devices() -> list[dict[str, Any]]:
    with get_db() as db:
        return [row(d) for d in db.scalars(select(Device).order_by(Device.id))]


def devices_with_open_shift() -> list[tuple[dict[str, Any], dict[str, Any] | None]]:
    """Every device with its open shift (or None), by id."""
    with get_db() as db:
        out = []
        for d in db.scalars(select(Device).order_by(Device.id)):
            shift = db.scalar(
                select(Shift).where(Shift.device_id == d.id, Shift.ended_at.is_(None))
            )
            out.append((row(d), row(shift) if shift else None))
        return out


def create_device(
    name: str, driver_name: str, new_key: Callable[[int], tuple[str, str]]
) -> tuple[dict[str, Any], str]:
    """Creates the device and its key (`new_key(id)` → (key, hash)); returns (row, key)."""
    with get_db() as db:
        d = Device(name=name, driver_name=driver_name, key_hash="-")
        db.add(d)
        db.flush()
        key, d.key_hash = new_key(d.id)
        db.commit()
        db.refresh(d)
        return row(d), key


def rotate_key(
    device_id: int, new_key: Callable[[int], tuple[str, str]]
) -> tuple[dict[str, Any], str]:
    with get_db() as db:
        d = db.get(Device, device_id)
        if d is None:
            raise LookupError("device")
        key, d.key_hash = new_key(d.id)
        db.commit()
        return row(d), key


def patch_device(device_id: int, changes: dict[str, Any]) -> dict[str, Any]:
    with get_db() as db:
        d = db.get(Device, device_id)
        if d is None:
            raise LookupError("device")
        for k, v in changes.items():
            setattr(d, k, v)
        db.commit()
        return row(d)
