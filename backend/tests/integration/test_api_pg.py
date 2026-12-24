from datetime import UTC, datetime, timedelta

import pytest

from tests.integration.factories import admin_headers as admin
from tests.integration.factories import cid

pytestmark = pytest.mark.integration


def test_full_day_flow(client):
    h = admin(client)
    assert (
        client.post("/api/auth/login", json={"username": "admin", "password": "x"}).status_code
        == 401
    )

    dev = client.post(
        "/api/admin/devices", json={"name": "Ops phone", "driver_name": "Driver"}, headers=h
    ).json()
    d = {"Authorization": f"Bearer {dev['key']}"}
    assert (
        client.get("/api/device/today", headers={"Authorization": "Bearer rt_1.wrong"}).status_code
        == 401
    )

    depot = client.post(
        "/api/admin/places",
        json={
            "name": "Depot",
            "kind": "depot",
            "lat": -6.2,
            "lng": 106.8,
            "radius_m": 100,
            "watched": True,
            "max_dwell_min": 20,
        },
        headers=h,
    ).json()
    route = client.post(
        "/api/admin/routes",
        json={
            "name": "Daily",
            "stops": [
                {
                    "place_id": None,
                    "name": "Cust A",
                    "lat": -6.2050,
                    "lng": 106.8300,
                    "radius_m": 60,
                }
            ],
        },
        headers=h,
    ).json()
    assert route["stops"][0]["seq"] == 1

    # Points before any shift are dropped (no tracking outside work).
    now = datetime.now(UTC)
    early = {
        "points": [
            {
                "client_id": cid(),
                "t": (now - timedelta(hours=2)).isoformat(),
                "lat": -6.2,
                "lng": 106.8,
            }
        ]
    }
    assert client.post("/api/device/ingest", json=early, headers=d).json()["dropped_points"] == 1

    start = now - timedelta(minutes=60)
    today = client.post(
        "/api/device/shift/start", json={"started_at": start.isoformat(), "auto": True}, headers=d
    ).json()
    shift_id = today["shift"]["id"]
    assert today["shift"]["started_by"] == "auto"
    # Idempotent.
    assert (
        client.post("/api/device/shift/start", json={}, headers=d).json()["shift"]["id"] == shift_id
    )
    assert (
        client.patch(
            f"/api/admin/shifts/{shift_id}", json={"route_id": route["id"]}, headers=h
        ).status_code
        == 200
    )
    assert client.get("/api/device/today", headers=d).json()["route_stops"][0]["name"] == "Cust A"

    pts, beats = [], []
    for i in range(0, 60):  # 25 min at the depot, then 35 min parked somewhere unknown
        t = start + timedelta(minutes=i)
        lat, lng = (-6.2, 106.8) if i < 25 else (-6.25, 106.85)
        pts.append({"client_id": cid(), "t": t.isoformat(), "lat": lat, "lng": lng, "accuracy": 8})
        if i < 30 or i > 45:  # app not running 30..45
            beats.append(
                {
                    "client_id": cid(),
                    "t": t.isoformat(),
                    "battery": 70,
                    "charging": False,
                    "gps_enabled": True,
                    "location_permission": "always",
                }
            )
    body = {
        "points": pts,
        "heartbeats": beats,
        "events": [
            {
                "client_id": cid(),
                "t": (start + timedelta(minutes=40)).isoformat(),
                "kind": "stop_reason",
                "detail": {"reason": "meal", "since": (start + timedelta(minutes=26)).isoformat()},
            }
        ],
    }
    res = client.post("/api/device/ingest", json=body, headers=d).json()
    assert res["points"] == 60 and res["dropped_points"] == 0
    # Resending is a no-op.
    client.post("/api/device/ingest", json=body, headers=d)

    photo = client.post(
        "/api/device/photos",
        headers=d,
        files={"file": ("a.jpg", b"\xff\xd8jpeg", "image/jpeg")},
        data={
            "client_id": cid(),
            "kind": "start_odo",
            "value": "12345.6",
            "t": (start + timedelta(minutes=1)).isoformat(),
        },
    )
    assert photo.status_code == 200

    detail = client.get(f"/api/admin/shifts/{shift_id}", headers=h).json()
    assert detail["shift"]["start_odo_km"] == 12345.6
    assert len(client.get(f"/api/admin/shifts/{shift_id}/track", headers=h).json()["points"]) == 60
    kinds = {f["kind"]: f for f in detail["flags"]}
    assert kinds["watched_visit"]["severity"] == "warn"  # 24+ min at the depot, max 20
    assert kinds["unexplained_stop"]["detail"]["reason"] == "meal"
    assert "app_not_running" in kinds
    assert "missing_photo" in kinds  # start_fuel missing after 30 min
    assert detail["checkpoints"][0]["status"] == "pending"

    # Review survives reprocessing.
    fid = kinds["unexplained_stop"]["id"]
    client.patch(
        f"/api/admin/flags/{fid}", json={"status": "explained", "review_note": "ok"}, headers=h
    )
    again = client.get(f"/api/admin/shifts/{shift_id}", headers=h).json()
    assert next(f for f in again["flags"] if f["id"] == fid)["status"] == "explained"

    ov = client.get("/api/admin/overview", headers=h).json()
    assert ov["devices"][0]["open_shift"]["id"] == shift_id and ov["devices"][0]["last_point"]

    with client.websocket_connect(f"/api/admin/ws?token={h['Authorization'][7:]}") as ws:
        now = datetime.now(UTC)
        client.post(
            "/api/device/ingest",
            json={
                "points": [  # sent out of order: the message lists them by time
                    {
                        "client_id": cid(),
                        "t": (now - timedelta(seconds=s)).isoformat(),
                        "lat": -6.25 + s / 10000,
                        "lng": 106.85,
                    }
                    for s in (0, 20, 10)
                ]
            },
            headers=d,
        )
        msg = ws.receive_json()
        assert msg["type"] == "position"
        # Every point of the batch, not only the last, so the live trail follows the road.
        assert [p["lat"] for p in msg["points"]] == pytest.approx([-6.248, -6.249, -6.25])
        assert all(p["shift_id"] == shift_id for p in msg["points"])
        assert msg["point"]["lat"] == -6.25

    end = client.post("/api/device/shift/end", json={}, headers=d).json()
    assert end["shift"] is None
    closed = client.get(f"/api/admin/shifts/{shift_id}", headers=h).json()
    assert closed["shift"]["ended_by"] == "manual"
    assert any(f["kind"] == "checkpoint_missed" for f in closed["flags"])
    assert (
        client.get(
            f"/api/admin/photos/{detail['photos'][0]['id']}?token={h['Authorization'][7:]}"
        ).status_code
        == 200
    )
