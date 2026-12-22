"""API smoke test against a running backend (as order-checker's tests/smoke).

Not part of the default run: marked ``smoke`` and deselected by ``addopts``. Run it against a
local stack (never production)::

    SMOKE_BASE_URL=http://127.0.0.1:8000 SMOKE_ADMIN_PASSWORD=... \\
        uv run python -m pytest -m smoke --no-cov

It only reads.
"""

from __future__ import annotations

import os

import httpx
import pytest

pytestmark = pytest.mark.smoke

BASE_URL = os.environ.get("SMOKE_BASE_URL", "")

# One read per main area of the console, as the admin.
ADMIN_READS = [
    "/api/admin/me",
    "/api/admin/overview",
    "/api/admin/devices",
    "/api/admin/places",
    "/api/admin/routes",
    "/api/admin/shifts",
    "/api/admin/flags",
]


@pytest.fixture(scope="module")
def client():
    if not BASE_URL:
        pytest.skip("SMOKE_BASE_URL not set")
    with httpx.Client(base_url=BASE_URL, timeout=10) as c:
        yield c


@pytest.fixture(scope="module")
def admin_headers(client):
    r = client.post(
        "/api/auth/login",
        json={
            "username": os.environ.get("SMOKE_ADMIN_USERNAME", "admin"),
            "password": os.environ["SMOKE_ADMIN_PASSWORD"],
        },
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_meta(client):
    r = client.get("/api/meta")
    assert r.status_code == 200
    assert {"server_version", "tz", "ops_start", "ops_end"} <= set(r.json())


@pytest.mark.parametrize("path", ADMIN_READS)
def test_admin_reads(client, admin_headers, path):
    assert client.get(path, headers=admin_headers).status_code == 200


def test_device_routes_need_a_key(client):
    assert client.get("/api/device/today").status_code == 401
