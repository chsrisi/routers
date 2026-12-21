"""Console: flags (list, review) and the photos they point at."""

import os

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from src.dependencies import AdminUser, ConsoleUser
from src.exceptions import CodedHTTPException
from src.models import FlagPatch
from src.services import flag_service
from src.services.queries import flags as flag_queries
from src.services.queries import photos as photo_queries

router = APIRouter(prefix="/api", tags=["admin"])


@router.get("/admin/flags")
def flags(
    _: ConsoleUser,
    status: str | None = "open",
    shift_id: int | None = None,
    limit: int = Query(200, le=1000),
) -> list[dict]:
    return flag_queries.list_flags(status, shift_id, limit)


@router.patch("/admin/flags/{flag_id}")
async def review_flag(flag_id: int, body: FlagPatch, _: AdminUser) -> dict:
    return await flag_service.review_flag(flag_id, body.status, body.review_note)


@router.get("/admin/photos/{photo_id}")
def photo(photo_id: int, _: ConsoleUser) -> FileResponse:
    path = photo_queries.photo_path(photo_id)
    if path is None or not os.path.exists(path):
        raise CodedHTTPException(404, "not found", "photo_not_found")
    return FileResponse(path, media_type="image/jpeg")
