"""Auth dependencies for the routers (as order-checker's dependencies.py). Plain `def`: FastAPI
runs them in its threadpool, so the key lookup never blocks the event loop."""

from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.exceptions import CodedHTTPException
from src.models import Device
from src.services import auth_service
from src.services.auth_service import Principal

bearer = HTTPBearer(auto_error=False)


def require_admin(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    token: Annotated[str | None, Query()] = None,
) -> Principal:
    """Bearer header, or ?token= for <img> tags. The session must still be live."""
    raw = creds.credentials if creds else token
    if not raw:
        raise CodedHTTPException(401, "missing token", "missing_token")
    return auth_service.decode_admin_token(raw)


def require_console(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    token: Annotated[str | None, Query()] = None,
) -> Principal:
    """Admin or viewer (plan T2.2): reads only. Bearer header, or ?token= for <img> tags."""
    raw = creds.credentials if creds else token
    if not raw:
        raise CodedHTTPException(401, "missing token", "missing_token")
    return auth_service.decode_console_token(raw)


def require_device(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Device:
    return auth_service.device_for_key(creds.credentials if creds else "")


AdminUser = Annotated[Principal, Depends(require_admin)]
ConsoleUser = Annotated[Principal, Depends(require_console)]
CurrentDevice = Annotated[Device, Depends(require_device)]
