"""Database tables. Times are timezone-aware UTC. Positions keep lat/lng columns for the Python
detectors and a PostGIS geography column (`geom`) for spatial queries and indexes."""

from datetime import datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def row(obj: Any, *exclude: str) -> dict[str, Any]:
    """A table row as a plain dict (no geometry, no secrets). Call it while the row is still
    attached to its session (queries return these dicts, not live rows)."""
    skip = {"geom", "key_hash", *exclude}
    return {c.key: getattr(obj, c.key) for c in obj.__table__.columns if c.key not in skip}


def _now() -> Any:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Device(Base):
    """A company phone. Authenticates with `rt_<id>.<secret>`; only the secret's hash is kept."""

    __tablename__ = "devices"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    driver_name: Mapped[str] = mapped_column(String(100), default="")
    key_hash: Mapped[str] = mapped_column(String(64))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _now()
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_heartbeat: Mapped[dict | None] = mapped_column(JSONB)
    last_point: Mapped[dict | None] = mapped_column(JSONB)


class Place(Base):
    """A known place: depot, operations, warehouse, fuel station, rest stop, customer.
    `watched` places (the suspected ones) get every visit logged and alerted."""

    __tablename__ = "places"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20), default="other")
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    radius_m: Mapped[int] = mapped_column(Integer, default=80)
    watched: Mapped[bool] = mapped_column(Boolean, default=False)
    max_dwell_min: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str] = mapped_column(Text, default="")
    geom: Mapped[Any] = mapped_column(Geography("POINT", srid=4326), nullable=True)


class Route(Base):
    """`source`: `local` (made in routers' console) or `oc` (fetched from order-checker, read-only
    here; ROUTERS_DELTA round 1, Q1). `external_id` is the source's id."""

    __tablename__ = "routes"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = _now()
    source: Mapped[str] = mapped_column(String(10), default="local", server_default="local")
    external_id: Mapped[str | None] = mapped_column(String(100))


