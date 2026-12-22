"""Routers' client for order-checker's internal login endpoints (plan T2.4): only a clear answer
counts; everything else is `OcUnavailable` (L3)."""

import logging

import httpx
import pytest

from src.services.oc_client import OcClient, OcCodeInvalid, OcUnavailable
from tests.fake_oc import FakeOc


def _answering(status: int, body=None, headers=None) -> OcClient:
    def handle(request):
        return httpx.Response(status, json=body, headers=headers)

    return OcClient("http://oc", "k", transport=httpx.MockTransport(handle))


def test_redeem_gives_who_and_role_once():
    oc = FakeOc()
    code = oc.code_for("dina", "s1", role="view", lang="id")
    client = oc.client()
    found = client.redeem(code)
    assert (found.sub, found.sid, found.lang, found.routers_role) == ("dina", "s1", "id", "view")
    with pytest.raises(OcCodeInvalid):
        client.redeem(code)


def test_introspect_reads_active_and_role():
    oc = FakeOc()
    oc.sessions = {"live": "admin", "over": None}
    client = oc.client()
    assert client.introspect("live", "u") == "admin"
    assert client.introspect("over", "u") is None
    assert client.introspect("unknown", "u") is None


def test_a_refused_key_is_unavailable_and_logged(caplog):
    with caplog.at_level(logging.ERROR), pytest.raises(OcUnavailable):
        FakeOc().client(key="ocs_1.wrong").introspect("s", "u")
    assert "service key" in caplog.text


@pytest.mark.parametrize("status", [429, 500, 503])
def test_busy_or_broken_order_checker_is_unavailable(status):
    with pytest.raises(OcUnavailable):
        _answering(status, {"code": "x"}, {"Retry-After": "5"}).redeem("c")


def test_unreachable_order_checker_is_unavailable():
    oc = FakeOc()
    oc.down = True
    with pytest.raises(OcUnavailable):
        oc.client().introspect("s", "u")
    assert oc.client().healthy() is False


@pytest.mark.parametrize(
    "body",
    [
        {"sub": "a", "sid": "s", "lang": "en", "routers_role": "superuser"},
        {"sub": "", "sid": "s", "lang": "en", "routers_role": "admin"},
        {"sub": "a", "lang": "en", "routers_role": "admin"},
        ["not", "an", "object"],
    ],
)
def test_odd_redeem_answers_are_unavailable(body):
    with pytest.raises(OcUnavailable):
        _answering(200, body).redeem("c")


def test_odd_introspect_answers_are_unavailable():
    with pytest.raises(OcUnavailable):
        _answering(200, {"active": True, "routers_role": None}).introspect("s", "u")
    with pytest.raises(OcUnavailable):
        _answering(200, {"active": "yes"}).introspect("s", "u")


def test_an_unknown_language_falls_back_to_english():
    found = _answering(200, {"sub": "a", "sid": "s", "lang": "fr", "routers_role": "admin"})
    assert found.redeem("c").lang == "en"


def test_a_refused_key_pauses_every_call_for_a_minute():
    """Order-checker locks routers out after ten refusals a minute, even for a good key later:
    a burst of refreshes must not send more than one refusal a minute."""
    oc = FakeOc()
    now = [0.0]
    client = OcClient(
        "http://oc", "ocs_1.wrong", transport=httpx.MockTransport(oc.handle), clock=lambda: now[0]
    )
    for _ in range(20):
        with pytest.raises(OcUnavailable):
            client.introspect("s", "u")
    assert len(oc.calls) == 1
    now[0] = 61.0
    with pytest.raises(OcUnavailable):
        client.introspect("s", "u")
    assert len(oc.calls) == 2


def test_a_rate_limit_waits_for_retry_after():
    calls = []
    now = [0.0]

    def handle(request):
        calls.append(1)
        return httpx.Response(
            429, json={"code": "too_many_attempts"}, headers={"Retry-After": "30"}
        )

    client = OcClient("http://oc", "k", transport=httpx.MockTransport(handle), clock=lambda: now[0])
    for _ in range(5):
        with pytest.raises(OcUnavailable):
            client.redeem("c" * 43)
    assert len(calls) == 1
    now[0] = 31.0
    with pytest.raises(OcUnavailable):
        client.redeem("c" * 43)
    assert len(calls) == 2
