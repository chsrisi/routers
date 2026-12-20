"""Console: phones (add, rotate key, rename, disable)."""

from fastapi import APIRouter

from src.dependencies import AdminUser
from src.models import DeviceIn, DevicePatch
from src.services import device_service
from src.services.queries import devices as device_queries

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/admin/devices")
def devices(_: AdminUser) -> list[dict]:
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
