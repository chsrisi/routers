"""Endpoints for the phone (device key auth)."""

import asyncio
import os
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from sqlalchemy import select

from src.auth import DB, CurrentDevice
from src.config import settings
from src.db import SessionLocal
from src.models import Photo, Place, RouteStop, Shift
from src.schemas import IngestIn, ShiftEndIn, ShiftStartIn, row
from src.services import processing
from src.services.live import hub

router = APIRouter(prefix="/api/device", tags=["device"])


def _today(db, device) -> dict:
    shift = db.scalar(select(Shift).where(Shift.device_id == device.id, Shift.ended_at.is_(None)))
    stops = []
    if shift and shift.route_id:
        stops = [
            row(s)
            for s in db.scalars(
                select(RouteStop)
                .where(RouteStop.route_id == shift.route_id)
                .order_by(RouteStop.seq)
            )
        ]
    photos = (
        sorted(set(db.scalars(select(Photo.kind).where(Photo.shift_id == shift.id))))
        if shift
        else []
    )
    return {
        "device": {"id": device.id, "name": device.name, "driver_name": device.driver_name},
        "ops": {
            "tz": settings.tz.key,
            "start": settings.ops_start.strftime("%H:%M"),
            "end": settings.ops_end.strftime("%H:%M"),
        },
        "shift": row(shift, "summary") if shift else None,
        "photos": photos,
        "route_stops": stops,
        "places": [
            {"id": p.id, "name": p.name, "lat": p.lat, "lng": p.lng, "radius_m": p.radius_m}
            for p in db.scalars(select(Place))
        ],
    }


@router.get("/today")
def today(device: CurrentDevice, db: DB) -> dict:
    return _today(db, device)


@router.post("/shift/start")
async def shift_start(body: ShiftStartIn, device: CurrentDevice, db: DB) -> dict:
    shift = await asyncio.to_thread(processing.open_shift, db, device, body.started_at, body.auto)
    await hub.send({"type": "shift", "shift": row(shift, "summary")})
    return await asyncio.to_thread(_today, db, device)


@router.post("/shift/end")
async def shift_end(body: ShiftEndIn, device: CurrentDevice, db: DB) -> dict:
    def work():
        shift = db.scalar(
            select(Shift).where(Shift.device_id == device.id, Shift.ended_at.is_(None))
        )
        if shift is None:
            return None
        processing.close_shift(db, shift, body.ended_at, "auto" if body.auto else "manual")
        processing.process_shift(db, shift)
        return shift

    shift = await asyncio.to_thread(work)
    if shift:
        await hub.send({"type": "shift", "shift": row(shift)})
    return await asyncio.to_thread(_today, db, device)


@router.post("/ingest")
async def ingest(body: IngestIn, device: CurrentDevice) -> dict:
    def work():
        with SessionLocal() as db:
            dev = db.merge(device)
            res = processing.ingest(db, dev, body.model_dump())
            changed = []
            for sid in res["shifts"]:
                shift = db.get(Shift, sid)
                if shift is not None:
                    _, flags = processing.process_shift(db, shift)
                    changed += [row(f) for f in flags]
            return res, changed, dict(dev.last_point or {}), dict(dev.last_heartbeat or {})

    res, changed, last_point, last_hb = await asyncio.to_thread(work)
    await hub.send(
        {
            "type": "position",
            "device_id": device.id,
            "point": last_point,
            "heartbeat": last_hb,
        }
    )
    for f in changed:
        await hub.send({"type": "flag", "flag": f})
    return res


@router.post("/photos")
async def upload_photo(
    device: CurrentDevice,
    db: DB,
    file: Annotated[UploadFile, File()],
    client_id: Annotated[str, Form()],
    kind: Annotated[str, Form(pattern="^(start_odo|start_fuel|end_odo|end_fuel|proof)$")],
    t: Annotated[datetime, Form()],
    value: Annotated[str | None, Form()] = None,
    lat: Annotated[float | None, Form()] = None,
    lng: Annotated[float | None, Form()] = None,
) -> dict:
    existing = db.scalar(select(Photo).where(Photo.client_id == client_id))
    if existing:
        return {"id": existing.id, "duplicate": True}
    now = processing.utcnow()
    shifts = list(
        db.scalars(
            select(Shift)
            .where(Shift.device_id == device.id)
            .order_by(Shift.started_at.desc())
            .limit(5)
        )
    )
    shift = processing.shift_for(shifts, t, now)
    if shift is None:
        raise HTTPException(409, "no shift at that time")
    folder = os.path.join(settings.photo_dir, shift.day)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{shift.id}_{kind}_{uuid.uuid4().hex[:8]}.jpg")
    data = await file.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(413, "photo too large")
    with open(path, "wb") as fh:
        fh.write(data)
    photo = Photo(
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
    db.add(photo)
    processing.apply_photo(shift, kind, value)
    db.commit()
    processing.process_shift(db, shift)
    await hub.send({"type": "photo", "shift_id": shift.id, "kind": kind, "value": value})
    return {"id": photo.id}
