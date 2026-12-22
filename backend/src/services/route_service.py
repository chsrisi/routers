"""Routes: an ordered list of checkpoints. Made in the console (the fallback) or, later, fetched
from order-checker (ROUTERS_DELTA round 1, Q1). Every answer carries its `plan` (routing_service).
"""

from typing import Any

from src.exceptions import DomainException, not_found
from src.services import routing_service
from src.services.queries import routes as route_queries


def _editable(route_id: int) -> None:
    """P-2: a route routers doesn't own is read-only here."""
    route = route_queries.get_route(route_id)
    if route is None:
        raise not_found("route")
    if route["source"] != "local":
        raise DomainException(
            status_code=409,
            detail="This route comes from order-checker and is edited there",
            code="route_read_only",
        )


def list_routes() -> list[dict[str, Any]]:
    return [routing_service.with_plan(r) for r in route_queries.list_routes()]


def get_route(route_id: int) -> dict[str, Any] | None:
    route = route_queries.get_route(route_id)
    return routing_service.with_plan(route) if route else None


def preview(stops: list[dict[str, Any]]) -> dict[str, Any]:
    """The plan of stops being edited; nothing is stored."""
    return routing_service.plan(stops).as_dict()


def create_route(name: str, stops: list[dict[str, Any]]) -> dict[str, Any]:
    return routing_service.with_plan(route_queries.create_route(name, stops))


def update_route(route_id: int, name: str, stops: list[dict[str, Any]]) -> dict[str, Any]:
    _editable(route_id)
    try:
        return routing_service.with_plan(route_queries.update_route(route_id, name, stops))
    except LookupError:
        raise not_found("route") from None


def delete_route(route_id: int) -> dict[str, bool]:
    _editable(route_id)
    try:
        route_queries.delete_route(route_id)
    except LookupError:
        raise not_found("route") from None
    return {"ok": True}
