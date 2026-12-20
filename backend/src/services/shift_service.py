"""The console's shift views and actions: overview, shift page, edit, end."""

from datetime import timedelta
from typing import Any

from src.exceptions import not_found
from src.models import ShiftPatch
from src.services import payloads, processing, route_service
from src.services.queries import devices as device_queries
from src.services.queries import flags as flag_queries
from src.services.queries import photos as photo_queries
from src.services.queries import routes as route_queries
from src.services.queries import shifts as shift_queries
from src.services.queries import tracking as tracking_queries
from src.timezone import utcnow

STALE_AFTER = timedelta(minutes=5)


def overview() -> dict[str, Any]:
    now = utcnow()
    devices = [
        d
        | {
            "stale": d["last_seen_at"] is None or now - d["last_seen_at"] > STALE_AFTER,
            "open_shift": shift,
        }
        for d, shift in device_queries.devices_with_open_shift()
    ]
    return {"now": now, "devices": devices, "open_flags": flag_queries.open_flags()}


def shift_detail(shift_id: int) -> dict[str, Any]:
    if shift_queries.get_shift(shift_id) is None:
        raise not_found("shift")
    result, _changed = processing.process_shift(shift_id)
    shift = shift_queries.get_shift(shift_id) or {}
    route = route_service.get_route(shift["route_id"]) if shift.get("route_id") else None
    device = device_queries.device_row(shift["device_id"]) if shift else None
    return (
        {"shift": shift, "device": device, "route": route}
        | payloads.result_json(result)
        | {
            "flags": flag_queries.flags_of(shift_id),
            "photos": photo_queries.photos_of(shift_id),
            "events": tracking_queries.events_of(shift_id),
        }
    )


def patch_shift(shift_id: int, body: ShiftPatch) -> dict[str, Any]:
    if shift_queries.get_shift(shift_id) is None:
        raise not_found("shift")
    changes: dict[str, Any] = {}
    if body.clear_route:
        changes["route_id"] = None
    elif body.route_id is not None:
        if not route_queries.route_exists(body.route_id):
            raise not_found("route")
        changes["route_id"] = body.route_id
    for k in ("driver_name", "start_odo_km", "end_odo_km"):
        v = getattr(body, k)
        if v is not None:
            changes[k] = v
    shift_queries.patch_shift(shift_id, changes)
    processing.process_shift(shift_id)
    return shift_queries.get_shift(shift_id) or {}


def end_shift(shift_id: int) -> dict[str, Any]:
    try:
        shift_queries.close_shift(shift_id, None, "server")
    except LookupError:
        raise not_found("shift") from None
    processing.process_shift(shift_id)
    return shift_queries.get_shift(shift_id) or {}
