"""Console: routes and their checkpoints."""

from fastapi import APIRouter

from src.dependencies import AdminUser
from src.models import RouteIn
from src.services import route_service
from src.services.queries import routes as route_queries

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/admin/routes")
def routes(_: AdminUser) -> list[dict]:
    return route_queries.list_routes()


@router.post("/admin/routes")
def create_route(body: RouteIn, _: AdminUser) -> dict:
    return route_service.create_route(body.name, [s.model_dump() for s in body.stops])


@router.put("/admin/routes/{route_id}")
def update_route(route_id: int, body: RouteIn, _: AdminUser) -> dict:
    return route_service.update_route(route_id, body.name, [s.model_dump() for s in body.stops])


@router.delete("/admin/routes/{route_id}")
def delete_route(route_id: int, _: AdminUser) -> dict:
    return route_service.delete_route(route_id)
