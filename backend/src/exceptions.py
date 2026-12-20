"""Errors with stable codes (as order-checker's exceptions.py).

Services raise ``DomainException(status, detail, code)``; routers and dependencies raise
``CodedHTTPException`` only for transport-level checks (auth, a malformed request). The answer
is ``{"detail": <English text>, "code": <snake_case>}``: ``detail`` stays as it always was, the
code is additive (old APKs read only the status and ``detail``). Codes are never reused for
another meaning; the list is in docs/API.md ("Error codes").
"""

import logging
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger("routers.exceptions")


def error_body(detail: Any, code: str | None, params: dict[str, Any] | None) -> dict[str, Any]:
    body: dict[str, Any] = {"detail": detail}
    if code:
        body["code"] = code
        if params:
            body["params"] = {key: str(value) for key, value in params.items()}
    return body


class DomainException(Exception):
    def __init__(
        self,
        status_code: int,
        detail: str,
        code: str | None = None,
        params: dict[str, Any] | None = None,
    ):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code
        self.params = params


class CodedHTTPException(HTTPException):
    """An ``HTTPException`` with a code (auth, routers)."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        code: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.code = code
        self.params = params


def not_found(what: str) -> DomainException:
    """The 404 every lookup uses (detail "not found", code ``<what>_not_found``)."""
    return DomainException(404, "not found", f"{what}_not_found")


async def coded_http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, CodedHTTPException)
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(exc.detail, exc.code, exc.params),
        headers=exc.headers,
    )


async def domain_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainException)
    logger.warning(
        "domain error %s %s → %s %s",
        request.method,
        request.url.path,
        exc.status_code,
        exc.code,
    )
    return JSONResponse(
        status_code=exc.status_code, content=error_body(exc.detail, exc.code, exc.params)
    )
