"""Console: known places."""

from fastapi import APIRouter

from src.dependencies import AdminUser, ConsoleUser
from src.models import PlaceIn
from src.services import place_service
from src.services.queries import places as place_queries

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/admin/places")
def places(_: ConsoleUser) -> list[dict]:
    return place_queries.list_places()


@router.post("/admin/places")
def create_place(body: PlaceIn, _: AdminUser) -> dict:
    return place_service.create_place(body.model_dump())


@router.put("/admin/places/{place_id}")
def update_place(place_id: int, body: PlaceIn, _: AdminUser) -> dict:
    return place_service.update_place(place_id, body.model_dump())


@router.delete("/admin/places/{place_id}")
def delete_place(place_id: int, _: AdminUser) -> dict:
    return place_service.delete_place(place_id)
