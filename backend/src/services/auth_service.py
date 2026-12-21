"""Console sessions (UNIFIED_LOGIN_SPEC §8, as order-checker's: a session row per login, checked
on every request; HS256 with routers' own secret, no RS256). Device: `rt_<id>.<secret>` keys,
only the secret's SHA-256 is stored."""

import asyncio
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from src.config import settings
from src.exceptions import CodedHTTPException
from src.models import Device
from src.permissions import ADMIN_TOKEN_ROLE, CONSOLE_ROLES
from src.services.managers import conn_mgr
from src.services.queries import devices as device_queries
from src.services.queries import sessions as session_queries

# IMPLEMENTATION_PLAN P-4: order-checker's values. The console refreshes on its own, so a day's
# work needs one login; a session ends a day after its last refresh.
ACCESS_TTL = timedelta(minutes=15)
REFRESH_TTL = timedelta(hours=24)
ISSUER = "routers"
ALGORITHM = "HS256"
LEEWAY_S = 30
REQUIRED_CLAIMS = ["exp", "iat", "iss", "sub", "sid", "type"]


@dataclass(frozen=True)
class Principal:
    """The console caller: who, which session, which role."""

    username: str
    sid: str
    role: str


def _invalid() -> CodedHTTPException:
    return CodedHTTPException(401, "invalid token", "invalid_token")


def _encode(claims: dict, ttl: timedelta, now: datetime) -> str:
    payload = {**claims, "iss": ISSUER, "iat": now, "exp": now + ttl}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def _decode(token: str, kind: str) -> dict:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            leeway=LEEWAY_S,
            options={"require": REQUIRED_CLAIMS},
        )
    except jwt.PyJWTError as exc:
        raise _invalid() from exc
    if payload.get("type") != kind:
        raise _invalid()
    return payload


def _pair(username: str, sid: str, role: str, now: datetime) -> tuple[dict, str, datetime]:
    """An access and a refresh token for the session; returns them, the refresh id and its
    expiry."""
    jti = secrets.token_urlsafe(32)
    refresh_expires = now + REFRESH_TTL
    access = _encode({"sub": username, "sid": sid, "role": role, "type": "access"}, ACCESS_TTL, now)
    refresh = _encode(
        {"sub": username, "sid": sid, "type": "refresh", "jti": jti}, REFRESH_TTL, now
    )
    return {"access_token": access, "refresh_token": refresh}, jti, refresh_expires


def check_admin_password(username: str, password: str) -> bool:
    return hmac.compare_digest(username, settings.admin_username) and hmac.compare_digest(
        password, settings.admin_password
    )


def start_session(
    username: str,
    role: str,
    *,
    ip_address: str | None = None,
    agent: str | None = None,
    source: str = "local",
    oc_sid: str | None = None,
) -> dict[str, str]:
    """A new session and its first token pair."""
    now = datetime.now(UTC)
    sid = secrets.token_urlsafe(32)
    tokens, jti, refresh_expires = _pair(username, sid, role, now)
    session_queries.create_session(
        sid=sid,
        username=username,
        role=role,
        expires_at=refresh_expires,
        jti=jti,
        refresh_expires_at=refresh_expires,
        ip_address=ip_address,
        agent=(agent or "")[:256] or None,
        source=source,
        oc_sid=oc_sid,
    )
    return {**tokens, "token_type": "bearer", "username": username}


def login(
    username: str, password: str, *, ip_address: str | None = None, agent: str | None = None
) -> dict[str, str]:
    if not check_admin_password(username, password):
        raise CodedHTTPException(401, "wrong username or password", "wrong_credentials")
    return start_session(username, ADMIN_TOKEN_ROLE, ip_address=ip_address, agent=agent)


def refresh(refresh_token: str) -> dict[str, str]:
    """The next token pair of the same session. The refresh token works once; a revoked or
    expired session, or a reused token, answers 401 `invalid_refresh_token`."""
    refused = CodedHTTPException(401, "invalid refresh token", "invalid_refresh_token")
    try:
        payload = _decode(refresh_token, "refresh")
    except CodedHTTPException as exc:
        raise refused from exc
    taken = session_queries.consume_refresh_token(str(payload.get("jti", "")))
    if taken is None or taken["session_id"] != payload["sid"]:
        raise refused
    now = datetime.now(UTC)
    jti = secrets.token_urlsafe(32)
    refresh_expires = now + REFRESH_TTL
    session = session_queries.rotate(payload["sid"], jti, refresh_expires)
    if session is None:
        raise refused
    access = _encode(
        {
            "sub": session["username"],
            "sid": session["id"],
            "role": session["role"],
            "type": "access",
        },
        ACCESS_TTL,
        now,
    )
    new_refresh = _encode(
        {"sub": session["username"], "sid": session["id"], "type": "refresh", "jti": jti},
        REFRESH_TTL,
        now,
    )
    return {
        "access_token": access,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "username": session["username"],
    }


def principal_for(token: str) -> Principal:
    """The caller of an access token whose session is still live (one query per request:
    revocation takes effect on the next request)."""
    payload = _decode(token, "access")
    session = session_queries.touch_live_session(str(payload["sid"]), str(payload["sub"]))
    if session is None:
        raise _invalid()
    return Principal(username=session["username"], sid=session["id"], role=session["role"])


def decode_console_token(token: str) -> Principal:
    """Any console caller, admin or viewer (reads, the WebSocket, photo links, logout)."""
    principal = principal_for(token)
    if principal.role not in CONSOLE_ROLES:
        raise CodedHTTPException(403, "not a console token", "not_admin")
    return principal


def decode_admin_token(token: str) -> Principal:
    """An admin caller (every console write)."""
    principal = principal_for(token)
    if principal.role != ADMIN_TOKEN_ROLE:
        raise CodedHTTPException(403, "not an admin token", "not_admin")
    return principal


async def logout(principal: Principal) -> None:
    """Ends the caller's session and closes its sockets."""
    await asyncio.to_thread(session_queries.revoke_session, principal.sid)
    await conn_mgr.close_sessions([principal.sid])


async def logout_everywhere(principal: Principal) -> int:
    """Ends every session of the caller's user (P-6); returns how many."""
    sids = await asyncio.to_thread(session_queries.revoke_user_sessions, principal.username)
    await conn_mgr.close_sessions(sids)
    return len(sids)


def delete_expired_sessions() -> int:
    return session_queries.delete_expired()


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
