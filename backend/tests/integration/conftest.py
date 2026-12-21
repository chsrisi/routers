"""PostGIS integration layer (as order-checker's tests/integration/conftest.py).

Runs only when ``TEST_DATABASE_URL`` points at a **disposable** local database whose name ends
in ``_test``. The schema is built from an empty database with ``alembic downgrade base`` then
``alembic upgrade head`` (never ``create_all``), so the migrations run on every run.
"""

from __future__ import annotations

import os
import subprocess

import pytest
from sqlalchemy.engine import make_url

SAFE_HOSTS = {"localhost", "127.0.0.1", "postgres", "test-postgres", "db"}
TABLES = (
    "flags, photos, device_events, heartbeats, points, shifts, route_stops, routes, places, devices,"
    " refresh_tokens, sessions, enrollment_codes"
)


def pytest_collection_modifyitems(items):
    for item in items:
        if "/integration/" in str(item.fspath):
            item.add_marker(pytest.mark.integration)


def _test_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set; PostGIS integration tests skipped")
    parsed = make_url(url)
    if not (parsed.database or "").endswith("_test") or parsed.host not in SAFE_HOSTS:
        pytest.fail(
            "TEST_DATABASE_URL must be a local disposable database named *_test "
            f"(got host={parsed.host!r}, database={parsed.database!r})"
        )
    return url


@pytest.fixture(scope="session")
def migrated(tmp_path_factory):
    url = _test_url()
    os.environ["PHOTO_DIR"] = str(tmp_path_factory.mktemp("photos"))
    env = os.environ | {"DATABASE_URL": url}
    subprocess.run(["alembic", "downgrade", "base"], check=True, env=env, capture_output=True)
    subprocess.run(["alembic", "upgrade", "head"], check=True, env=env, capture_output=True)
    yield


@pytest.fixture
def client(migrated):
    from fastapi.testclient import TestClient
    from sqlalchemy import text

    from src.main import app
    from src.services.queries.engine import engine

    with engine.begin() as c:
        c.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))
    with TestClient(app) as tc:
        yield tc
