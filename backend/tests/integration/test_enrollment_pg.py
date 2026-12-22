"""QR enrollment end to end (IMPLEMENTATION_PLAN T3.1, QR_ENROLLMENT_SPEC §6)."""

import dataclasses
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import text

from tests.integration.factories import admin_headers as admin


@pytest.fixture(autouse=True)
def fresh_limiter(monkeypatch):
    from src.services import enrollment_service
    from src.services.managers.enroll_limiter import EnrollLimiter

    monkeypatch.setattr(enrollment_service, "enroll_limiter", EnrollLimiter())


@pytest.fixture
def public_address(monkeypatch):
    from src.services import enrollment_service

    monkeypatch.setattr(
        enrollment_service,
        "settings",
        dataclasses.replace(enrollment_service.settings, public_address="http://10.0.0.2:8090/"),
    )


def _device(client, h, name="Ops phone"):
    return client.post(
        "/api/admin/devices", json={"name": name, "driver_name": "Driver"}, headers=h
    ).json()


def _code(client, h, device_id):
    return client.post(f"/api/admin/devices/{device_id}/enrollment-code", headers=h)


def test_a_code_connects_the_phone_and_rotates_the_key(client, public_address):
    h = admin(client)
    dev = _device(client, h)
    old = {"Authorization": f"Bearer {dev['key']}"}
    r = _code(client, h, dev["id"])
    assert r.status_code == 200
    body = r.json()
    assert body["address"] == "http://10.0.0.2:8090"
    assert body["qr_text"] == f"rt-enroll:1:http://10.0.0.2:8090:{body['code'].replace('-', '')}"
    # until the code is used, the old key keeps working (E3)
    assert client.get("/api/device/today", headers=old).status_code == 200

    with client.websocket_connect(f"/api/admin/ws?token={h['Authorization'][7:]}") as ws:
        r = client.post("/api/device/enroll", json={"code": body["code"].lower()})
        assert r.status_code == 200
        assert ws.receive_json() == {
            "type": "device_enrolled",
            "device": {"id": dev["id"], "name": "Ops phone", "driver_name": "Driver"},
        }
    new = {"Authorization": f"Bearer {r.json()['key']}"}
    assert client.get("/api/device/today", headers=new).status_code == 200
    assert client.get("/api/device/today", headers=old).status_code == 401
    # used once only
    again = client.post("/api/device/enroll", json={"code": body["code"]})
    assert again.status_code == 404 and again.json()["code"] == "enrollment_code_invalid"

    from src.services.queries.engine import engine

    with engine.connect() as c:
        kind, detail = c.execute(
            text("SELECT kind, detail FROM device_events WHERE device_id = :d"), {"d": dev["id"]}
        ).one()
    assert kind == "enrolled" and detail == {"code_by": "admin"}


def test_a_new_code_replaces_the_old_one(client, public_address):
    h = admin(client)
    dev = _device(client, h)
    first = _code(client, h, dev["id"]).json()["code"]
    second = _code(client, h, dev["id"]).json()["code"]
    assert client.post("/api/device/enroll", json={"code": first}).status_code == 404
    assert client.post("/api/device/enroll", json={"code": second}).status_code == 200


def test_two_racing_phones_only_one_wins(client, public_address):
    from src.domain import enrollment
    from src.services.auth_service import new_device_key
    from src.services.queries import enrollment as enrollment_queries

    h = admin(client)
    dev = _device(client, h)
    code = enrollment.normalise(_code(client, h, dev["id"]).json()["code"])
    assert code
    with ThreadPoolExecutor(6) as pool:
        results = list(
            pool.map(
                lambda _: enrollment_queries.enroll(enrollment.code_hash(code), new_device_key),
                range(6),
            )
        )
    assert sum(r is not None for r in results) == 1


def test_an_expired_code_is_refused(client, public_address):
    from src.services.queries.engine import engine

    h = admin(client)
    dev = _device(client, h)
    code = _code(client, h, dev["id"]).json()["code"]
    with engine.begin() as c:
        c.execute(text("UPDATE enrollment_codes SET expires_at = now() - :d"), {"d": timedelta(1)})
    assert client.post("/api/device/enroll", json={"code": code}).status_code == 404


def test_a_disabled_device_cannot_be_enrolled(client, public_address):
    h = admin(client)
    dev = _device(client, h)
    code = _code(client, h, dev["id"]).json()["code"]
    client.patch(f"/api/admin/devices/{dev['id']}", json={"active": False}, headers=h)
    r = client.post("/api/device/enroll", json={"code": code})
    assert r.status_code == 403 and r.json()["code"] == "device_disabled"
    r = _code(client, h, dev["id"])
    assert r.status_code == 403 and r.json()["code"] == "device_disabled"


def test_too_many_tries_answer_429(client, public_address):
    for _ in range(10):
        assert client.post("/api/device/enroll", json={"code": "ZZZZ-ZZZZ"}).status_code == 404
    r = client.post("/api/device/enroll", json={"code": "ZZZZ-ZZZZ"})
    assert r.status_code == 429 and r.json()["code"] == "too_many_enrollments"


def test_without_public_address_production_refuses(client, monkeypatch):
    from src.services import enrollment_service

    monkeypatch.setattr(enrollment_service, "APP_ENV", "production")
    h = admin(client)
    dev = _device(client, h)
    r = _code(client, h, dev["id"])
    assert r.status_code == 409 and r.json()["code"] == "enrollment_not_configured"


def test_without_public_address_development_offers_the_console_origin(client):
    h = admin(client)
    dev = _device(client, h)
    r = client.post(
        f"/api/admin/devices/{dev['id']}/enrollment-code",
        headers=h | {"Origin": "http://localhost:5174"},
    )
    assert r.json()["address"] == "http://localhost:5174"


def test_an_unknown_device_gets_404(client, public_address):
    r = _code(client, admin(client), 999)
    assert r.status_code == 404 and r.json()["code"] == "device_not_found"


def test_the_phone_gets_the_access_token_on_enroll_and_today(client, public_address, monkeypatch):
    """E7: the Cloudflare Access service token reaches the phone with its key, and again on
    /today (so a rotated token reaches it), but never in the QR."""
    from src.services import enrollment_service

    monkeypatch.setattr(
        enrollment_service,
        "settings",
        dataclasses.replace(
            enrollment_service.settings,
            device_access_client_id="abc.access",
            device_access_client_secret="s3cret",
        ),
    )
    h = admin(client)
    dev = _device(client, h)
    body = _code(client, h, dev["id"]).json()
    assert "s3cret" not in body["qr_text"] and "access" not in body
    r = client.post("/api/device/enroll", json={"code": body["code"]}).json()
    assert r["access"] == {"client_id": "abc.access", "client_secret": "s3cret"}
    today = client.get("/api/device/today", headers={"Authorization": f"Bearer {r['key']}"})
    assert today.json()["access"] == {"client_id": "abc.access", "client_secret": "s3cret"}


def test_without_an_access_token_the_phone_gets_null(client, public_address):
    h = admin(client)
    dev = _device(client, h)
    r = client.post("/api/device/enroll", json={"code": _code(client, h, dev["id"]).json()["code"]})
    assert r.json()["access"] is None
