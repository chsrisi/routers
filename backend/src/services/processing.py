"""Database side of the shift logic: open/close shifts, ingest phone data, run the detectors
and upsert flags. Sync code (call it through asyncio.to_thread from async routes)."""

from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from src.config import settings
from src.models import (
    Device,
    DeviceEvent,
    Flag,
    Heartbeat,
    Photo,
    Place,
    Point,
    RouteStop,
    Shift,
)
from src.services import detect

SHIFT_SLACK = timedelta(minutes=5)


def utcnow() -> datetime:
    return datetime.now(UTC)


def local_day(t: datetime) -> str:
    return t.astimezone(settings.tz).date().isoformat()


def ops_end_for(shift: Shift) -> datetime:
    day = datetime.fromisoformat(shift.day).date()
    return datetime.combine(day, settings.ops_end, settings.tz)


def wkt(lat: float, lng: float) -> str:
    return f"SRID=4326;POINT({lng} {lat})"


# --- shifts -----------------------------------------------------------------------------------


def open_shift(db: Session, device: Device, started_at: datetime | None, auto: bool) -> Shift:
    """Idempotent: the device's open shift if there is one, else a new one."""
    current = db.scalar(select(Shift).where(Shift.device_id == device.id, Shift.ended_at.is_(None)))
    if current is not None:
        return current
    now = utcnow()
    start = min(started_at or now, now)
    shift = Shift(
        device_id=device.id,
        driver_name=device.driver_name,
        day=local_day(start),
        started_at=start,
        started_by="auto" if auto else "manual",
    )
    db.add(shift)
    db.commit()
    return shift


def close_shift(db: Session, shift: Shift, ended_at: datetime | None, by: str) -> Shift:
    if shift.ended_at is None:
        shift.ended_at = min(ended_at or utcnow(), utcnow())
        shift.ended_by = by
        db.commit()
    return shift


def shift_for(shifts: list[Shift], t: datetime, now: datetime) -> Shift | None:
    for s in shifts:
        end = s.ended_at or now
        if s.started_at - SHIFT_SLACK <= t <= end + SHIFT_SLACK:
            return s
    return None


# --- ingest -----------------------------------------------------------------------------------


def ingest(db: Session, device: Device, body: dict[str, Any]) -> dict[str, Any]:
    """Store a batch from the phone. Each item has a client_id (UUID), so a resent batch is a
    no-op. Points outside every shift are dropped (no tracking outside work)."""
    now = utcnow()
    shifts = list(
        db.scalars(
            select(Shift)
            .where(Shift.device_id == device.id, Shift.started_at >= now - timedelta(days=3))
            .order_by(Shift.started_at.desc())
        )
    )
    touched: set[int] = set()
    dropped = 0

    point_rows = []
    for p in body.get("points", []):
        s = shift_for(shifts, p["t"], now)
        if s is None:
            dropped += 1
            continue
        touched.add(s.id)
        point_rows.append(
            {
                "client_id": p["client_id"],
                "device_id": device.id,
                "shift_id": s.id,
                "t": p["t"],
                "lat": p["lat"],
                "lng": p["lng"],
                "accuracy": p.get("accuracy"),
                "speed": p.get("speed"),
                "bearing": p.get("bearing"),
                "altitude": p.get("altitude"),
                "provider": p.get("provider"),
                "is_mock": bool(p.get("is_mock")),
                "geom": wkt(p["lat"], p["lng"]),
            }
        )
    if point_rows:
        db.execute(insert(Point).values(point_rows).on_conflict_do_nothing())

    hb_rows = []
    for h in body.get("heartbeats", []):
        s = shift_for(shifts, h["t"], now)
        if s:
            touched.add(s.id)
        hb_rows.append(
            {
                "client_id": h["client_id"],
                "device_id": device.id,
                "shift_id": s.id if s else None,
                "t": h["t"],
                **{
                    k: h.get(k)
                    for k in (
                        "battery",
                        "charging",
                        "gps_enabled",
                        "location_permission",
                        "network",
                        "airplane",
                        "uptime_s",
                        "app_version",
                        "pending",
                        "last_fix_age_s",
                    )
                },
            }
        )
    if hb_rows:
        db.execute(insert(Heartbeat).values(hb_rows).on_conflict_do_nothing())

    ev_rows = []
    for e in body.get("events", []):
        s = shift_for(shifts, e["t"], now)
        if s:
            touched.add(s.id)
        ev_rows.append(
            {
                "client_id": e["client_id"],
                "device_id": device.id,
                "shift_id": s.id if s else None,
                "t": e["t"],
                "kind": e["kind"],
                "detail": e.get("detail") or {},
            }
        )
    if ev_rows:
        db.execute(insert(DeviceEvent).values(ev_rows).on_conflict_do_nothing())

    device.last_seen_at = now
    if body.get("heartbeats"):
        last = max(body["heartbeats"], key=lambda h: h["t"])
        device.last_heartbeat = {k: v for k, v in last.items() if k != "client_id"} | {
            "t": last["t"].isoformat()
        }
    if point_rows:
        last = max(point_rows, key=lambda p: p["t"])
        device.last_point = {
            "t": str(last["t"].isoformat()),  # ty: ignore[missing-union-attribute]
            "lat": last["lat"],
            "lng": last["lng"],
            "accuracy": last["accuracy"],
            "speed": last["speed"],
            "shift_id": last["shift_id"],
        }
    db.commit()
    return {
        "points": len(point_rows),
        "heartbeats": len(hb_rows),
        "events": len(ev_rows),
        "dropped_points": dropped,
        "shifts": sorted(touched),
    }


