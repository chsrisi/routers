"""Console sessions (IMPLEMENTATION_PLAN T2.1, UNIFIED_LOGIN_SPEC §8): revocation takes effect on
the next request, a refresh token works once, and tokens of one kind are refused as the other."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from starlette.websockets import WebSocketDisconnect

from src.config import settings


def _login(client) -> dict:
    r = client.post("/api/auth/login", json={"username": "admin", "password": "test-pass"})
    assert r.status_code == 200
    return r.json()


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_login_gives_a_pair_and_me_answers(client):
    tokens = _login(client)
    assert tokens["access_token"] and tokens["refresh_token"]
    me = client.get("/api/admin/me", headers=_bearer(tokens["access_token"]))
    assert me.json() == {"username": "admin", "role": "admin"}


def test_logout_refuses_the_token_on_the_next_request(client):
    tokens = _login(client)
    h = _bearer(tokens["access_token"])
    assert client.post("/api/auth/logout", headers=h).status_code == 200
    r = client.get("/api/admin/me", headers=h)
    assert r.status_code == 401 and r.json()["code"] == "invalid_token"
    # and the session's refresh token is gone with it
    r = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 401 and r.json()["code"] == "invalid_refresh_token"


def test_logout_everywhere_ends_every_session_of_the_user(client):
    a, b = _login(client), _login(client)
    r = client.post("/api/auth/logout-all", headers=_bearer(a["access_token"]))
    assert r.json() == {"ended": 2}
    assert client.get("/api/admin/me", headers=_bearer(b["access_token"])).status_code == 401


def test_a_refresh_token_works_once_and_rotates(client):
    tokens = _login(client)
    r = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    fresh = r.json()
    assert fresh["refresh_token"] != tokens["refresh_token"]
    assert client.get("/api/admin/me", headers=_bearer(fresh["access_token"])).status_code == 200
    again = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert again.status_code == 401
    # the rotated one still works
    r = client.post("/api/auth/refresh", json={"refresh_token": fresh["refresh_token"]})
    assert r.status_code == 200


def test_concurrent_refreshes_have_one_winner(client):
    from src.exceptions import CodedHTTPException
    from src.services import auth_service

    token = _login(client)["refresh_token"]

    def attempt(_):
        try:
            auth_service.refresh(token)
            return True
        except CodedHTTPException:
            return False

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(attempt, range(8)))
    assert results.count(True) == 1


def test_access_and_refresh_tokens_are_not_interchangeable(client):
    tokens = _login(client)
    assert client.get("/api/admin/me", headers=_bearer(tokens["refresh_token"])).status_code == 401
    r = client.post("/api/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert r.status_code == 401


@pytest.mark.parametrize(
    "claims",
    [
        {"sub": "admin", "role": "admin"},  # a pre-session token (no sid, no type)
        {"sub": "admin", "role": "admin", "sid": "nope", "type": "access", "iss": "routers"},
    ],
)
def test_tokens_without_a_live_session_are_refused(client, claims):
    now = datetime.now(UTC)
    token = jwt.encode(
        {**claims, "iat": now, "exp": now + timedelta(minutes=5)},
        settings.secret_key,
        algorithm="HS256",
    )
    assert client.get("/api/admin/me", headers=_bearer(token)).status_code == 401


def test_logout_closes_the_sessions_websocket(client):
    tokens = _login(client)
    with client.websocket_connect(f"/api/admin/ws?token={tokens['access_token']}") as ws:
        client.post("/api/auth/logout", headers=_bearer(tokens["access_token"]))
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 4401


def test_expired_sessions_are_removed(client):
    from src.services.queries import sessions as session_queries

    tokens = _login(client)
    sid = jwt.decode(tokens["access_token"], options={"verify_signature": False})["sid"]
    assert session_queries.delete_expired(datetime.now(UTC) + timedelta(days=2)) == 1
    assert session_queries.get_session(sid) is None


def test_a_viewer_reads_but_cannot_write(client):
    """T2.2: a viewer session (order-checker's `routers_role: view`, T2.4) sees the console's
    data and live feed, and every write answers 403 `not_admin`."""
    from src.services import auth_service

    viewer = _bearer(auth_service.start_session("oc-viewer", "viewer", source="oc")["access_token"])
    me = client.get("/api/admin/me", headers=viewer)
    assert me.json() == {"username": "oc-viewer", "role": "viewer"}
    for path in (
        "/api/admin/overview",
        "/api/admin/devices",
        "/api/admin/routes",
        "/api/admin/places",
    ):
        assert client.get(path, headers=viewer).status_code == 200, path
    writes = [
        ("post", "/api/admin/devices", {"name": "x", "driver_name": ""}),
        ("post", "/api/admin/places", {"name": "x", "kind": "depot", "lat": 0, "lng": 0}),
        ("post", "/api/admin/routes", {"name": "x", "stops": []}),
    ]
    for method, path, body in writes:
        r = client.request(method, path, json=body, headers=viewer)
        assert r.status_code == 403 and r.json()["code"] == "not_admin", path
    token = viewer["Authorization"][7:]
    with client.websocket_connect(f"/api/admin/ws?token={token}"):
        pass


def test_order_checker_roles_map_onto_routers_roles():
    from src.permissions import CONSOLE_ROLES, OC_ROLE_TO_ROUTERS

    assert OC_ROLE_TO_ROUTERS == {"admin": "admin", "view": "viewer"}
    assert set(OC_ROLE_TO_ROUTERS.values()) <= CONSOLE_ROLES
