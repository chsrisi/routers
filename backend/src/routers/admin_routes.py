"""Console: routes and their checkpoints."""

from fastapi import APIRouter

from src.dependencies import AdminUser, ConsoleUser
from src.models import RouteIn, RoutePlanIn
from src.services import route_service

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/admin/routes")
def routes(_: ConsoleUser) -> list[dict]:
    return route_service.list_routes()


@router.post("/admin/routes/plan")
def plan_route(body: RoutePlanIn, _: ConsoleUser) -> dict:
    """The length and drive time of stops being edited (nothing is stored)."""
    return route_service.preview([s.model_dump() for s in body.stops])


@router.post("/admin/routes")
def create_route(body: RouteIn, _: AdminUser) -> dict:
    return route_service.create_route(body.name, [s.model_dump() for s in body.stops])


@router.put("/admin/routes/{route_id}")
def update_route(route_id: int, body: RouteIn, _: AdminUser) -> dict:
    return route_service.update_route(route_id, body.name, [s.model_dump() for s in body.stops])


@router.delete("/admin/routes/{route_id}")
def delete_route(route_id: int, _: AdminUser) -> dict:
    return route_service.delete_route(route_id)
