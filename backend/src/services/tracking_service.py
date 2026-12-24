"""The phone's workflows (`/api/device/*`): today's view, shift start and end, data batches,
photos. Live updates go to the consoles after the commit."""

import asyncio
import os
import uuid
from datetime import datetime
from typing import Any

from src.config import settings
from src.domain.shifts import shift_for
from src.exceptions import DomainException
from src.models import MAX_PHOTO_BYTES, Device
from src.services import enrollment_service, payloads, processing
from src.services.managers import conn_mgr
from src.services.queries import photos as photo_queries
from src.services.queries import places as place_queries
from src.services.queries import routes as route_queries
from src.services.queries import shifts as shift_queries
from src.services.queries import tracking as tracking_queries
from src.timezone import utcnow


def today(device: Device) -> dict[str, Any]:
    """The phone's day. `access` carries the current Cloudflare Access service token (E7), so a
    rotated token reaches every phone before the old one is removed. `updates_address` is the
    LAN address the app updates from (plan T4.1, P-9), or None: then its own server address."""
    shift = shift_queries.open_shift_of(device.id)
    extra = {
        "access": enrollment_service.device_access(),
        "updates_address": settings.app_update_address or None,
    }
    return extra | payloads.today_payload(
        device,
        shift,
        photo_queries.photo_kinds(shift["id"]) if shift else [],
        route_queries.route_stops(shift["route_id"]) if shift else [],
        place_queries.phone_places(),
    )


async def start_shift(device: Device, started_at: datetime | None, auto: bool) -> dict[str, Any]:
    shift = await asyncio.to_thread(shift_queries.open_shift, device.id, started_at, auto)
    await conn_mgr.send({"type": "shift", "shift": payloads.without(shift, "summary")})
    return await asyncio.to_thread(today, device)


async def end_shift(device: Device, ended_at: datetime | None, auto: bool) -> dict[str, Any]:
    def work() -> dict[str, Any] | None:
        shift = shift_queries.open_shift_of(device.id)
        if shift is None:
            return None
        shift_queries.close_shift(shift["id"], ended_at, "auto" if auto else "manual")
        processing.process_shift(shift["id"])
        return shift_queries.get_shift(shift["id"])

    shift = await asyncio.to_thread(work)
    if shift:
        await conn_mgr.send({"type": "shift", "shift": shift})
    return await asyncio.to_thread(today, device)


async def ingest(device: Device, body: dict[str, Any]) -> dict[str, Any]:
    def work():
        stored = tracking_queries.store_batch(device.id, body)
        changed: list[dict[str, Any]] = []
        for shift_id in stored["counts"]["shifts"]:
            try:
                _, flags = processing.process_shift(shift_id)
            except LookupError:
                continue
            changed += flags
        return stored, changed

    stored, changed = await asyncio.to_thread(work)
    await conn_mgr.send(
        {
            "type": "position",
            "device_id": device.id,
            "point": stored["last_point"],
            "points": stored["points"],
            "heartbeat": stored["last_heartbeat"],
        }
    )
    for f in changed:
        await conn_mgr.send({"type": "flag", "flag": f})
    return stored["counts"]


async def upload_photo(
    device: Device,
    data: bytes,
    *,
    client_id: str,
    kind: str,
    t: datetime,
    value: str | None,
    lat: float | None,
    lng: float | None,
) -> dict[str, Any]:
    existing = await asyncio.to_thread(photo_queries.photo_id_for_client, client_id)
    if existing is not None:
        return {"id": existing, "duplicate": True}
    shifts = await asyncio.to_thread(shift_queries.recent_shifts, device.id, limit=5)
    shift = shift_for(shifts, t, utcnow())
    if shift is None:
        raise DomainException(409, "no shift at that time", "no_shift_at_time")
    folder = os.path.join(settings.photo_dir, shift.day)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{shift.id}_{kind}_{uuid.uuid4().hex[:8]}.jpg")
    if len(data) > MAX_PHOTO_BYTES:
        raise DomainException(413, "photo too large", "photo_too_large")

    def store() -> int:
        with open(path, "wb") as fh:
            fh.write(data)
        photo_id = photo_queries.add_photo(
            client_id=client_id,
            device_id=device.id,
            shift_id=shift.id,
            kind=kind,
            value=value,
            t=t,
            lat=lat,
            lng=lng,
            path=path,
        )
        processing.process_shift(shift.id)
        return photo_id

    photo_id = await asyncio.to_thread(store)
    await conn_mgr.send({"type": "photo", "shift_id": shift.id, "kind": kind, "value": value})
    return {"id": photo_id}
