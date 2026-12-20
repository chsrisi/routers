"""Routes with their plan, the preview and order-checker's routes being read-only
(IMPLEMENTATION_PLAN T1.1)."""

import pytest
from sqlalchemy import text

from tests.integration.factories import admin_headers as admin

pytestmark = pytest.mark.integration

STOPS = [
    {"place_id": None, "name": "Depot", "lat": -6.2, "lng": 106.8, "radius_m": 100},
    {"place_id": None, "name": "Shop", "lat": -6.21, "lng": 106.8, "radius_m": 80},
]


def test_route_answers_carry_their_plan(client):
    h = admin(client)
    made = client.post("/api/admin/routes", json={"name": "Daily", "stops": STOPS}, headers=h)
    assert made.status_code == 200
    route = made.json()
    assert route["source"] == "local" and route["external_id"] is None
    plan = route["plan"]
    assert plan["provider"] == "straight"
    assert len(plan["legs"]) == 1 and 1000 < plan["distance_m"] < 1200

    listed = client.get("/api/admin/routes", headers=h).json()
    assert listed[0]["plan"] == plan


def test_preview_stores_nothing(client):
    h = admin(client)
    r = client.post(
        "/api/admin/routes/plan",
        json={"stops": [{"lat": s["lat"], "lng": s["lng"]} for s in STOPS]},
        headers=h,
    )
    assert r.status_code == 200 and len(r.json()["legs"]) == 1
    assert client.get("/api/admin/routes", headers=h).json() == []
    assert client.post("/api/admin/routes/plan", json={"stops": []}).status_code == 401


def test_routes_from_order_checker_are_read_only(client):
    from src.services.queries.engine import engine

    h = admin(client)
    rid = client.post("/api/admin/routes", json={"name": "OC", "stops": STOPS}, headers=h).json()[
        "id"
    ]
    with engine.begin() as c:
        c.execute(
            text("UPDATE routes SET source = 'oc', external_id = 'r_1' WHERE id = :id"),
            {"id": rid},
        )
    put = client.put(f"/api/admin/routes/{rid}", json={"name": "x", "stops": STOPS}, headers=h)
    assert put.status_code == 409 and put.json()["code"] == "route_read_only"
    gone = client.delete(f"/api/admin/routes/{rid}", headers=h)
    assert gone.status_code == 409
    assert (
        client.put("/api/admin/routes/999", json={"name": "x", "stops": STOPS}, headers=h).json()[
            "code"
        ]
        == "route_not_found"
    )