class RouteStop(Base):
    """A checkpoint of a route, in order. Copies the place's position so editing a place later
    doesn't rewrite past shifts' checks."""

    __tablename__ = "route_stops"
    id: Mapped[int] = mapped_column(primary_key=True)
    route_id: Mapped[int] = mapped_column(ForeignKey("routes.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    place_id: Mapped[int | None] = mapped_column(ForeignKey("places.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(120))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    radius_m: Mapped[int] = mapped_column(Integer, default=80)
    external_id: Mapped[str | None] = mapped_column(String(100))


class Shift(Base):
    """One working day of one phone. Points are accepted only inside a shift."""

    __tablename__ = "shifts"
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"), index=True)
    driver_name: Mapped[str] = mapped_column(String(100), default="")
    day: Mapped[str] = mapped_column(String(10), index=True)  # local date, YYYY-MM-DD
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_by: Mapped[str] = mapped_column(String(10))  # auto | manual
    ended_by: Mapped[str | None] = mapped_column(String(10))  # auto | manual | server
    route_id: Mapped[int | None] = mapped_column(ForeignKey("routes.id", ondelete="SET NULL"))
    start_odo_km: Mapped[float | None] = mapped_column(Float)
    end_odo_km: Mapped[float | None] = mapped_column(Float)
    start_fuel: Mapped[str | None] = mapped_column(String(10))
    end_fuel: Mapped[str | None] = mapped_column(String(10))
    gps_km: Mapped[float] = mapped_column(Float, default=0)
    summary: Mapped[dict | None] = mapped_column(JSONB)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Point(Base):
    __tablename__ = "points"
    __table_args__ = (Index("ix_points_shift_t", "shift_id", "t"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    client_id: Mapped[str] = mapped_column(UUID(as_uuid=False), unique=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"))
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"))
    t: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = _now()
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    accuracy: Mapped[float | None] = mapped_column(Float)
    speed: Mapped[float | None] = mapped_column(Float)
    bearing: Mapped[float | None] = mapped_column(Float)
    altitude: Mapped[float | None] = mapped_column(Float)
    provider: Mapped[str | None] = mapped_column(String(20))
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    geom: Mapped[Any] = mapped_column(Geography("POINT", srid=4326), nullable=True)


class Heartbeat(Base):
    """Phone health, written by the phone every minute even without a GPS fix. Buffered on the
    phone, so a gap in heartbeat *times* means the app was not running, not a network gap."""

    __tablename__ = "heartbeats"
    __table_args__ = (Index("ix_heartbeats_shift_t", "shift_id", "t"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    client_id: Mapped[str] = mapped_column(UUID(as_uuid=False), unique=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"))
    shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"))
    t: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = _now()
    battery: Mapped[int | None] = mapped_column(Integer)
    charging: Mapped[bool | None] = mapped_column(Boolean)
    gps_enabled: Mapped[bool | None] = mapped_column(Boolean)
    location_permission: Mapped[str | None] = mapped_column(String(20))  # always|foreground|none
    network: Mapped[str | None] = mapped_column(String(20))
    airplane: Mapped[bool | None] = mapped_column(Boolean)
    uptime_s: Mapped[int | None] = mapped_column(BigInteger)
    app_version: Mapped[str | None] = mapped_column(String(20))
    pending: Mapped[int | None] = mapped_column(Integer)
    last_fix_age_s: Mapped[int | None] = mapped_column(Integer)


class DeviceEvent(Base):
    """Something that happened on the phone: boot, gps_off, gps_on, mock_location,
    service_start, service_stop, permission_lost, stop_reason, checkpoint_confirm, ..."""

    __tablename__ = "device_events"
    __table_args__ = (Index("ix_events_shift_t", "shift_id", "t"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    client_id: Mapped[str] = mapped_column(UUID(as_uuid=False), unique=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"))
    shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"))
    t: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = _now()
    kind: Mapped[str] = mapped_column(String(30))
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)


class Photo(Base):
    """Odometer / fuel / proof photo. The file lives under PHOTO_DIR."""

    __tablename__ = "photos"
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[str] = mapped_column(UUID(as_uuid=False), unique=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id"))
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # start_odo|start_fuel|end_odo|end_fuel|proof
    value: Mapped[str | None] = mapped_column(String(20))  # km for odo, level for fuel
    t: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    path: Mapped[str] = mapped_column(String(300))
    received_at: Mapped[datetime] = _now()


class Flag(Base):
    """A finding for a person to review. Detectors upsert by (shift_id, key) and never touch the
    review fields, so a review survives re-processing."""

    __tablename__ = "flags"
    __table_args__ = (UniqueConstraint("shift_id", "key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str] = mapped_column(String(10))  # info | warn | high
    t_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    t_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    title: Mapped[str] = mapped_column(String(200))
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(12), default="open")
    review_note: Mapped[str] = mapped_column(Text, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class AuthSession(Base):
    """A console login (UNIFIED_LOGIN_SPEC §8, as order-checker's auth.sessions). Every console
    request loads the live row, so a revoked or expired session answers 401 on the next request.
    `source` is `local` (routers' own login) or `oc` (handed over by order-checker, T2.4)."""

    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    username: Mapped[str] = mapped_column(String(150), index=True)
    role: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(10), server_default="local")
    oc_sid: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = _now()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    agent: Mapped[str | None] = mapped_column(String(256))


class RefreshToken(Base):
    """A refresh token's id while it is unused: taking it deletes the row, so it works once."""

    __tablename__ = "refresh_tokens"
    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("sessions.id", ondelete="CASCADE"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class EnrollmentCode(Base):
    """A one-time code that connects a phone to a device (QR_ENROLLMENT_SPEC §4.2). Only the
    code's SHA-256 is kept; using it sets `used_at` in one statement, so it works once."""

    __tablename__ = "enrollment_codes"
    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"), index=True)
    created_by: Mapped[str] = mapped_column(String(150))
    created_at: Mapped[datetime] = _now()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
