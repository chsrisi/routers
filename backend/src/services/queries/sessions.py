"""Console sessions and refresh tokens (UNIFIED_LOGIN_SPEC §8): one transaction per function."""

from datetime import datetime
from typing import Any

from sqlalchemy import delete, select, update

from src.models import AuthSession, RefreshToken
from src.services.queries.engine import get_db
from src.timezone import utcnow


def create_session(
    *,
    sid: str,
    username: str,
    role: str,
    expires_at: datetime,
    jti: str,
    refresh_expires_at: datetime,
    ip_address: str | None,
    agent: str | None,
    source: str = "local",
    oc_sid: str | None = None,
    checked_at: datetime | None = None,
) -> None:
    """A new session with its first refresh token. `checked_at`: when order-checker last
    confirmed an `oc` session."""
    with get_db() as db:
        db.add(
            AuthSession(
                id=sid,
                username=username,
                role=role,
                source=source,
                oc_sid=oc_sid,
                checked_at=checked_at,
                expires_at=expires_at,
                last_seen_at=utcnow(),
                ip_address=ip_address,
                agent=agent,
            )
        )
        db.flush()
        db.add(RefreshToken(jti=jti, session_id=sid, expires_at=refresh_expires_at))
        db.commit()


def touch_live_session(sid: str, username: str) -> dict[str, Any] | None:
    """The live session (not revoked, not expired, the same user) with `last_seen_at` set to
    now, or None. One statement, so a revoked session is refused on the very next request."""
    now = utcnow()
    with get_db() as db:
        found = db.execute(
            update(AuthSession)
            .where(
                AuthSession.id == sid,
                AuthSession.username == username,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
            )
            .values(last_seen_at=now)
            .returning(AuthSession.id, AuthSession.username, AuthSession.role, AuthSession.source)
        ).first()
        db.commit()
        return dict(found._mapping) if found else None


def consume_refresh_token(jti: str) -> dict[str, Any] | None:
    """Takes the refresh token: deleted and read in one statement, so it works at most once
    even when two refreshes race. Returns its row, or None when unknown or already used."""
    with get_db() as db:
        found = db.execute(
            delete(RefreshToken)
            .where(RefreshToken.jti == jti)
            .returning(RefreshToken.session_id, RefreshToken.expires_at)
        ).first()
        db.commit()
        return dict(found._mapping) if found else None


def rotate(sid: str, jti: str, refresh_expires_at: datetime) -> dict[str, Any] | None:
    """Stores the next refresh token of a live session and extends the session to it. None when
    the session was revoked or expired in the meantime (then nothing is stored)."""
    now = utcnow()
    with get_db() as db:
        found = db.execute(
            update(AuthSession)
            .where(
                AuthSession.id == sid,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
            )
            .values(expires_at=refresh_expires_at, last_seen_at=now)
            .returning(AuthSession.id, AuthSession.username, AuthSession.role)
        ).first()
        if found is None:
            db.rollback()
            return None
        db.add(RefreshToken(jti=jti, session_id=sid, expires_at=refresh_expires_at))
        db.commit()
        return dict(found._mapping)


def revoke_session(sid: str) -> bool:
    """Ends one session and drops its refresh tokens. False when it was not live."""
    with get_db() as db:
        ended = db.scalar(
            update(AuthSession)
            .where(AuthSession.id == sid, AuthSession.revoked_at.is_(None))
            .values(revoked_at=utcnow())
            .returning(AuthSession.id)
        )
        db.execute(delete(RefreshToken).where(RefreshToken.session_id == sid))
        db.commit()
        return ended is not None


def revoke_user_sessions(username: str, source: str) -> list[str]:
    """Ends every live session of a user; returns their ids (to close their sockets). `source`
    keeps routers' own `admin` apart from an order-checker user of the same name."""
    with get_db() as db:
        sids = list(
            db.scalars(
                update(AuthSession)
                .where(
                    AuthSession.username == username,
                    AuthSession.source == source,
                    AuthSession.revoked_at.is_(None),
                )
                .values(revoked_at=utcnow())
                .returning(AuthSession.id)
            )
        )
        if sids:
            db.execute(delete(RefreshToken).where(RefreshToken.session_id.in_(sids)))
        db.commit()
        return sids


def oc_sessions_due(checked_before: datetime) -> list[dict[str, Any]]:
    """Live `oc` sessions order-checker hasn't confirmed since `checked_before` (T2.4)."""
    now = utcnow()
    with get_db() as db:
        rows = db.execute(
            select(AuthSession.id, AuthSession.username, AuthSession.oc_sid, AuthSession.role)
            .where(
                AuthSession.source == "oc",
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
                (AuthSession.checked_at.is_(None)) | (AuthSession.checked_at < checked_before),
            )
            .order_by(AuthSession.checked_at.asc().nulls_first())
        ).all()
        return [dict(r._mapping) for r in rows]


def mark_checked(sid: str, role: str) -> None:
    """Order-checker confirmed the session just now, with this routers role (it may change)."""
    with get_db() as db:
        db.execute(
            update(AuthSession)
            .where(AuthSession.id == sid, AuthSession.revoked_at.is_(None))
            .values(checked_at=utcnow(), role=role)
        )
        db.commit()


def delete_expired(now: datetime | None = None) -> int:
    """Removes sessions past their expiry (their refresh tokens go with them) and stray expired
    refresh tokens. Revoked sessions stay until they expire, for the record."""
    now = now or utcnow()
    with get_db() as db:
        db.execute(delete(RefreshToken).where(RefreshToken.expires_at <= now))
        gone = list(
            db.scalars(
                delete(AuthSession).where(AuthSession.expires_at <= now).returning(AuthSession.id)
            )
        )
        db.commit()
        return len(gone)


def get_session(sid: str) -> dict[str, Any] | None:
    with get_db() as db:
        s = db.scalar(select(AuthSession).where(AuthSession.id == sid))
        return {c.key: getattr(s, c.key) for c in AuthSession.__table__.columns} if s else None
