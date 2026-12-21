"""Console: overview, shifts (list, page, replay track, edit, end)."""

from fastapi import APIRouter, Query

from src.dependencies import AdminUser, ConsoleUser
from src.models import ShiftPatch
from src.services import shift_service
from src.services.queries import shifts as shift_queries
from src.services.queries import tracking as tracking_queries

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/admin/overview")
def overview(_: ConsoleUser) -> dict:
    return shift_service.overview()


@router.get("/admin/shifts")
def shifts(
    _: ConsoleUser,
    day_from: str | None = None,
    day_to: str | None = None,
    limit: int = Query(100, le=500),
) -> list[dict]:
    return shift_queries.list_shifts(day_from, day_to, limit)


@router.get("/admin/shifts/{shift_id}")
def shift_detail(shift_id: int, _: ConsoleUser) -> dict:
    return shift_service.shift_detail(shift_id)


@router.get("/admin/shifts/{shift_id}/track")
def shift_track(shift_id: int, _: ConsoleUser) -> dict:
    return tracking_queries.track(shift_id)


@router.patch("/admin/shifts/{shift_id}")
def patch_shift(shift_id: int, body: ShiftPatch, _: AdminUser) -> dict:
    return shift_service.patch_shift(shift_id, body)


@router.post("/admin/shifts/{shift_id}/end")
def end_shift(shift_id: int, _: AdminUser) -> dict:
    return shift_service.end_shift(shift_id)
