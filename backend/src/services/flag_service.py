"""Flag review: explain, confirm or dismiss, with a note. Every decision is kept."""

import asyncio
from typing import Any

from src.exceptions import not_found
from src.services.managers import conn_mgr
from src.services.queries import flags as flag_queries


async def review_flag(flag_id: int, status: str, note: str) -> dict[str, Any]:
    try:
        flag = await asyncio.to_thread(flag_queries.review_flag, flag_id, status, note)
    except LookupError:
        raise not_found("flag") from None
    await conn_mgr.send({"type": "flag", "flag": flag})
    return flag
