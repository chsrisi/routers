"""The backend's layers (docs/CODE_RULES.md §1, as in order-checker): imports flow routers →
services → queries and managers → models, never back up. Checked on the source, so a new upward
import fails here."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"

# Pure modules: no I/O, no session, no state. Any layer may import them (CODE_RULES.md §1.1).
PURE = ("domain",)

# Known exceptions as (file, imported module prefix), each with its reason beside it. Keep it
# empty: CODE_RULES.md §1.
ALLOWED: set[tuple[str, str]] = set()


def _imports(path: Path) -> set[str]:
    """Module names relative to src (``services.processing``) that ``path`` imports."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module:
            module = node.module.removeprefix("src.")
            found.add(module)
            found.update(f"{module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            found.update(a.name.removeprefix("src.") for a in node.names)
    return found


def _violations(folder: str, forbidden) -> list[str]:
    bad = []
    for path in sorted((SRC / folder).rglob("*.py")):
        rel = str(path.relative_to(SRC))
        for module in _imports(path):
            pure = module.startswith(PURE)
            allowed = any(rel == f and module.startswith(m) for f, m in ALLOWED)
            if forbidden(module) and not pure and not allowed:
                bad.append(f"{rel} imports {module}")
    return bad


def _is_service(module: str) -> bool:
    parts = module.split(".")
    return (
        len(parts) >= 2
        and parts[0] == "services"
        and parts[1] not in ("queries", "managers")
        and not parts[1].startswith("__")
    )


def test_queries_import_no_service_manager_or_router():
    assert (
        _violations(
            "services/queries",
            lambda m: _is_service(m) or m.startswith(("routers", "services.managers")),
        )
        == []
    )


def test_routers_open_no_session():
    """Routers call services (or queries for a plain read); sessions belong below them."""
    assert (
        _violations(
            "routers",
            lambda m: m.startswith("sqlalchemy") or m.startswith("services.queries.engine"),
        )
        == []
    )


def test_services_import_no_router():
    assert _violations("services", lambda m: m.startswith("routers")) == []


def test_services_open_no_session():
    """Services ask a query; only services/queries/ opens sessions."""
    bad = [
        v
        for v in _violations(
            "services", lambda m: m.startswith(("sqlalchemy", "services.queries.engine"))
        )
        if not v.startswith("services/queries/")
    ]
    assert bad == []


def test_managers_import_no_query_or_service():
    assert (
        _violations(
            "services/managers",
            lambda m: _is_service(m) or m.startswith(("services.queries", "routers")),
        )
        == []
    )


def test_domain_stays_pure():
    """``domain/`` imports no I/O library and nothing of the layers (``config`` and ``timezone``
    are fine)."""
    io = ("sqlalchemy", "fastapi", "httpx", "services", "routers", "models", "geoalchemy2")
    assert _violations("domain", lambda m: m.startswith(io)) == []


def test_models_import_nothing_above_them():
    assert _violations("models", lambda m: m.startswith(("services", "routers", "domain"))) == []
