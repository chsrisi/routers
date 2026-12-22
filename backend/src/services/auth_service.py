"""Console sessions (UNIFIED_LOGIN_SPEC §8, as order-checker's: a session row per login, checked
on every request; HS256 with routers' own secret, no RS256). A session is `local` (routers' own
login) or `oc` (handed over by order-checker, §10 and plan T2.4: rechecked with order-checker
about once a minute and at every refresh). Device: `rt_<id>.<secret>` keys, only the secret's
SHA-256 is stored."""

import asyncio
import hashlib
import hmac
import logging
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from src.config import settings
from src.exceptions import CodedHTTPException
from src.models import Device
from src.permissions import ADMIN_TOKEN_ROLE, CONSOLE_ROLES, OC_ROLE_TO_ROUTERS
from src.services import oc_client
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
# An `oc` session is rechecked once order-checker last confirmed it this long ago (the
# scheduler runs every 60 s, so each one is asked about once a minute; L3).
OC_RECHECK_AFTER = timedelta(seconds=55)
# Order-checker's handoff codes are url-safe base64 (43 characters today); anything else is
# refused here without asking order-checker (its redeem failures are rate-limited per key).
SSO_CODE = re.compile(r"[A-Za-z0-9_-]{16,128}")

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Principal:
    """The console caller: who, which session, which role."""

    username: str
    sid: str
    role: str
    source: str = "local"


def _invalid() -> CodedHTTPException:
    return CodedHTTPException(401, "invalid token", "invalid_token")


def _refused() -> CodedHTTPException:
    return CodedHTTPException(401, "invalid refresh token", "invalid_refresh_token")


class OcSessionEnded(CodedHTTPException):
    """Order-checker says the session is over; it is revoked here, its sockets still to close."""

    def __init__(self, sid: str) -> None:
        super().__init__(401, "invalid refresh token", "invalid_refresh_token")
        self.sid = sid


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
    checked_at: datetime | None = None,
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
        checked_at=checked_at,
    )
    return {**tokens, "token_type": "bearer", "username": username}


def login(
    username: str, password: str, *, ip_address: str | None = None, agent: str | None = None
) -> dict[str, str]:
    if not check_admin_password(username, password):
        raise CodedHTTPException(401, "wrong username or password", "wrong_credentials")
    return start_session(username, ADMIN_TOKEN_ROLE, ip_address=ip_address, agent=agent)


def sso_login(code: str, *, ip_address: str | None = None, agent: str | None = None) -> dict:
    """A routers session for an order-checker user, from the one-time code order-checker's
    console handed over (UNIFIED_LOGIN_SPEC §10). Also answers the user's language."""
    client = oc_client.client()
    if client is None:
        raise CodedHTTPException(
            409, "login through order-checker is not set up", "sso_not_configured"
        )
    invalid = CodedHTTPException(
        400, "the login link is invalid or has expired", "sso_code_invalid"
    )
    if not SSO_CODE.fullmatch(code):
        raise invalid
    try:
        found = client.redeem(code)
    except oc_client.OcCodeInvalid:
        raise invalid from None
    except oc_client.OcUnavailable as exc:
        log.warning("order-checker login unavailable: %s", exc)
        raise CodedHTTPException(
            503, "order-checker can't confirm the login now", "sso_unavailable"
        ) from None
    role = OC_ROLE_TO_ROUTERS[found.routers_role]
    tokens = start_session(
        found.sub,
        role,
        ip_address=ip_address,
        agent=agent,
        source="oc",
        oc_sid=found.sid,
        checked_at=datetime.now(UTC),
    )
    return {**tokens, "lang": found.lang}


def _oc_role(session: dict) -> str | None:
    """The session's routers role as order-checker sees it now; None when it is over there.
    Raises OcUnavailable when order-checker can't say (or the login isn't set up any more)."""
    client = oc_client.client()
    if client is None or not session.get("oc_sid"):
        raise oc_client.OcUnavailable("order-checker login not set up")
    found = client.introspect(session["oc_sid"], session["username"])
    return OC_ROLE_TO_ROUTERS.get(found) if found else None


def _recheck_for_refresh(sid: str) -> None:
    """An `oc` session is refreshed only while order-checker confirms it (L3: when order-checker
    is down, the access token runs out and routers' own login applies)."""
    session = session_queries.get_session(sid)
    if session is None or session["source"] != "oc":
        return
    try:
        role = _oc_role(session)
    except oc_client.OcUnavailable as exc:
        log.warning("order-checker can't confirm session for refresh: %s", exc)
        raise _refused() from None
    if role is None:
        session_queries.revoke_session(sid)
        raise OcSessionEnded(sid)
    session_queries.mark_checked(sid, role)


def refresh(refresh_token: str) -> dict[str, str]:
    """The next token pair of the same session. The refresh token works once; a revoked or
    expired session, or a reused token, answers 401 `invalid_refresh_token`. An `oc` session
    is confirmed with order-checker first."""
    refused = _refused()
    try:
        payload = _decode(refresh_token, "refresh")
    except CodedHTTPException as exc:
        raise refused from exc
    _recheck_for_refresh(str(payload["sid"]))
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


async def refresh_session(refresh_token: str) -> dict[str, str]:
    """`refresh`, closing the session's sockets when order-checker ended it."""
    try:
        return await asyncio.to_thread(refresh, refresh_token)
    except OcSessionEnded as ended:
        await conn_mgr.close_sessions([ended.sid])
        raise


def recheck_oc_sessions() -> list[str]:
    """Asks order-checker about every `oc` session not confirmed in the last minute (the
    scheduler, once a minute). Revokes the ones that are over there and returns their ids, so
    their sockets can be closed; a changed role is taken over. Stops at the first unusable
    answer: order-checker is down or refuses the key, and asking on only adds refusals."""
    ended: list[str] = []
    cutoff = datetime.now(UTC) - OC_RECHECK_AFTER
    for session in session_queries.oc_sessions_due(cutoff):
        try:
            role = _oc_role(session)
        except oc_client.OcUnavailable as exc:
            log.warning("order-checker session recheck paused: %s", exc)
            break
        if role is None:
            if session_queries.revoke_session(session["id"]):
                ended.append(session["id"])
        else:
            session_queries.mark_checked(session["id"], role)
    return ended


async def end_oc_sessions_that_ended() -> None:
    """The scheduler's step: recheck, then close the sockets of the sessions that ended."""
    ended = await asyncio.to_thread(recheck_oc_sessions)
    if ended:
        log.info("ended %d order-checker session(s) revoked there", len(ended))
        await conn_mgr.close_sessions(ended)


def principal_for(token: str) -> Principal:
    """The caller of an access token whose session is still live (one query per request:
    revocation takes effect on the next request)."""
    payload = _decode(token, "access")
    session = session_queries.touch_live_session(str(payload["sid"]), str(payload["sub"]))
    if session is None:
        raise _invalid()
    return Principal(
        username=session["username"],
        sid=session["id"],
        role=session["role"],
        source=session["source"],
    )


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
    sids = await asyncio.to_thread(
        session_queries.revoke_user_sessions, principal.username, principal.source
    )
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
