"""Console endpoints (admin token)."""

import asyncio
import os
from datetime import timedelta

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from src.auth import (
    DB,
    AdminUser,
    check_admin_password,
    decode_admin_token,
    issue_admin_token,
    new_device_key,
)
from src.models import (
    Device,
    DeviceEvent,
    Flag,
    Heartbeat,
    Photo,
    Place,
    Point,
    Route,
    RouteStop,
    Shift,
)
from src.schemas import (
    DeviceIn,
    DevicePatch,
    FlagPatch,
    LoginIn,
    PlaceIn,
    RouteIn,
    ShiftPatch,
    row,
)
from src.services import processing
from src.services.live import hub

router = APIRouter(prefix="/api", tags=["admin"])

STALE_AFTER = timedelta(minutes=5)


@router.post("/auth/login")
def login(body: LoginIn) -> dict:
    if not check_admin_password(body.username, body.password):
        raise HTTPException(401, "wrong username or password")
    return {"access_token": issue_admin_token(body.username), "username": body.username}


@router.get("/admin/me")
def me(user: AdminUser) -> dict:
    return {"username": user}


# --- overview / live -----------------------------------------------------------------------


@router.get("/admin/overview")
def overview(_: AdminUser, db: DB) -> dict:
    now = processing.utcnow()
    devices = []
    for d in db.scalars(select(Device).order_by(Device.id)):
        shift = db.scalar(select(Shift).where(Shift.device_id == d.id, Shift.ended_at.is_(None)))
        devices.append(
            row(d)
            | {
                "stale": d.last_seen_at is None or now - d.last_seen_at > STALE_AFTER,
                "open_shift": row(shift) if shift else None,
            }
        )
    open_flags = [
        row(f)
        for f in db.scalars(
            select(Flag).where(Flag.status == "open").order_by(Flag.t_start.desc()).limit(200)
        )
    ]
    return {"now": now, "devices": devices, "open_flags": open_flags}


@router.websocket("/admin/ws")
async def ws(websocket: WebSocket, token: str = Query()) -> None:
    try:
        decode_admin_token(token)
    except HTTPException:
        await websocket.close(code=4401)
        return
    await hub.connect(websocket)
    try:
        while True:
            await websocket.receive_text()  # keep-alive pings from the console
    except WebSocketDisconnect:
        hub.disconnect(websocket)


# --- devices ----------------------------------------------------------------------------------


@router.get("/admin/devices")
def devices(_: AdminUser, db: DB) -> list[dict]:
    return [row(d) for d in db.scalars(select(Device).order_by(Device.id))]


@router.post("/admin/devices")
def create_device(body: DeviceIn, _: AdminUser, db: DB) -> dict:
    d = Device(name=body.name, driver_name=body.driver_name, key_hash="-")
    db.add(d)
    db.flush()
    key, d.key_hash = new_device_key(d.id)
    db.commit()
    return row(d) | {"key": key}


@router.post("/admin/devices/{device_id}/rotate-key")
def rotate_key(device_id: int, _: AdminUser, db: DB) -> dict:
    d = db.get(Device, device_id) or _404()
    key, d.key_hash = new_device_key(d.id)
    db.commit()
    return row(d) | {"key": key}


@router.patch("/admin/devices/{device_id}")
def patch_device(device_id: int, body: DevicePatch, _: AdminUser, db: DB) -> dict:
    d = db.get(Device, device_id) or _404()
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(d, k, v)
    db.commit()
    return row(d)


# --- places -----------------------------------------------------------------------------------


@router.get("/admin/places")
def places(_: AdminUser, db: DB) -> list[dict]:
    return [row(p) for p in db.scalars(select(Place).order_by(Place.name))]


@router.post("/admin/places")
def create_place(body: PlaceIn, _: AdminUser, db: DB) -> dict:
    p = Place(**body.model_dump(), geom=processing.wkt(body.lat, body.lng))
    db.add(p)
    db.commit()
    return row(p)


@router.put("/admin/places/{place_id}")
def update_place(place_id: int, body: PlaceIn, _: AdminUser, db: DB) -> dict:
    p = db.get(Place, place_id) or _404()
    for k, v in body.model_dump().items():
        setattr(p, k, v)
    p.geom = processing.wkt(body.lat, body.lng)
    db.commit()
    return row(p)


@router.delete("/admin/places/{place_id}")
def delete_place(place_id: int, _: AdminUser, db: DB) -> dict:
    p = db.get(Place, place_id) or _404()
    db.delete(p)
    db.commit()
    return {"ok": True}


# --- routes -----------------------------------------------------------------------------------


def _route(db, r: Route) -> dict:
    stops = db.scalars(select(RouteStop).where(RouteStop.route_id == r.id).order_by(RouteStop.seq))
    return row(r) | {"stops": [row(s) for s in stops]}


@router.get("/admin/routes")
def routes(_: AdminUser, db: DB) -> list[dict]:
    return [_route(db, r) for r in db.scalars(select(Route).order_by(Route.name))]


def _set_stops(db, r: Route, body: RouteIn) -> None:
    for s in db.scalars(select(RouteStop).where(RouteStop.route_id == r.id)):
        db.delete(s)
    for i, s in enumerate(body.stops, start=1):
        db.add(RouteStop(route_id=r.id, seq=i, **s.model_dump()))


@router.post("/admin/routes")
def create_route(body: RouteIn, _: AdminUser, db: DB) -> dict:
    r = Route(name=body.name)
    db.add(r)
    db.flush()
    _set_stops(db, r, body)
    db.commit()
    return _route(db, r)


