"""Drive a made-up delivery run in real time, for watching the console's live map.

    uv run python -m scripts.simulate_delivery --base http://127.0.0.1:8000 --password <admin password>

It behaves like the phone: it opens a shift, then sends a GPS fix every few seconds in batches
(`/api/device/ingest`) with a heartbeat every minute, while the "van" drives to a few random
drop-offs, waits at each one, and drives on. Coordinates are random around `--start` (default:
near the console map's default centre) and tied to nothing: no places, no routes.

- Real-time waits: a fix every `--fix-every` seconds of wall clock; `--speedup 10` compresses the
  waits (the van then looks ten times faster).
- Device: `--key rt_<id>.<secret>` to use an existing phone key; otherwise it logs in as the admin
  and uses the device named "Simulated phone" (its key is rotated) or adds it.
- Ctrl-C stops it; the shift stays open unless `--end-shift`.

Local backends only: it refuses the production server (`scripts.seed_dev.seed.PRODUCTION_HOSTS`).
Points outside an open shift are dropped by the server, so run it before OPS_END (21:00 local).
"""

from __future__ import annotations

import argparse
import math
import random
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from scripts.seed_dev.seed import refuse_production

DEVICE_NAME = "Simulated phone"
DEFAULT_START = (-6.2, 106.82)  # the console map's default centre (MapView.vue)
METRES_PER_DEGREE = 111_320.0


@dataclass(frozen=True)
class Fix:
    """One GPS fix of the plan: `offset_s` seconds after the start."""

    offset_s: float
    lat: float
    lng: float
    speed: float  # m/s
    bearing: float  # degrees, 0 = north
    stop: int | None  # the drop-off being served (1-based), None while driving


def move(lat: float, lng: float, metres: float, bearing: float) -> tuple[float, float]:
    """The position `metres` away from (lat, lng) in direction `bearing` (flat earth: fine for
    a few kilometres)."""
    rad = math.radians(bearing)
    dlat = metres * math.cos(rad) / METRES_PER_DEGREE
    dlng = metres * math.sin(rad) / (METRES_PER_DEGREE * math.cos(math.radians(lat)))
    return lat + dlat, lng + dlng


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    dy = (b[0] - a[0]) * METRES_PER_DEGREE
    dx = (b[1] - a[1]) * METRES_PER_DEGREE * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dx, dy)


