"""Startup rules (src/settings_guard.py) and secret-file lookup (src/config.py)."""

from dataclasses import replace
from datetime import time

import pytest

from src import config
from src.config import Settings, get_config_value
from src.settings_guard import (
    GuardInputs,
    StartupConfigError,
    collect_violations,
    database_port_problem,
    enforce_startup_rules,
)

GOOD = Settings(
    database_url="postgresql+psycopg://u:p@db:5432/routers",
    secret_key="x" * 48,
    admin_username="admin",
    admin_password="a-long-random-admin-password",
)


def test_production_accepts_a_real_configuration():
    assert collect_violations(GuardInputs("production", GOOD)) == []


def test_production_refuses_every_placeholder_at_once():
    bad = replace(
        GOOD,
        admin_password="change-me",
        secret_key=config.DEV_SECRET_KEY,
        database_url="sqlite:///x.db",
    )
    problems = collect_violations(GuardInputs("production", bad))
    assert len(problems) == 3
    with pytest.raises(StartupConfigError):
        enforce_startup_rules(GuardInputs("staging", bad))


def test_short_secret_key_is_refused():
    assert collect_violations(GuardInputs("production", replace(GOOD, secret_key="short")))


def test_development_allows_placeholders_but_not_a_broken_day():
    dev = replace(GOOD, admin_password="admin", secret_key=config.DEV_SECRET_KEY)
    assert collect_violations(GuardInputs("development", dev)) == []
    broken = replace(dev, ops_start=time(21, 0), ops_end=time(8, 0))
    assert collect_violations(GuardInputs("development", broken))


def test_unknown_app_env_uses_production_rules():
    assert GuardInputs("prod", GOOD).production_rules


def test_secret_file_wins_over_environment(tmp_path, monkeypatch):
    (tmp_path / "admin_password").write_text("from-file\n")
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_PASSWORD", "from-env")
    assert get_config_value("ADMIN_PASSWORD") == "from-file"


def test_empty_secret_file_falls_back_to_environment(tmp_path, monkeypatch):
    (tmp_path / "admin_password").write_text("  \n")
    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_PASSWORD", "from-env")
    assert get_config_value("ADMIN_PASSWORD") == "from-env"
    monkeypatch.delenv("ADMIN_PASSWORD")
    assert get_config_value("ADMIN_PASSWORD", "fallback") == "fallback"


def test_secrets_dir_replaces_the_local_secret_files(tmp_path, monkeypatch):
    """Tests and the migration gate set SECRETS_DIR, so backend/.secrets/ is not read."""
    from src.config import _secret_paths

    monkeypatch.setenv("SECRETS_DIR", str(tmp_path))
    paths = _secret_paths("DATABASE_URL")
    assert tmp_path / "database_url" in paths
    assert not any(".secrets" in str(p) for p in paths)


@pytest.mark.parametrize(
    "half", [{"oc_internal_url": "http://oc-internal:8001"}, {"oc_service_key": "ocs_1.x"}]
)
@pytest.mark.parametrize("env", ["production", "development"])
def test_order_checker_login_needs_both_address_and_key(half, env):
    """T2.4: half a setup would leave `/api/auth/sso` answering 409 without saying why."""
    problems = collect_violations(GuardInputs(env, replace(GOOD, **half)))
    assert any("OC_INTERNAL_URL" in p for p in problems)
    both = replace(GOOD, oc_internal_url="http://oc-internal:8001", oc_service_key="ocs_1.x")
    assert collect_violations(GuardInputs(env, both)) == []


@pytest.mark.parametrize("env", ["development", "production"])
def test_database_url_to_the_host_port_inside_compose_is_refused(env):
    """Deploy 2026-12-22: DATABASE_URL said db:5433 (DB_PORT), but the db container listens on
    5432 inside the network; the server retried "connection refused" instead of saying why."""
    bad = replace(GOOD, database_url="postgresql+psycopg://u:p@db:5433/routers")
    problems = collect_violations(GuardInputs(env, bad))
    assert len(problems) == 1 and "db:5432" in problems[0] and "DB_PORT" in problems[0]


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://u:p@db:5432/routers",
        "postgresql+psycopg://u:p@db/routers",
        "postgresql+psycopg://u:p@192.168.1.10:5433/routers",
        "postgresql+psycopg://u:p@localhost:55432/routers_test",
        "not a url",
    ],
)
def test_other_database_urls_pass_the_port_rule(url):
    assert database_port_problem(url) is None
