"""Console: phones (add, rotate key, enrollment code, rename, disable)."""

from fastapi import APIRouter, Request

from src.dependencies import AdminUser, ConsoleUser
from src.models import DeviceIn, DevicePatch
from src.services import device_service, enrollment_service
from src.services.queries import devices as device_queries

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/admin/devices")
def devices(_: ConsoleUser) -> list[dict]:
    return device_queries.list_devices()


@router.post("/admin/devices")
def create_device(body: DeviceIn, _: AdminUser) -> dict:
    return device_service.create_device(body.name, body.driver_name)


@router.post("/admin/devices/{device_id}/rotate-key")
def rotate_key(device_id: int, _: AdminUser) -> dict:
    return device_service.rotate_key(device_id)


@router.patch("/admin/devices/{device_id}")
def patch_device(device_id: int, body: DevicePatch, _: AdminUser) -> dict:
    return device_service.patch_device(device_id, body.model_dump(exclude_none=True))


@router.post("/admin/devices/{device_id}/enrollment-code")
def enrollment_code(device_id: int, request: Request, user: AdminUser) -> dict:
    """A one-time code (10 min) for the phone to scan; replaces the device's unused code."""
    return enrollment_service.create_code(
        device_id, user.username, request.headers.get("origin") or str(request.base_url)
    )
