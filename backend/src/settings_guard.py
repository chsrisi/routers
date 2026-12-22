"""Startup rules per environment profile (as in order-checker).

Under production rules (``APP_ENV`` = ``production`` or ``staging``, or unset) the server
refuses to start on a configuration that is only acceptable for local development. Every
violation is reported at once so an operator can fix them in one pass.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from src import config
from src.config import Settings, settings

logger = logging.getLogger("routers.settings_guard")

PLACEHOLDER_PASSWORDS = {"", "admin", "change-me", "replace-with-a-long-random-password"}
PLACEHOLDER_SECRET_KEYS = {"", "change-me", config.DEV_SECRET_KEY}
MIN_SECRET_KEY_LENGTH = 32


@dataclass(frozen=True)
class GuardInputs:
    app_env: str
    settings: Settings

    @property
    def production_rules(self) -> bool:
        return self.app_env != "development"


def load_inputs() -> GuardInputs:
    return GuardInputs(app_env=config.APP_ENV, settings=settings)


def collect_violations(cfg: GuardInputs) -> list[str]:
    s = cfg.settings
    problems: list[str] = []
    if s.ops_start >= s.ops_end:
        problems.append("OPS_START must be before OPS_END (one operations day)")
    if bool(s.oc_internal_url) != bool(s.oc_service_key):
        problems.append("OC_INTERNAL_URL and OC_SERVICE_KEY go together (order-checker login)")
    if not cfg.production_rules:
        return problems
    if s.admin_password.strip() in PLACEHOLDER_PASSWORDS:
        problems.append("ADMIN_PASSWORD is empty or a default/placeholder value")
    if s.secret_key in PLACEHOLDER_SECRET_KEYS or len(s.secret_key) < MIN_SECRET_KEY_LENGTH:
        problems.append(
            f"SECRET_KEY must be a random value of at least {MIN_SECRET_KEY_LENGTH} characters"
        )
    if not s.database_url.startswith("postgresql"):
        problems.append("DATABASE_URL must point at PostgreSQL")
    return problems


class StartupConfigError(RuntimeError):
    pass


def enforce_startup_rules(cfg: GuardInputs | None = None) -> None:
    cfg = cfg or load_inputs()
    problems = collect_violations(cfg)
    if problems:
        message = f"Refusing to start (APP_ENV={cfg.app_env}):\n- " + "\n- ".join(problems)
        logger.critical(message)
        raise StartupConfigError(message)
    logger.info("startup config accepted (APP_ENV=%s)", cfg.app_env)
