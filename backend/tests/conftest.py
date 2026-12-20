"""Shared test setup. The settings are read at import, so the environment is set here, before
anything imports src. Integration tests (tests/integration/) need PostGIS: TEST_DATABASE_URL, a
local *_test database (docs/TESTING.md)."""

import os

# Local secret files (backend/.secrets/) must never reach the tests (src/config.py).
os.environ["SECRETS_DIR"] = "/nonexistent-routers-test-secrets"
TEST_DB = os.getenv("TEST_DATABASE_URL")
if TEST_DB:
    os.environ["DATABASE_URL"] = TEST_DB
os.environ["RUN_SCHEDULER"] = "0"
os.environ["APP_ENV"] = "development"
os.environ["LOG_FORMAT"] = "text"
os.environ.setdefault("ADMIN_PASSWORD", "test-pass")
os.environ.setdefault("SECRET_KEY", "test-secret-that-is-at-least-32-bytes-long")
