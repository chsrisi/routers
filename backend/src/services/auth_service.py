"""Admin: one account from the environment, HS256 tokens. Device: `rt_<id>.<secret>` keys,
only the secret's SHA-256 is stored."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from src.config import settings
from src.exceptions import CodedHTTPException
from src.models import Device
from src.permissions import ADMIN_TOKEN_ROLE
from src.services.queries import devices as device_queries

TOKEN_TTL = timedelta(hours=12)


def check_admin_password(username: str, password: str) -> bool:
    return hmac.compare_digest(username, settings.admin_username) and hmac.compare_digest(
        password, settings.admin_password
    )


def issue_admin_token(username: str) -> str:
    now = datetime.now(UTC)
    payload = {"sub": username, "role": ADMIN_TOKEN_ROLE, "iat": now, "exp": now + TOKEN_TTL}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def login(username: str, password: str) -> dict[str, str]:
    if not check_admin_password(username, password):
        raise CodedHTTPException(401, "wrong username or password", "wrong_credentials")
    return {"access_token": issue_admin_token(username), "username": username}


def decode_admin_token(token: str) -> str:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise CodedHTTPException(401, "invalid token", "invalid_token") from exc
    if payload.get("role") != ADMIN_TOKEN_ROLE:
        raise CodedHTTPException(403, "not an admin token", "not_admin")
    return payload["sub"]


def hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def new_device_key(device_id: int) -> tuple[str, str]:
    """Returns (full key to show once, hash to store)."""
    secret = secrets.token_urlsafe(24)
    return f"rt_{device_id}.{secret}", hash_secret(secret)


def device_for_key(raw: str) -> Device:
    """The active device a `rt_<id>.<secret>` key belongs to."""
    try:
        head, secret = raw.split(".", 1)
        device_id = int(head.removeprefix("rt_"))
    except ValueError:
        raise CodedHTTPException(401, "invalid device key", "invalid_device_key") from None
    device = device_queries.get_device(device_id)
    if (
        device is None
        or not device.active
        or not hmac.compare_digest(device.key_hash, hash_secret(secret))
    ):
        raise CodedHTTPException(401, "invalid device key", "invalid_device_key")
    return device
