"""Once a minute: close shifts past the end of operations, re-run the detectors on open shifts
(an ongoing stop keeps growing without new data) and tell consoles about silent phones."""

import asyncio
import logging

from sqlalchemy import select

from src.db import SessionLocal
from src.models import Device, Shift
from src.schemas import row
from src.services import processing
from src.services.live import hub

log = logging.getLogger(__name__)
INTERVAL_S = 60


def tick() -> list[dict]:
    messages: list[dict] = []
    now = processing.utcnow()
    with SessionLocal() as db:
        for shift in db.scalars(select(Shift).where(Shift.ended_at.is_(None))).all():
            end = processing.ops_end_for(shift)
            if now >= end:
                processing.close_shift(db, shift, end, "server")
                messages.append({"type": "shift", "shift": row(shift)})
            _, changed = processing.process_shift(db, shift)
            messages += [{"type": "flag", "flag": row(f)} for f in changed]
        for d in db.scalars(select(Device).where(Device.active.is_(True))):
            open_shift = db.scalar(
                select(Shift.id).where(Shift.device_id == d.id, Shift.ended_at.is_(None))
            )
            if open_shift and (
                d.last_seen_at is None or now - d.last_seen_at > processing.timedelta(minutes=5)
            ):
                messages.append(
                    {
                        "type": "stale",
                        "device_id": d.id,
                        "shift_id": open_shift,
                        "last_seen_at": d.last_seen_at,
                    }
                )
    return messages


async def run() -> None:
    while True:
        try:
            for m in await asyncio.to_thread(tick):
                await hub.send(m)
        except Exception:  # keep the loop alive; the next tick retries
            log.exception("scheduler tick failed")
        await asyncio.sleep(INTERVAL_S)
