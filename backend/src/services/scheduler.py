"""Once a minute: close shifts past the end of operations, re-run the detectors on open shifts
(an ongoing stop keeps growing without new data), tell consoles about silent phones, and remove
expired console sessions; then recheck order-checker's sessions (plan T2.4)."""

import asyncio
import logging
from datetime import timedelta

from src.services import auth_service, processing
from src.services.managers import conn_mgr
from src.services.queries import devices as device_queries
from src.services.queries import sessions as session_queries
from src.services.queries import shifts as shift_queries
from src.timezone import ops_end_on, utcnow

log = logging.getLogger(__name__)
INTERVAL_S = 60
SILENT_AFTER = timedelta(minutes=5)


def tick() -> list[dict]:
    messages: list[dict] = []
    now = utcnow()
    for shift in shift_queries.open_shifts():
        end = ops_end_on(shift["day"])
        if now >= end:
            closed = shift_queries.close_shift(shift["id"], end, "server")
            messages.append({"type": "shift", "shift": closed})
        _, changed = processing.process_shift(shift["id"])
        messages += [{"type": "flag", "flag": f} for f in changed]
    for d, open_shift in device_queries.devices_with_open_shift():
        if not d["active"] or open_shift is None:
            continue
        if d["last_seen_at"] is None or now - d["last_seen_at"] > SILENT_AFTER:
            messages.append(
                {
                    "type": "stale",
                    "device_id": d["id"],
                    "shift_id": open_shift["id"],
                    "last_seen_at": d["last_seen_at"],
                }
            )
    session_queries.delete_expired(now)
    return messages


async def run() -> None:
    while True:
        try:
            for m in await asyncio.to_thread(tick):
                await conn_mgr.send(m)
        except Exception:  # keep the loop alive; the next tick retries
            log.exception("scheduler tick failed")
        try:
            await auth_service.end_oc_sessions_that_ended()
        except Exception:
            log.exception("order-checker session recheck failed")
        await asyncio.sleep(INTERVAL_S)
