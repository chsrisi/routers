"""Phone data: points, heartbeats and events (ingest), and reading a shift's data back for the
detectors and the replay."""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from src.domain import detect
from src.domain.shifts import shift_for, wkt
from src.models import (
    Device,
    DeviceEvent,
    Heartbeat,
    Photo,
    Place,
    Point,
    RouteStop,
    Shift,
    row,
)
from src.services.queries.engine import get_db
from src.timezone import utcnow

HEARTBEAT_FIELDS = (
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


def store_batch(device_id: int, body: dict[str, Any]) -> dict[str, Any]:
    """Store a batch from the phone. Each item has a client_id (UUID), so a resent batch is a
    no-op. Points outside every shift are dropped (no tracking outside work). Returns the
    counts, the shifts touched, the device's last point and heartbeat, and the batch's points in
    time order (for the console's live trail)."""
    with get_db() as db:
        device = db.get(Device, device_id)
        if device is None:
            raise LookupError("device")
        now = utcnow()
        shifts = list(
            db.scalars(
                select(Shift)
                .where(Shift.device_id == device_id, Shift.started_at >= now - timedelta(days=3))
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
                    "device_id": device_id,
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
                    "device_id": device_id,
                    "shift_id": s.id if s else None,
                    "t": h["t"],
                    **{k: h.get(k) for k in HEARTBEAT_FIELDS},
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
                    "device_id": device_id,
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
            "counts": {
                "points": len(point_rows),
                "heartbeats": len(hb_rows),
                "events": len(ev_rows),
                "dropped_points": dropped,
                "shifts": sorted(touched),
            },
            "last_point": dict(device.last_point or {}),
            "last_heartbeat": dict(device.last_heartbeat or {}),
            "points": [
                {
                    "t": r["t"].isoformat(),  # ty: ignore[missing-union-attribute]
                    "lat": r["lat"],
                    "lng": r["lng"],
                    "accuracy": r["accuracy"],
                    "shift_id": r["shift_id"],
                }
                for r in sorted(point_rows, key=lambda r: r["t"])
            ],
        }


def load_shift_input(shift_id: int, now: datetime | None = None) -> detect.ShiftInput:
    """Everything the detectors need for one shift (domain/detect.py)."""
    with get_db() as db:
        shift = db.get(Shift, shift_id)
        if shift is None:
            raise LookupError("shift")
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
                select(RouteStop)
                .where(RouteStop.route_id == shift.route_id)
                .order_by(RouteStop.seq)
            ).all()
            if shift.route_id
            else []
        )
        kinds = set(db.scalars(select(Photo.kind).where(Photo.shift_id == shift.id)).all())
        return detect.ShiftInput(
            started_at=shift.started_at,
            ended_at=shift.ended_at,
            points=[detect.P(*r) for r in pts],
            heartbeats=[
                detect.HB(
                    h.t, h.battery, h.charging, h.gps_enabled, h.location_permission, h.received_at
                )
                for h in hbs
            ],
            events=[detect.Ev(e.t, e.kind, e.detail or {}) for e in evs],
            places=[
                detect.Area(
                    p.id, p.name, p.lat, p.lng, p.radius_m, p.kind, p.watched, p.max_dwell_min
                )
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


def events_of(shift_id: int) -> list[dict[str, Any]]:
    with get_db() as db:
        return [
            row(e)
            for e in db.scalars(
                select(DeviceEvent).where(DeviceEvent.shift_id == shift_id).order_by(DeviceEvent.t)
            )
        ]


def track(shift_id: int) -> dict[str, list[dict[str, Any]]]:
    """The replay's raw data: points and heartbeats in time order."""
    with get_db() as db:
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
