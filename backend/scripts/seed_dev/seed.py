"""Play a made-up day of the van through the API, for demos and console checks (the mock the
maintainer reviews, CLAUDE.md). Run against a local backend only:

    uv run python -m scripts.seed_dev --base http://localhost:8000 --password <admin password>

Creates (once) a demo phone, three places (depot warehouse, operations, far warehouse, the
last two watched), a route, then sends a shift that started 3 hours ago: a long stay at the
depot, a 25-minute unexplained stop on the way, 12 minutes with the app not running, a GPS-off
spell and a start odometer photo. Uses fake coordinates: replace the places with real ones in
the console."""

import argparse
import math
import uuid
from datetime import UTC, datetime, timedelta

from urllib.parse import urlparse

import httpx

DEPOT = (-6.2000, 106.8000)
OPS = (-6.2105, 106.8160)  # ~15 min drive
FAR = (-6.5900, 106.7900)  # ~2 h away
ODD = (-6.2060, 106.8350)  # nowhere known


# Order-checker's production server is on this LAN and routers will share it (Q12): never seed
# it. Extend this set if the production address changes.
PRODUCTION_HOSTS = {"192.168.1.50"}


def refuse_production(base: str) -> None:
    host = urlparse(base).hostname or ""
    if host in PRODUCTION_HOSTS:
        raise SystemExit(f"refusing to seed {host}: that is the production server")


def cid() -> str:
    return str(uuid.uuid4())


def lerp(a, b, f):
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--username", default="admin")
    ap.add_argument("--password", default="admin")
    args = ap.parse_args()
    refuse_production(args.base)
    c = httpx.Client(base_url=args.base, timeout=30)
    tok = c.post("/api/auth/login", json={"username": args.username, "password": args.password})
    tok.raise_for_status()
    h = {"Authorization": f"Bearer {tok.json()['access_token']}"}

    if not c.get("/api/admin/places", headers=h).json():
        for name, kind, pos, watched, dwell in [
            ("Depot warehouse", "depot", DEPOT, True, 30),
            ("Operations", "operations", OPS, False, None),
            ("Far warehouse", "warehouse", FAR, True, 45),
        ]:
            c.post(
                "/api/admin/places",
                headers=h,
                json={
                    "name": name,
                    "kind": kind,
                    "lat": pos[0],
                    "lng": pos[1],
                    "radius_m": 120,
                    "watched": watched,
                    "max_dwell_min": dwell,
                },
            ).raise_for_status()
    routes = c.get("/api/admin/routes", headers=h).json()
    route = (
        routes[0]
        if routes
        else c.post(
            "/api/admin/routes",
            headers=h,
            json={
                "name": "Daily: depot → ops",
                "stops": [
                    {
                        "place_id": None,
                        "name": "Depot warehouse",
                        "lat": DEPOT[0],
                        "lng": DEPOT[1],
                        "radius_m": 120,
                    },
                    {
                        "place_id": None,
                        "name": "Operations",
                        "lat": OPS[0],
                        "lng": OPS[1],
                        "radius_m": 120,
                    },
                ],
            },
        ).json()
    )
    dev = c.post(
        "/api/admin/devices", headers=h, json={"name": "Demo phone", "driver_name": "Demo driver"}
    ).json()
    d = {"Authorization": f"Bearer {dev['key']}"}

    start = datetime.now(UTC).replace(microsecond=0) - timedelta(hours=3)
    shift = c.post(
        "/api/device/shift/start", headers=d, json={"started_at": start.isoformat(), "auto": True}
    ).json()["shift"]
    c.patch(f"/api/admin/shifts/{shift['id']}", headers=h, json={"route_id": route["id"]})

    # minute -> position plan
    def where(m: float):
        if m < 40:
            return DEPOT  # long stay at the depot (watched, max 30)
        if m < 50:
            return lerp(DEPOT, ODD, (m - 40) / 10)
        if m < 75:
            return ODD  # unexplained stop
        if m < 85:
            return lerp(ODD, OPS, (m - 75) / 10)
        return OPS

    pts, hbs, evs = [], [], []
    for s in range(0, 180 * 60, 20):
        m = s / 60
        t = start + timedelta(seconds=s)
        app_dead = 100 <= m < 112
        gps_off = 130 <= m < 136
        if app_dead:
            continue
        if s % 60 == 0:
            hbs.append(
                {
                    "client_id": cid(),
                    "t": t.isoformat(),
                    "battery": max(5, 90 - int(m / 3)),
                    "charging": False,
                    "gps_enabled": not gps_off,
                    "location_permission": "always",
                    "network": "mobile",
                    "app_version": "0.1.0",
                    "pending": 0,
                }
            )
        if gps_off:
            continue
        lat, lng = where(m)
        jitter = 0.00003 * math.sin(s)
        pts.append(
            {
                "client_id": cid(),
                "t": t.isoformat(),
                "lat": lat + jitter,
                "lng": lng - jitter,
                "accuracy": 8,
                "speed": 0.0 if where(m) in (DEPOT, ODD, OPS) else 8.0,
            }
        )
    evs.append(
        {
            "client_id": cid(),
            "t": (start + timedelta(minutes=112)).isoformat(),
            "kind": "service_start",
            "detail": {"reason": "watchdog"},
        }
    )
    for i in range(0, len(pts), 400):
        c.post(
            "/api/device/ingest",
            headers=d,
            json={"points": pts[i : i + 400], "heartbeats": [], "events": []},
        ).raise_for_status()
    c.post(
        "/api/device/ingest", headers=d, json={"points": [], "heartbeats": hbs, "events": evs}
    ).raise_for_status()
    c.post(
        "/api/device/photos",
        headers=d,
        files={"file": ("odo.jpg", _jpeg(), "image/jpeg")},
        data={
            "client_id": cid(),
            "kind": "start_odo",
            "value": "48211",
            "t": (start + timedelta(minutes=2)).isoformat(),
            "lat": str(DEPOT[0]),
            "lng": str(DEPOT[1]),
        },
    ).raise_for_status()
    print(
        f"shift #{shift['id']}: {len(pts)} points, {len(hbs)} heartbeats; device key {dev['key']}"
    )


def _jpeg() -> bytes:
    # 1x1 grey JPEG
    return bytes.fromhex(
        "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c140d0c0b0b0c"
        "1912130f141d1a1f1e1d1a1c1c20242e2720222c231c1c2837292c30313434341f27393d38323c2e333432ffc0000b"
        "080001000101011100ffc4001f0000010501010101010100000000000000000102030405060708090a0bffc400b5100"
        "002010303020403050504040000017d01020300041105122131410613516107227114328191a1082342b1c11552d1f0"
        "2433627282090a161718191a25262728292a3435363738393a434445464748494a535455565758595a636465666768"
        "696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3"
        "c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9faffda0008010100003f00fb"
        "d3ffd9"
    )


if __name__ == "__main__":
    main()
