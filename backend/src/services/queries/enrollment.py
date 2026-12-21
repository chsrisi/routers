"""Enrollment codes (QR_ENROLLMENT_SPEC §4.2): one transaction per function."""

import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Any

from sqlalchemy import delete, update

from src.models import Device, DeviceEvent, EnrollmentCode, row
from src.services.queries.engine import get_db
from src.timezone import utcnow


class DeviceDisabled(Exception):
    pass


def put_code(device_id: int, code_hash: str, created_by: str, expires_at: datetime) -> dict:
    """Stores a device's new code, replacing its unused ones. Raises LookupError for an unknown
    device and DeviceDisabled for a disabled one; returns the device row."""
    with get_db() as db:
        device = db.get(Device, device_id)
        if device is None:
            raise LookupError("device")
        if not device.active:
            raise DeviceDisabled
        db.execute(
            delete(EnrollmentCode).where(
                EnrollmentCode.device_id == device_id, EnrollmentCode.used_at.is_(None)
            )
        )
        db.add(
            EnrollmentCode(
                code_hash=code_hash,
                device_id=device_id,
                created_by=created_by,
                expires_at=expires_at,
            )
        )
        db.commit()
        return row(device)


def enroll(
    code_hash: str, new_key: Callable[[int], tuple[str, str]]
) -> tuple[dict[str, Any], str] | None:
    """Uses the code and gives its device a new key, in one transaction: the code is taken with
    one UPDATE, so of two racing phones only one wins. None for an unknown, used or expired code;
    DeviceDisabled (code left unused) for a disabled device. Records an `enrolled` event."""
    now = utcnow()
    with get_db() as db:
        taken = db.execute(
            update(EnrollmentCode)
            .where(
                EnrollmentCode.code_hash == code_hash,
                EnrollmentCode.used_at.is_(None),
                EnrollmentCode.expires_at > now,
            )
            .values(used_at=now)
            .returning(EnrollmentCode.device_id, EnrollmentCode.created_by)
        ).first()
        if taken is None:
            db.rollback()
            return None
        device = db.get(Device, taken.device_id)
        if device is None or not device.active:
            db.rollback()
            raise DeviceDisabled
        key, device.key_hash = new_key(device.id)
        db.add(
            DeviceEvent(
                client_id=str(uuid.uuid4()),
                device_id=device.id,
                shift_id=None,
                t=now,
                kind="enrolled",
                detail={"code_by": taken.created_by},
            )
        )
        db.commit()
        return row(device), key
