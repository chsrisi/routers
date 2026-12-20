"""Routes: an ordered list of checkpoints (PoC round: made by hand in the console, Q1)."""

from typing import Any

from src.exceptions import not_found
from src.services.queries import routes as route_queries


def create_route(name: str, stops: list[dict[str, Any]]) -> dict[str, Any]:
    return route_queries.create_route(name, stops)


def update_route(route_id: int, name: str, stops: list[dict[str, Any]]) -> dict[str, Any]:
    try:
        return route_queries.update_route(route_id, name, stops)
    except LookupError:
        raise not_found("route") from None


def delete_route(route_id: int) -> dict[str, bool]:
    try:
        route_queries.delete_route(route_id)
    except LookupError:
        raise not_found("route") from None
    return {"ok": True}
