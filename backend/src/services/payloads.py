"""Response payloads built in one place (as order-checker's order_payload.py): one builder per
answer, used by REST and WebSocket alike."""

from dataclasses import asdict
from typing import Any

from src.config import settings
from src.domain import detect


def ops() -> dict[str, str]:
    return {
        "tz": settings.tz.key,
        "start": settings.ops_start.strftime("%H:%M"),
        "end": settings.ops_end.strftime("%H:%M"),
    }


def today_payload(
    device: Any,
    shift: dict[str, Any] | None,
    photos: list[str],
    route_stops: list[dict[str, Any]],
    places: list[dict[str, Any]],
) -> dict[str, Any]:
    """The phone's `/today` answer (also returned by shift start and end)."""
    return {
        "device": {"id": device.id, "name": device.name, "driver_name": device.driver_name},
        "ops": ops(),
        "shift": {k: v for k, v in shift.items() if k != "summary"} if shift else None,
        "photos": photos,
        "route_stops": route_stops,
        "places": places,
    }


def result_json(result: detect.ShiftResult) -> dict[str, Any]:
    """The detectors' result for the shift page: stops, place visits, checkpoints, summary."""

    def stop(s: detect.Stop) -> dict[str, Any]:
        d = asdict(s)
        d["minutes"] = int(s.duration.total_seconds() // 60)
        return d

    return {
        "stops": [stop(s) for s in result.stops],
        "visits": [
            {
                "area": v.area.name,
                "area_id": v.area.id,
                "checkpoint": v.area.seq is not None,
                "watched": v.area.watched,
                "enter": v.enter,
                "exit": v.exit,
                "inside_now": v.inside_now,
                "minutes": int(v.duration.total_seconds() // 60),
            }
            for v in result.visits
        ],
        "checkpoints": result.checkpoints,
        "summary": result.summary,
    }


def without(d: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {k: v for k, v in d.items() if k not in keys}
