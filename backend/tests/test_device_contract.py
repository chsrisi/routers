"""The phone's API contract (`/api/device/*`), as order-checker's client contract v2.

Old APKs stay in the field, so every change must be additive: the committed snapshot
``tests/contracts/device_v1.json`` may only grow unless it is regenerated on purpose (and the
maintainer agreed, CLAUDE.md)::

    cd backend && PYTHONPATH=. uv run python tests/test_device_contract.py --write
"""

from __future__ import annotations

import sys
from pathlib import Path

from contract_harness import build_contract, diff_contract, load_snapshot, write_snapshot

SNAPSHOT_PATH = Path(__file__).parent / "contracts" / "device_v1.json"

# (method, path) of every HTTP operation the phone app calls (frontend/android .../net/Api.kt).
DEVICE_OPERATIONS: list[tuple[str, str]] = [
    ("get", "/api/device/today"),
    ("post", "/api/device/shift/start"),
    ("post", "/api/device/shift/end"),
    ("post", "/api/device/ingest"),
    ("post", "/api/device/photos"),
    ("post", "/api/device/enroll"),
    ("get", "/api/device/app/latest"),  # the updater (plan T4.1)
    ("get", "/api/device/app/apk/{version_code}"),
]


def test_every_device_operation_exists_with_200():
    from src.main import app

    current = build_contract(app, DEVICE_OPERATIONS)
    missing = [k for k, v in current["http"].items() if v is None]
    assert not missing, f"device operations missing: {missing}"
    no_200 = [k for k, v in current["http"].items() if not v["success_200"]]
    assert not no_200, f"device operations without a declared 200: {no_200}"


def test_device_contract_changes_are_additive_or_regenerated():
    from src.main import app

    problems = diff_contract(load_snapshot(SNAPSHOT_PATH), build_contract(app, DEVICE_OPERATIONS))
    assert not problems, (
        "Non-additive change to the phone's API. If deliberate (agreed, and coordinated with an "
        "app release), regenerate the snapshot:\n" + "\n".join(problems)
    )


def test_snapshot_lists_exactly_the_declared_operations():
    """A new device operation must be added to the snapshot on purpose."""
    expected = {f"{m.upper()} {p}" for m, p in DEVICE_OPERATIONS}
    assert set(load_snapshot(SNAPSHOT_PATH)["http"]) == expected


def test_every_device_route_is_declared():
    from app_routes import iter_routes
    from fastapi.routing import APIRoute

    from src.main import app

    declared = {(m, p) for m, p in DEVICE_OPERATIONS}
    served = {
        (method.lower(), r.path)
        for r in iter_routes(app.routes)
        if isinstance(r, APIRoute) and r.path.startswith("/api/device/")
        for method in r.methods
    }
    assert served == declared


if __name__ == "__main__":
    if "--write" not in sys.argv:
        sys.exit("pass --write to regenerate the snapshot (deliberate contract change only)")
    from src.main import app

    write_snapshot(SNAPSHOT_PATH, build_contract(app, DEVICE_OPERATIONS))
    print(f"wrote {SNAPSHOT_PATH}")
