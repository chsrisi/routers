"""Endpoints for the phone (device key auth). Contract: tests/contracts/device_v1.json, additive
changes only (old APKs stay in the field)."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, Path, Request, UploadFile
from fastapi.responses import FileResponse

from src.dependencies import CurrentDevice
from src.models import PHOTO_KIND_PATTERN, EnrollIn, IngestIn, ShiftEndIn, ShiftStartIn
from src.exceptions import not_found
from src.services import app_releases, enrollment_service, tracking_service

router = APIRouter(prefix="/api/device", tags=["device"])


@router.post("/enroll")
async def enroll(body: EnrollIn, request: Request) -> dict:
    """The only route without a device key: trades a one-time code for the device's new key
    (QR_ENROLLMENT_SPEC §4.2). Rate-limited per client IP."""
    return await enrollment_service.enroll(
        body.code, request.client.host if request.client else "unknown"
    )


@router.get("/app/latest")
def app_latest() -> dict:
    """The newest published app release (plan T4.1). No device key: a phone with a broken key
    or a disabled device must still be able to update (OTA_UPDATES_SPEC O3). LAN only: refused
    through the tunnel (P-9). 404 `release_not_found` while nothing is published."""
    answer = app_releases.latest_answer()
    if answer is None:
        raise not_found("release")
    return answer


@router.get(
    "/app/apk/{version_code}",
    response_class=FileResponse,
    responses={200: {"content": {app_releases.APK_MEDIA_TYPE: {}}}},
)
def app_apk(version_code: Annotated[int, Path(ge=1)]) -> FileResponse:
    """A published APK (no device key; LAN only). 404 `apk_not_found`."""
    path = app_releases.apk_path(version_code)  # an int can't traverse directories
    if path is None:
        raise not_found("apk")
    return FileResponse(path, media_type=app_releases.APK_MEDIA_TYPE, filename=path.name)


@router.get("/today")
def today(device: CurrentDevice) -> dict:
    return tracking_service.today(device)


@router.post("/shift/start")
async def shift_start(body: ShiftStartIn, device: CurrentDevice) -> dict:
    return await tracking_service.start_shift(device, body.started_at, body.auto)


@router.post("/shift/end")
async def shift_end(body: ShiftEndIn, device: CurrentDevice) -> dict:
    return await tracking_service.end_shift(device, body.ended_at, body.auto)


@router.post("/ingest")
async def ingest(body: IngestIn, device: CurrentDevice) -> dict:
    return await tracking_service.ingest(device, body.model_dump())


@router.post("/photos")
async def upload_photo(
    device: CurrentDevice,
    file: Annotated[UploadFile, File()],
    client_id: Annotated[str, Form()],
    kind: Annotated[str, Form(pattern=PHOTO_KIND_PATTERN)],
    t: Annotated[datetime, Form()],
    value: Annotated[str | None, Form()] = None,
    lat: Annotated[float | None, Form()] = None,
    lng: Annotated[float | None, Form()] = None,
) -> dict:
    return await tracking_service.upload_photo(
        device,
        await file.read(),
        client_id=client_id,
        kind=kind,
        t=t,
        value=value,
        lat=lat,
        lng=lng,
    )
