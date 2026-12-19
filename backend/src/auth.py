"""Admin: one account from the environment, HS256 tokens. Device: `rt_<id>.<secret>` keys,
only the secret's SHA-256 is stored."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config import settings
from src.db import get_db
from src.models import Device

bearer = HTTPBearer(auto_error=False)
TOKEN_TTL = timedelta(hours=12)


def check_admin_password(username: str, password: str) -> bool:
    return hmac.compare_digest(username, settings.admin_username) and hmac.compare_digest(
        password, settings.admin_password
    )


def issue_admin_token(username: str) -> str:
    now = datetime.now(UTC)
    payload = {"sub": username, "role": "admin", "iat": now, "exp": now + TOKEN_TTL}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_admin_token(token: str) -> str:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from exc
    if payload.get("role") != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not an admin token")
    return payload["sub"]


def require_admin(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    token: Annotated[str | None, Query()] = None,
) -> str:
    """Bearer header, or ?token= for <img> tags and the WebSocket."""
    raw = creds.credentials if creds else token
    if not raw:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing token")
    return decode_admin_token(raw)


def hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def new_device_key(device_id: int) -> tuple[str, str]:
    """Returns (full key to show once, hash to store)."""
    secret = secrets.token_urlsafe(24)
    return f"rt_{device_id}.{secret}", hash_secret(secret)


def require_device(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> Device:
    raw = creds.credentials if creds else ""
    try:
        head, secret = raw.split(".", 1)
        device_id = int(head.removeprefix("rt_"))
    except ValueError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid device key") from None
    device = db.scalar(select(Device).where(Device.id == device_id))
    if (
        device is None
        or not device.active
        or not hmac.compare_digest(device.key_hash, hash_secret(secret))
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid device key")
    return device


AdminUser = Annotated[str, Depends(require_admin)]
CurrentDevice = Annotated[Device, Depends(require_device)]
DB = Annotated[Session, Depends(get_db)]
