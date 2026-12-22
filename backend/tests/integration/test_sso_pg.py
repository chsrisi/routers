"""Login through order-checker (plan T2.4, UNIFIED_LOGIN_SPEC §10): the handoff code becomes a
routers `oc` session, which order-checker keeps confirming; when it says the session is over,
routers ends it and its sockets, and when it can't be asked, routers stops refreshing (L3)."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from starlette.websockets import WebSocketDisconnect

from src.services import auth_service, oc_client
from src.services.queries import sessions as session_queries
from tests.fake_oc import FakeOc


@pytest.fixture
def oc(monkeypatch):
    fake = FakeOc()
    client = fake.client()
    monkeypatch.setattr(oc_client, "client", lambda: client)
    return fake


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _sid(tokens: dict) -> str:
    return jwt.decode(tokens["access_token"], options={"verify_signature": False})["sid"]


def _sso(client, oc, sub="dina", sid="oc-s1", role="admin", lang="id") -> dict:
    r = client.post("/api/auth/sso", json={"code": oc.code_for(sub, sid, role, lang)})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize(("oc_role", "role"), [("admin", "admin"), ("view", "viewer")])
def test_a_handoff_code_gives_an_oc_session(client, oc, oc_role, role):
    tokens = _sso(client, oc, role=oc_role)
    assert tokens["lang"] == "id" and tokens["username"] == "dina"
    me = client.get("/api/admin/me", headers=_bearer(tokens["access_token"]))
    assert me.json() == {"username": "dina", "role": role}
    row = session_queries.get_session(_sid(tokens))
    assert row is not None
    assert (row["source"], row["oc_sid"]) == ("oc", "oc-s1") and row["checked_at"] is not None


def test_a_code_works_once(client, oc):
    code = oc.code_for("dina", "oc-s1")
    assert client.post("/api/auth/sso", json={"code": code}).status_code == 200
    r = client.post("/api/auth/sso", json={"code": code})
    assert r.status_code == 400 and r.json()["code"] == "sso_code_invalid"


def test_a_malformed_code_never_reaches_order_checker(client, oc):
    r = client.post("/api/auth/sso", json={"code": "not a code!"})
    assert r.status_code == 400 and r.json()["code"] == "sso_code_invalid"
    assert oc.calls == []


def test_order_checker_down_answers_503(client, oc):
    oc.down = True
    r = client.post("/api/auth/sso", json={"code": "x" * 43})
    assert r.status_code == 503 and r.json()["code"] == "sso_unavailable"


def test_not_set_up_answers_409(client, monkeypatch):
    monkeypatch.setattr(oc_client, "client", lambda: None)
    r = client.post("/api/auth/sso", json={"code": "x" * 43})
    assert r.status_code == 409 and r.json()["code"] == "sso_not_configured"


def test_refresh_follows_order_checkers_role(client, oc):
    tokens = _sso(client, oc)
    oc.sessions["oc-s1"] = "view"
    r = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    me = client.get("/api/admin/me", headers=_bearer(r.json()["access_token"]))
    assert me.json()["role"] == "viewer"


def test_refresh_ends_a_session_order_checker_ended_and_closes_its_socket(client, oc):
    tokens = _sso(client, oc)
    with client.websocket_connect(f"/api/admin/ws?token={tokens['access_token']}") as ws:
        oc.sessions["oc-s1"] = None
        r = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
        assert r.status_code == 401 and r.json()["code"] == "invalid_refresh_token"
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 4401
    assert client.get("/api/admin/me", headers=_bearer(tokens["access_token"])).status_code == 401


def test_no_refresh_while_order_checker_is_down_but_the_access_token_lives_on(client, oc):
    """L3: the session runs to its access token's end, then routers' own login applies."""
    tokens = _sso(client, oc)
    oc.down = True
    r = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 401
    assert client.get("/api/admin/me", headers=_bearer(tokens["access_token"])).status_code == 200
    oc.down = False  # back up: the unspent refresh token still works
    r = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200


def test_local_sessions_never_ask_order_checker(client, oc):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "test-pass"})
    r = client.post("/api/auth/refresh", json={"refresh_token": r.json()["refresh_token"]})
    assert r.status_code == 200 and oc.calls == []


def _age(sid: str, seconds: int) -> None:
    from sqlalchemy import update

    from src.models import AuthSession
    from src.services.queries.engine import get_db

    with get_db() as db:
        db.execute(
            update(AuthSession)
            .where(AuthSession.id == sid)
            .values(checked_at=datetime.now(UTC) - timedelta(seconds=seconds))
        )
        db.commit()


def test_the_recheck_ends_revoked_sessions_and_closes_their_sockets(client, oc):
    ended = _sso(client, oc, sub="a", sid="oc-a")
    kept = _sso(client, oc, sub="b", sid="oc-b")
    fresh = _sso(client, oc, sub="c", sid="oc-c")
    _age(_sid(ended), 120)
    _age(_sid(kept), 120)
    oc.sessions["oc-a"] = None
    oc.sessions["oc-b"] = "view"
    oc.calls.clear()
    with client.websocket_connect(f"/api/admin/ws?token={ended['access_token']}") as ws:
        client.portal.call(auth_service.end_oc_sessions_that_ended)
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 4401
    assert len(oc.calls) == 2  # the session confirmed a moment ago isn't asked again
    assert client.get("/api/admin/me", headers=_bearer(ended["access_token"])).status_code == 401
    me = client.get("/api/admin/me", headers=_bearer(kept["access_token"]))
    assert me.json()["role"] == "viewer"
    assert client.get("/api/admin/me", headers=_bearer(fresh["access_token"])).status_code == 200


def test_the_recheck_stops_at_the_first_unusable_answer(client, oc):
    """A refused key counts toward order-checker's lockout; asking on only adds refusals."""
    for name in ("a", "b", "c"):
        _age(_sid(_sso(client, oc, sub=name, sid=f"oc-{name}")), 120)
    oc.calls.clear()
    oc.status = 401
    assert auth_service.recheck_oc_sessions() == []
    assert len(oc.calls) == 1


def test_logout_everywhere_keeps_an_order_checker_user_of_the_same_name(client, oc):
    oc_admin = _sso(client, oc, sub="admin")
    local = client.post("/api/auth/login", json={"username": "admin", "password": "test-pass"})
    r = client.post("/api/auth/logout-all", headers=_bearer(local.json()["access_token"]))
    assert r.json() == {"ended": 1}
    assert client.get("/api/admin/me", headers=_bearer(oc_admin["access_token"])).status_code == 200
