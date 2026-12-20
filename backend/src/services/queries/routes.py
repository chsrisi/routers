"""Routes (templates) and their ordered checkpoints."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models import Route, RouteStop, row
from src.services.queries.engine import get_db


def _route(db: Session, r: Route) -> dict[str, Any]:
    stops = db.scalars(select(RouteStop).where(RouteStop.route_id == r.id).order_by(RouteStop.seq))
    return row(r) | {"stops": [row(s) for s in stops]}


def _set_stops(db: Session, r: Route, stops: list[dict[str, Any]]) -> None:
    for s in db.scalars(select(RouteStop).where(RouteStop.route_id == r.id)):
        db.delete(s)
    for i, s in enumerate(stops, start=1):
        db.add(RouteStop(route_id=r.id, seq=i, **s))


def list_routes() -> list[dict[str, Any]]:
    with get_db() as db:
        return [_route(db, r) for r in db.scalars(select(Route).order_by(Route.name))]


def get_route(route_id: int) -> dict[str, Any] | None:
    with get_db() as db:
        r = db.get(Route, route_id)
        return _route(db, r) if r else None


def route_exists(route_id: int) -> bool:
    with get_db() as db:
        return db.get(Route, route_id) is not None


def route_stops(route_id: int | None) -> list[dict[str, Any]]:
    if not route_id:
        return []
    with get_db() as db:
        return [
            row(s)
            for s in db.scalars(
                select(RouteStop).where(RouteStop.route_id == route_id).order_by(RouteStop.seq)
            )
        ]


def create_route(name: str, stops: list[dict[str, Any]]) -> dict[str, Any]:
    with get_db() as db:
        r = Route(name=name)
        db.add(r)
        db.flush()
        _set_stops(db, r, stops)
        db.commit()
        db.refresh(r)
        return _route(db, r)


def update_route(route_id: int, name: str, stops: list[dict[str, Any]]) -> dict[str, Any]:
    with get_db() as db:
        r = db.get(Route, route_id)
        if r is None:
            raise LookupError("route")
        r.name = name
        _set_stops(db, r, stops)
        db.commit()
        return _route(db, r)


def delete_route(route_id: int) -> None:
    with get_db() as db:
        r = db.get(Route, route_id)
        if r is None:
            raise LookupError("route")
        db.delete(r)
        db.commit()