def apply_photo(shift: Shift, kind: str, value: str | None) -> None:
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


# --- analysis ---------------------------------------------------------------------------------


def load_input(db: Session, shift: Shift, now: datetime | None = None) -> detect.ShiftInput:
    pts = db.execute(
        select(
            Point.t,
            Point.lat,
            Point.lng,
            Point.accuracy,
            Point.speed,
            Point.is_mock,
            Point.received_at,
        )
        .where(Point.shift_id == shift.id)
        .order_by(Point.t)
    ).all()
    hbs = db.scalars(
        select(Heartbeat).where(Heartbeat.shift_id == shift.id).order_by(Heartbeat.t)
    ).all()
    evs = db.scalars(
        select(DeviceEvent).where(DeviceEvent.shift_id == shift.id).order_by(DeviceEvent.t)
    ).all()
    places = db.scalars(select(Place)).all()
    stops = (
        db.scalars(
            select(RouteStop).where(RouteStop.route_id == shift.route_id).order_by(RouteStop.seq)
        ).all()
        if shift.route_id
        else []
    )
    kinds = set(db.scalars(select(Photo.kind).where(Photo.shift_id == shift.id)).all())
    return detect.ShiftInput(
        started_at=shift.started_at,
        ended_at=shift.ended_at,
        points=[detect.P(*row) for row in pts],
        heartbeats=[
            detect.HB(
                h.t, h.battery, h.charging, h.gps_enabled, h.location_permission, h.received_at
            )
            for h in hbs
        ],
        events=[detect.Ev(e.t, e.kind, e.detail or {}) for e in evs],
        places=[
            detect.Area(p.id, p.name, p.lat, p.lng, p.radius_m, p.kind, p.watched, p.max_dwell_min)
            for p in places
        ],
        checkpoints=[
            detect.Area(s.id, s.name, s.lat, s.lng, s.radius_m, "checkpoint", seq=s.seq)
            for s in stops
        ],
        photo_kinds=kinds,
        start_odo_km=shift.start_odo_km,
        end_odo_km=shift.end_odo_km,
        now=now or utcnow(),
    )


def process_shift(db: Session, shift: Shift) -> tuple[detect.ShiftResult, list[Flag]]:
    """Recompute everything for a shift; returns the result and the flags that are new or
    changed severity (for live alerts)."""
    result = detect.analyse(load_input(db, shift))
    existing = {f.key: f for f in db.scalars(select(Flag).where(Flag.shift_id == shift.id))}
    changed: list[Flag] = []
    for out in result.flags:
        f = existing.get(out.key)
        if f is None:
            f = Flag(shift_id=shift.id, key=out.key, status="open")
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
    return result, changed


def result_json(result: detect.ShiftResult) -> dict[str, Any]:
    def stop(s: detect.Stop) -> dict[str, Any]:
        d = asdict(s)
        d["minutes"] = int(s.duration.total_seconds() // 60)
        return d

    return {
        "stops": [stop(s) for s in result.stops],
        "visits": [
            {
                "area": v.area.name,
                "area_id": v.area.id,
                "checkpoint": v.area.seq is not None,
                "watched": v.area.watched,
                "enter": v.enter,
                "exit": v.exit,
                "inside_now": v.inside_now,
                "minutes": int(v.duration.total_seconds() // 60),
            }
            for v in result.visits
        ],
        "checkpoints": result.checkpoints,
        "summary": result.summary,
    }
