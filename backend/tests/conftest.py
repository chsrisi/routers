"""Integration tests need PostgreSQL with PostGIS: TEST_DATABASE_URL (a *_test database).
The settings are read at import, so the environment is set before src is imported."""

import os
import subprocess

import pytest

TEST_DB = os.getenv("TEST_DATABASE_URL")
if TEST_DB:
    os.environ["DATABASE_URL"] = TEST_DB
os.environ["RUN_SCHEDULER"] = "0"
os.environ["APP_ENV"] = "development"
os.environ.setdefault("ADMIN_PASSWORD", "test-pass")
os.environ.setdefault("SECRET_KEY", "test-secret-that-is-at-least-32-bytes-long")


@pytest.fixture(scope="session")
def migrated(tmp_path_factory):
    if not TEST_DB:
        pytest.skip("TEST_DATABASE_URL not set")
    assert TEST_DB.rsplit("/", 1)[-1].endswith("_test"), "refusing a non-*_test database"
    os.environ["PHOTO_DIR"] = str(tmp_path_factory.mktemp("photos"))
    env = os.environ | {"DATABASE_URL": TEST_DB}
    subprocess.run(["alembic", "downgrade", "base"], check=True, env=env, capture_output=True)
    subprocess.run(["alembic", "upgrade", "head"], check=True, env=env, capture_output=True)
    yield


@pytest.fixture
def client(migrated):
    from fastapi.testclient import TestClient
    from sqlalchemy import text

    from src.db import engine
    from src.main import app

    with engine.begin() as c:
        c.execute(
            text(
                "TRUNCATE flags, photos, device_events, heartbeats, points, shifts, route_stops, "
                "routes, places, devices RESTART IDENTITY CASCADE"
            )
        )
    with TestClient(app) as tc:
        yield tc
