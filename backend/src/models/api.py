"""Request schemas (as order-checker's models/api.py). A change here regenerates
`openapi/*.json`; anything under `/api/device/*` only grows (tests/test_device_contract.py)."""

from typing import Any

from pydantic import AwareDatetime, BaseModel, Field

from src.models.common import FLAG_STATUS_PATTERN


class LoginIn(BaseModel):
    username: str
    password: str


class EnrollIn(BaseModel):
    """What the phone read from the QR or the person typed (normalised by the server)."""

    code: str = Field(max_length=32)


class RefreshIn(BaseModel):
    refresh_token: str = Field(max_length=2000)


class SsoIn(BaseModel):
    """The one-time code order-checker's console handed over (`/sso#code=...`, T2.4)."""

    code: str = Field(max_length=256)


class PointIn(BaseModel):
    client_id: str
    t: AwareDatetime
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy: float | None = None
    speed: float | None = None
    bearing: float | None = None
    altitude: float | None = None
    provider: str | None = None
    is_mock: bool = False


class HeartbeatIn(BaseModel):
    client_id: str
    t: AwareDatetime
    battery: int | None = None
    charging: bool | None = None
    gps_enabled: bool | None = None
    location_permission: str | None = None
    network: str | None = None
    airplane: bool | None = None
    uptime_s: int | None = None
    app_version: str | None = None
    pending: int | None = None
    last_fix_age_s: int | None = None


class EventIn(BaseModel):
    client_id: str
    t: AwareDatetime
    kind: str = Field(max_length=30)
    detail: dict[str, Any] = {}


class IngestIn(BaseModel):
    points: list[PointIn] = []
    heartbeats: list[HeartbeatIn] = []
    events: list[EventIn] = []


class ShiftStartIn(BaseModel):
    started_at: AwareDatetime | None = None
    auto: bool = False


class ShiftEndIn(BaseModel):
    ended_at: AwareDatetime | None = None
    auto: bool = False


class DeviceIn(BaseModel):
    name: str
    driver_name: str = ""


class DevicePatch(BaseModel):
    name: str | None = None
    driver_name: str | None = None
    active: bool | None = None


class PlaceIn(BaseModel):
    name: str
    kind: str = "other"
    lat: float
    lng: float
    radius_m: int = 80
    watched: bool = False
    max_dwell_min: int | None = None
    notes: str = ""


class RouteStopIn(BaseModel):
    place_id: int | None = None
    name: str
    lat: float
    lng: float
    radius_m: int = 80


class RouteIn(BaseModel):
    name: str
    stops: list[RouteStopIn]


class PlanStopIn(BaseModel):
    lat: float
    lng: float


class RoutePlanIn(BaseModel):
    stops: list[PlanStopIn]


class ShiftPatch(BaseModel):
    route_id: int | None = None
    clear_route: bool = False
    driver_name: str | None = None
    start_odo_km: float | None = None
    end_odo_km: float | None = None


class FlagPatch(BaseModel):
    status: str = Field(pattern=FLAG_STATUS_PATTERN)
    review_note: str = ""