def bearing_to(a: tuple[float, float], b: tuple[float, float]) -> float:
    dy = b[0] - a[0]
    dx = (b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.degrees(math.atan2(dx, dy)) % 360


def plan(
    rng: random.Random,
    start: tuple[float, float],
    stops: int = 4,
    speed_kmh: float = 30.0,
    dwell_s: float = 90.0,
    fix_every_s: float = 5.0,
    leg_m: tuple[float, float] = (600.0, 2500.0),
) -> Iterator[Fix]:
    """A delivery run as GPS fixes: drive to `stops` random drop-offs `leg_m` apart, wait about
    `dwell_s` at each (± 30 %, the fixes jitter a few metres), drive on. Speed and heading wobble
    like traffic."""
    t = 0.0
    pos = start
    cruise = speed_kmh / 3.6
    for n in range(1, stops + 1):
        target = move(*pos, rng.uniform(*leg_m), rng.uniform(0, 360))
        while (left := distance_m(pos, target)) > 0:
            speed = max(1.0, cruise * rng.uniform(0.5, 1.3))
            step = speed * fix_every_s
            heading = bearing_to(pos, target)
            if step >= left:
                pos, step = target, left
            else:
                heading = (heading + rng.uniform(-15, 15)) % 360
                pos = move(*pos, step, heading)
            t += fix_every_s
            yield Fix(t, pos[0], pos[1], step / fix_every_s, heading, None)
        stay = dwell_s * rng.uniform(0.7, 1.3)
        waited = 0.0
        while waited < stay:
            t += fix_every_s
            waited += fix_every_s
            lat, lng = move(*target, rng.uniform(0, 4), rng.uniform(0, 360))
            yield Fix(t, lat, lng, 0.0, 0.0, n)
        pos = target


def _cid() -> str:
    return str(uuid.uuid4())


def _now() -> str:
    return datetime.now(UTC).isoformat()


def device_key(c: httpx.Client, username: str, password: str) -> str:
    """The key of the device named DEVICE_NAME (rotated, as keys are shown once), or of a new one."""
    tok = c.post("/api/auth/login", json={"username": username, "password": password})
    tok.raise_for_status()
    h = {"Authorization": f"Bearer {tok.json()['access_token']}"}
    devices = c.get("/api/admin/devices", headers=h).json()
    mine = next((d for d in devices if d["name"] == DEVICE_NAME), None)
    if mine is None:
        r = c.post(
            "/api/admin/devices",
            headers=h,
            json={"name": DEVICE_NAME, "driver_name": "Simulated driver"},
        )
    else:
        if not mine["active"]:
            c.patch(f"/api/admin/devices/{mine['id']}", headers=h, json={"active": True})
        r = c.post(f"/api/admin/devices/{mine['id']}/rotate-key", headers=h)
    r.raise_for_status()
    return r.json()["key"]


def run(
    c: httpx.Client,
    key: str,
    fixes: Iterator[Fix],
    *,
    upload_every_s: float = 10.0,
    speedup: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    say: Callable[[str], None] = lambda m: print(m, flush=True),
) -> dict[str, int]:
    """Send the fixes as the phone would: a batch every `upload_every_s`, a heartbeat every
    simulated minute, each fix stamped with the wall-clock time it was "taken"."""
    d = {"Authorization": f"Bearer {key}"}
    today = c.post("/api/device/shift/start", headers=d, json={"auto": False})
    today.raise_for_status()
    shift = today.json()["shift"]
    say(f"shift #{shift['id']} open; driving (Ctrl-C to stop)")
    sent = {"points": 0, "heartbeats": 0, "dropped": 0}
    points: list[dict] = []
    beats: list[dict] = [_heartbeat(100)]
    events: list[dict] = [
        {"client_id": _cid(), "t": _now(), "kind": "service_start", "detail": {"sim": True}}
    ]
    began = clock()
    last_upload = began
    next_beat = 60.0
    stop_seen: int | None = None

    def flush() -> None:
        nonlocal points, beats, events, last_upload
        if not (points or beats or events):
            return
        r = c.post(
            "/api/device/ingest",
            headers=d,
            json={"points": points, "heartbeats": beats, "events": events},
        )
        r.raise_for_status()
        res = r.json()
        sent["points"] += res["points"]
        sent["heartbeats"] += res["heartbeats"]
        if res["dropped_points"]:
            sent["dropped"] += res["dropped_points"]
            say(
                f"  {res['dropped_points']} points dropped: no open shift (past OPS_END, or "
                "ended in the console?); reopening it"
            )
            c.post("/api/device/shift/start", headers=d, json={"auto": False})
        points, beats, events = [], [], []
        last_upload = clock()

    try:
        for fix in fixes:
            due = began + fix.offset_s / speedup
            if (wait := due - clock()) > 0:
                sleep(wait)
            points.append(
                {
                    "client_id": _cid(),
                    "t": _now(),
                    "lat": round(fix.lat, 7),
                    "lng": round(fix.lng, 7),
                    "accuracy": 6.0,
                    "speed": round(fix.speed, 2),
                    "bearing": round(fix.bearing, 1),
                    "provider": "gps",
                    "is_mock": False,
                }
            )
            if fix.stop != stop_seen:
                if fix.stop is not None:
                    say(f"  at drop-off {fix.stop} ({fix.lat:.5f}, {fix.lng:.5f})")
                stop_seen = fix.stop
            if fix.offset_s >= next_beat:
                beats.append(_heartbeat(max(5, 100 - int(fix.offset_s // 300))))
                next_beat += 60.0
            if clock() - last_upload >= upload_every_s / speedup:
                flush()
        flush()
        say("run finished")
    except KeyboardInterrupt:
        flush()
        say("stopped")
    return sent


def _heartbeat(battery: int) -> dict:
    return {
        "client_id": _cid(),
        "t": _now(),
        "battery": battery,
        "charging": False,
        "gps_enabled": True,
        "location_permission": "always",
        "network": "mobile",
        "airplane": False,
        "app_version": "simulator",
        "pending": 0,
    }


def _latlng(text: str) -> tuple[float, float]:
    lat, lng = (float(v) for v in text.split(","))
    return lat, lng


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--username", default="admin")
    ap.add_argument("--password", help="admin password (not needed with --key)")
    ap.add_argument("--key", help="an existing device key rt_<id>.<secret>")
    ap.add_argument("--start", type=_latlng, help="lat,lng to start near (default: map centre)")
    ap.add_argument("--stops", type=int, default=4, help="drop-offs (default 4)")
    ap.add_argument("--speed-kmh", type=float, default=30.0, help="cruising speed (default 30)")
    ap.add_argument("--dwell", type=float, default=90.0, help="seconds at a drop-off (default 90)")
    ap.add_argument("--fix-every", type=float, default=5.0, help="seconds between fixes (5)")
    ap.add_argument("--upload-every", type=float, default=10.0, help="seconds between batches")
    ap.add_argument("--speedup", type=float, default=1.0, help="compress the waits (default 1)")
    ap.add_argument("--seed", type=int, help="repeat a run")
    ap.add_argument("--end-shift", action="store_true", help="end the shift when done")
    args = ap.parse_args()
    if not args.key and not args.password:
        ap.error("give --password (admin) or --key (device)")
    refuse_production(args.base)

    rng = random.Random(args.seed)
    start = args.start or move(*DEFAULT_START, rng.uniform(0, 1500), rng.uniform(0, 360))
    with httpx.Client(base_url=args.base, timeout=30) as c:
        key = args.key or device_key(c, args.username, args.password)
        if not args.key:
            print(f"device {DEVICE_NAME!r}, key {key}", flush=True)
        fixes = plan(rng, start, args.stops, args.speed_kmh, args.dwell, args.fix_every)
        sent = run(c, key, fixes, upload_every_s=args.upload_every, speedup=args.speedup)
        if args.end_shift:
            c.post(
                "/api/device/shift/end", headers={"Authorization": f"Bearer {key}"}, json={}
            ).raise_for_status()
            print("shift ended")
    print(f"sent {sent['points']} points, {sent['heartbeats']} heartbeats")


if __name__ == "__main__":
    main()
