"""Error answers keep their ``detail`` and add a stable ``code`` (src/exceptions.py, docs/API.md
"Error codes"). Old APKs read only the status and ``detail``, so the code is additive."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.exceptions import (
    CodedHTTPException,
    DomainException,
    coded_http_exception_handler,
    domain_exception_handler,
    not_found,
)


def _app() -> FastAPI:
    app = FastAPI()
    app.add_exception_handler(DomainException, domain_exception_handler)
    app.add_exception_handler(CodedHTTPException, coded_http_exception_handler)

    @app.get("/domain")
    def domain():
        raise DomainException(409, "no shift at that time", "no_shift_at_time", {"t": 1})

    @app.get("/missing")
    def missing():
        raise not_found("place")

    @app.get("/auth")
    def auth():
        raise CodedHTTPException(401, "invalid device key", "invalid_device_key")

    return app


def test_domain_exception_keeps_detail_and_adds_code():
    r = TestClient(_app()).get("/domain")
    assert r.status_code == 409
    assert r.json() == {
        "detail": "no shift at that time",
        "code": "no_shift_at_time",
        "params": {"t": "1"},
    }


def test_not_found_is_the_old_404_with_a_code():
    r = TestClient(_app()).get("/missing")
    assert r.status_code == 404
    assert r.json() == {"detail": "not found", "code": "place_not_found"}


def test_coded_http_exception():
    r = TestClient(_app()).get("/auth")
    assert r.status_code == 401
    assert r.json() == {"detail": "invalid device key", "code": "invalid_device_key"}


def test_device_key_errors_carry_a_code():
    from src.dependencies import require_device

    try:
        require_device(None)
    except CodedHTTPException as exc:
        assert (exc.status_code, exc.detail, exc.code) == (
            401,
            "invalid device key",
            "invalid_device_key",
        )
    else:
        raise AssertionError("no error for a missing key")
