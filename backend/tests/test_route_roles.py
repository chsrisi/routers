"""Who may call each route (as order-checker's test_route_roles.py).

For every HTTP and WebSocket route this records which guard it has: ``admin`` (an admin's
console session), ``console`` (an admin's or a read-only viewer's, plan T2.2), ``device`` (a
phone's key) or ``public``. The committed snapshot
``tests/contracts/route_roles.json`` must only change on purpose; a new route without an entry
fails. Regenerate after a deliberate change::

    cd backend && PYTHONPATH=. uv run python tests/test_route_roles.py --write
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from app_routes import iter_routes
from fastapi.routing import APIRoute, APIWebSocketRoute

SNAPSHOT_PATH = Path(__file__).parent / "contracts" / "route_roles.json"

# Routes that check their guard inside the handler (the WebSocket takes ?token=).
GUARDED_IN_HANDLER = {"WS /api/admin/ws": "console"}


def _dependencies(dependant):
    for dep in dependant.dependencies:
        yield dep
        yield from _dependencies(dep)


def _guard(route) -> str:
    names = {getattr(dep.call, "__name__", "") for dep in _dependencies(route.dependant)}
    if "require_admin" in names:
        return "admin"
    if "require_console" in names:
        return "console"
    if "require_device" in names:
        return "device"
    return "public"


def current_table() -> dict[str, str]:
    from src.main import app

    table: dict[str, str] = {}
    for route in iter_routes(app.routes):
        if isinstance(route, APIRoute):
            for method in sorted(route.methods):
                table[f"{method} {route.path}"] = _guard(route)
        elif isinstance(route, APIWebSocketRoute):
            key = f"WS {route.path}"
            table[key] = GUARDED_IN_HANDLER.get(key, _guard(route))
    return dict(sorted(table.items()))


def test_route_guards_match_the_snapshot():
    snapshot = json.loads(SNAPSHOT_PATH.read_text())
    current = current_table()
    changed = {k: (snapshot.get(k), v) for k, v in current.items() if snapshot.get(k) != v}
    gone = sorted(set(snapshot) - set(current))
    assert not changed and not gone, (
        f"route guards changed: {changed}, routes gone: {gone}. If deliberate, regenerate with "
        "`PYTHONPATH=. uv run python tests/test_route_roles.py --write`"
    )


# Device routes without a device key: the phone has none yet (QR_ENROLLMENT_SPEC §5).
# No device key on purpose: enrollment (the code is the gate) and app updates (a phone with a
# broken key must still update; OTA_UPDATES_SPEC O3).
PUBLIC_DEVICE_ROUTES = {
    "POST /api/device/enroll",
    "GET /api/device/app/latest",
    "GET /api/device/app/apk/{version_code}",
}


def test_admin_and_device_prefixes_carry_their_guard():
    for key, guard in current_table().items():
        if key in PUBLIC_DEVICE_ROUTES:
            assert guard == "public", key
            continue
        path = key.split(" ", 1)[1]
        if path.startswith("/api/admin/"):
            assert guard in {"admin", "console"}, key
        if path.startswith("/api/device/"):
            assert guard == "device", key


# Console routes a viewer may call although they aren't GETs: they change nothing stored.
VIEWER_POSTS = {"POST /api/admin/routes/plan", "POST /api/auth/logout", "POST /api/auth/logout-all"}


def test_a_viewer_never_reaches_a_write():
    """T2.2: every console route that changes data needs an admin; viewers only read."""
    for key, guard in current_table().items():
        method = key.split(" ", 1)[0]
        if guard == "console" and method not in {"GET", "WS"}:
            assert key in VIEWER_POSTS, key


if __name__ == "__main__":
    if "--write" not in sys.argv:
        sys.exit("pass --write to regenerate the snapshot (deliberate change only)")
    SNAPSHOT_PATH.write_text(json.dumps(current_table(), indent=2) + "\n")
    print(f"wrote {SNAPSHOT_PATH}")
