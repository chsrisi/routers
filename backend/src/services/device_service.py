"""The console's device administration: add a phone, rotate its key, rename or disable it."""

from typing import Any

from src.exceptions import not_found
from src.services.auth_service import new_device_key
from src.services.queries import devices as device_queries


def create_device(name: str, driver_name: str) -> dict[str, Any]:
    """The key is in the answer once; only its hash is stored."""
    device, key = device_queries.create_device(name, driver_name, new_device_key)
    return device | {"key": key}


def rotate_key(device_id: int) -> dict[str, Any]:
    try:
        device, key = device_queries.rotate_key(device_id, new_device_key)
    except LookupError:
        raise not_found("device") from None
    return device | {"key": key}


def patch_device(device_id: int, changes: dict[str, Any]) -> dict[str, Any]:
    try:
        return device_queries.patch_device(device_id, changes)
    except LookupError:
        raise not_found("device") from None