@router.put("/admin/routes/{route_id}")
def update_route(route_id: int, body: RouteIn, _: AdminUser, db: DB) -> dict:
    r = db.get(Route, route_id) or _404()
    r.name = body.name
    _set_stops(db, r, body)
    db.commit()
    return _route(db, r)


@router.delete("/admin/routes/{route_id}")
def delete_route(route_id: int, _: AdminUser, db: DB) -> dict:
    r = db.get(Route, route_id) or _404()
    db.delete(r)
    db.commit()
    return {"ok": True}


# --- shifts -----------------------------------------------------------------------------------


@router.get("/admin/shifts")
def shifts(
    _: AdminUser,
    db: DB,
    day_from: str | None = None,
    day_to: str | None = None,
    limit: int = Query(100, le=500),
) -> list[dict]:
    q = select(Shift).order_by(Shift.started_at.desc()).limit(limit)
    if day_from:
        q = q.where(Shift.day >= day_from)
    if day_to:
        q = q.where(Shift.day <= day_to)
    out = []
    counts = dict(
        db.execute(
            select(Flag.shift_id, func.count()).where(Flag.status == "open").group_by(Flag.shift_id)
        ).all()
    )
    names = {d.id: d.name for d in db.scalars(select(Device))}
    for s in db.scalars(q):
        out.append(
            row(s) | {"open_flags": counts.get(s.id, 0), "device_name": names.get(s.device_id)}
        )
    return out


@router.get("/admin/shifts/{shift_id}")
async def shift_detail(shift_id: int, _: AdminUser, db: DB) -> dict:
    def work():
        s = db.get(Shift, shift_id) or _404()
        result, _changed = processing.process_shift(db, s)
        flags = db.scalars(select(Flag).where(Flag.shift_id == s.id).order_by(Flag.t_start))
        photos = db.scalars(select(Photo).where(Photo.shift_id == s.id).order_by(Photo.t))
        events = db.scalars(
            select(DeviceEvent).where(DeviceEvent.shift_id == s.id).order_by(DeviceEvent.t)
        )
        r = db.get(Route, s.route_id) if s.route_id else None
        route = _route(db, r) if r else None
        device = db.get(Device, s.device_id)
        return (
            {"shift": row(s), "device": row(device) if device else None, "route": route}
            | processing.result_json(result)
            | {
                "flags": [row(f) for f in flags],
                "photos": [row(p, "path") for p in photos],
                "events": [row(e) for e in events],
            }
        )

    return await asyncio.to_thread(work)


@router.get("/admin/shifts/{shift_id}/track")
def shift_track(shift_id: int, _: AdminUser, db: DB) -> dict:
    pts = db.execute(
        select(Point.t, Point.lat, Point.lng, Point.accuracy, Point.speed, Point.is_mock)
        .where(Point.shift_id == shift_id)
        .order_by(Point.t)
    ).all()
    hbs = db.execute(
        select(
            Heartbeat.t,
            Heartbeat.battery,
            Heartbeat.charging,
            Heartbeat.gps_enabled,
            Heartbeat.network,
            Heartbeat.location_permission,
            Heartbeat.received_at,
        )
        .where(Heartbeat.shift_id == shift_id)
        .order_by(Heartbeat.t)
    ).all()
    return {
        "points": [r._asdict() for r in pts],
        "heartbeats": [r._asdict() for r in hbs],
    }


@router.patch("/admin/shifts/{shift_id}")
def patch_shift(shift_id: int, body: ShiftPatch, _: AdminUser, db: DB) -> dict:
    s = db.get(Shift, shift_id) or _404()
    if body.clear_route:
        s.route_id = None
    elif body.route_id is not None:
        db.get(Route, body.route_id) or _404()
        s.route_id = body.route_id
    for k in ("driver_name", "start_odo_km", "end_odo_km"):
        v = getattr(body, k)
        if v is not None:
            setattr(s, k, v)
    db.commit()
    processing.process_shift(db, s)
    return row(s)


@router.post("/admin/shifts/{shift_id}/end")
def end_shift(shift_id: int, _: AdminUser, db: DB) -> dict:
    s = db.get(Shift, shift_id) or _404()
    processing.close_shift(db, s, None, "server")
    processing.process_shift(db, s)
    return row(s)


# --- flags ------------------------------------------------------------------------------------


@router.get("/admin/flags")
def flags(
    _: AdminUser,
    db: DB,
    status: str | None = "open",
    shift_id: int | None = None,
    limit: int = Query(200, le=1000),
) -> list[dict]:
    q = select(Flag).order_by(Flag.t_start.desc()).limit(limit)
    if status:
        q = q.where(Flag.status == status)
    if shift_id:
        q = q.where(Flag.shift_id == shift_id)
    return [row(f) for f in db.scalars(q)]


@router.patch("/admin/flags/{flag_id}")
async def review_flag(flag_id: int, body: FlagPatch, _: AdminUser, db: DB) -> dict:
    def work():
        f = db.get(Flag, flag_id) or _404()
        f.status, f.review_note = body.status, body.review_note
        f.reviewed_at = processing.utcnow()
        db.commit()
        return row(f)

    f = await asyncio.to_thread(work)
    await hub.send({"type": "flag", "flag": f})
    return f


# --- photos -----------------------------------------------------------------------------------


@router.get("/admin/photos/{photo_id}")
def photo(photo_id: int, _: AdminUser, db: DB) -> FileResponse:
    p = db.get(Photo, photo_id) or _404()
    if not os.path.exists(p.path):
        _404()
    return FileResponse(p.path, media_type="image/jpeg")


def _404():
    raise HTTPException(404, "not found")
