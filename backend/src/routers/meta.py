"""Server facts the console and tools read without logging in."""

from fastapi import APIRouter

from src.config import settings
from src.version import VERSION

router = APIRouter()


@router.get("/api/meta")
def meta() -> dict:
    return {
        "server_version": VERSION,
        "tz": settings.tz.key,
        "ops_start": settings.ops_start.strftime("%H:%M"),
        "ops_end": settings.ops_end.strftime("%H:%M"),
    }
