"""Known places (depot, warehouses, fuel stations, ...)."""

from typing import Any

from sqlalchemy import select

from src.domain.shifts import wkt
from src.models import Place, row
from src.services.queries.engine import get_db


def list_places() -> list[dict[str, Any]]:
    with get_db() as db:
        return [row(p) for p in db.scalars(select(Place).order_by(Place.name))]


def phone_places() -> list[dict[str, Any]]:
    """What the phone needs of every place (StopWatcher keeps quiet near them)."""
    with get_db() as db:
        return [
            {"id": p.id, "name": p.name, "lat": p.lat, "lng": p.lng, "radius_m": p.radius_m}
            for p in db.scalars(select(Place))
        ]


def create_place(values: dict[str, Any]) -> dict[str, Any]:
    with get_db() as db:
        p = Place(**values, geom=wkt(values["lat"], values["lng"]))
        db.add(p)
        db.commit()
        return row(p)


def update_place(place_id: int, values: dict[str, Any]) -> dict[str, Any]:
    with get_db() as db:
        p = db.get(Place, place_id)
        if p is None:
            raise LookupError("place")
        for k, v in values.items():
            setattr(p, k, v)
        p.geom = wkt(values["lat"], values["lng"])
        db.commit()
        return row(p)


def delete_place(place_id: int) -> None:
    with get_db() as db:
        p = db.get(Place, place_id)
        if p is None:
            raise LookupError("place")
        db.delete(p)
        db.commit()
