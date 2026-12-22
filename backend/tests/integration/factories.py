"""Helpers that build test data through the API (as order-checker's integration/factories.py)."""

from __future__ import annotations

import uuid


def cid() -> str:
    """A client_id, as the phone gives every item."""
    return str(uuid.uuid4())


def admin_headers(client, password: str = "test-pass") -> dict[str, str]:
    r = client.post("/api/auth/login", json={"username": "admin", "password": password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def add_device(client, headers: dict[str, str], name: str = "Ops phone") -> dict[str, str]:
    """Adds a phone; returns its auth header."""
    dev = client.post(
        "/api/admin/devices", json={"name": name, "driver_name": "Driver"}, headers=headers
    ).json()
    return {"Authorization": f"Bearer {dev['key']}"}
