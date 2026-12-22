"""QR enrollment (QR_ENROLLMENT_SPEC §4): the console asks for a one-time code for a device, the
phone trades it for a fresh key. The code is the only secret in the QR."""

import asyncio
from datetime import timedelta
from typing import Any

from src.config import APP_ENV, settings
from src.domain import enrollment
from src.exceptions import CodedHTTPException, DomainException, not_found
from src.services.auth_service import new_device_key
from src.services.managers import conn_mgr, enroll_limiter
from src.services.queries import enrollment as enrollment_queries
from src.timezone import utcnow

CODE_TTL = timedelta(minutes=10)


def device_access() -> dict[str, str] | None:
    """The Cloudflare Access service token for the phone (E7), or None when not configured.
    Given only to a phone that used a code or holds a valid key, never put in the QR."""
    cid, secret = settings.device_access_client_id, settings.device_access_client_secret
    if not (cid and secret):
        return None
    return {"client_id": cid, "client_secret": secret}


def address(fallback: str | None) -> str:
    """The address the phone should use: PUBLIC_ADDRESS; in development the console's own
    origin when it's unset (P-7)."""
    if settings.public_address:
        return settings.public_address.rstrip("/")
    if APP_ENV == "development" and fallback:
        return fallback.rstrip("/")
    raise DomainException(409, "enrollment needs PUBLIC_ADDRESS", "enrollment_not_configured")


def create_code(device_id: int, created_by: str, fallback_address: str | None) -> dict[str, Any]:
    where = address(fallback_address)
    code = enrollment.new_code()
    expires_at = utcnow() + CODE_TTL
    try:
        device = enrollment_queries.put_code(
            device_id, enrollment.code_hash(code), created_by, expires_at
        )
    except LookupError:
        raise not_found("device") from None
    except enrollment_queries.DeviceDisabled:
        raise DomainException(403, "device disabled", "device_disabled") from None
    return {
        "code": enrollment.grouped(code),
        "qr_text": enrollment.qr_text(where, code),
        "address": where,
        "expires_at": expires_at,
        "device": {k: device[k] for k in ("id", "name", "driver_name")},
    }


async def enroll(text: str, ip: str) -> dict[str, Any]:
    if not enroll_limiter.allow(ip):
        raise CodedHTTPException(429, "too many attempts", "too_many_enrollments")
    invalid = DomainException(404, "unknown or expired code", "enrollment_code_invalid")
    code = enrollment.normalise(text)
    if code is None:
        raise invalid
    try:
        done = await asyncio.to_thread(
            enrollment_queries.enroll, enrollment.code_hash(code), new_device_key
        )
    except enrollment_queries.DeviceDisabled:
        raise DomainException(403, "device disabled", "device_disabled") from None
    if done is None:
        raise invalid
    device, key = done
    public = {k: device[k] for k in ("id", "name", "driver_name")}
    await conn_mgr.send({"type": "device_enrolled", "device": public})
    return {"key": key, "device": public, "access": device_access()}
