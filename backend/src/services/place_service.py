"""Known places: create, move, delete."""

from typing import Any

from src.exceptions import not_found
from src.services.queries import places as place_queries


def create_place(values: dict[str, Any]) -> dict[str, Any]:
    return place_queries.create_place(values)


def update_place(place_id: int, values: dict[str, Any]) -> dict[str, Any]:
    try:
        return place_queries.update_place(place_id, values)
    except LookupError:
        raise not_found("place") from None


def delete_place(place_id: int) -> dict[str, bool]:
    try:
        place_queries.delete_place(place_id)
    except LookupError:
        raise not_found("place") from None
    return {"ok": True}
