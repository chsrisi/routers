"""Slow database work runs off the event loop (docs/ARCHITECTURE.md, as in order-checker): an
async route or service must call its blocking queries through asyncio.to_thread."""

import asyncio
import inspect
import time
from datetime import UTC, datetime
from types import SimpleNamespace

from src.services import flag_service, processing, tracking_service
from src.services.queries import photos as photo_queries
from src.services.queries import shifts as shift_queries
from src.services.queries import tracking as tracking_queries


async def _ticks_during(coro, window=0.3):
    """Count event-loop ticks while ``coro`` runs; a blocked loop yields ~0."""
    ticks = 0
    done = False

    async def ticker():
        nonlocal ticks
        while not done:
            await asyncio.sleep(0.01)
            ticks += 1

    t = asyncio.create_task(ticker())
    try:
        result = await coro
    finally:
        done = True
        await t
    return result, ticks


def _slow(result):
    def fn(*_a, **_kw):
        time.sleep(0.3)
        return result

    return fn


DEVICE = SimpleNamespace(id=1, name="Ops phone", driver_name="Driver")


async def test_ingest_does_not_block_the_loop(monkeypatch):
    stored = {"counts": {"shifts": []}, "last_point": {}, "last_heartbeat": {}, "points": []}
    monkeypatch.setattr(tracking_queries, "store_batch", _slow(stored))
    result, ticks = await _ticks_during(tracking_service.ingest(DEVICE, {}))  # ty: ignore[invalid-argument-type]
    assert result == stored["counts"]
    assert ticks >= 10


async def test_shift_start_does_not_block_the_loop(monkeypatch):
    monkeypatch.setattr(shift_queries, "open_shift", _slow({"id": 1, "summary": None}))
    monkeypatch.setattr(tracking_service, "today", _slow({"shift": None}))
    _, ticks = await _ticks_during(tracking_service.start_shift(DEVICE, None, True))  # ty: ignore[invalid-argument-type]
    assert ticks >= 10


async def test_photo_lookup_does_not_block_the_loop(monkeypatch):
    monkeypatch.setattr(photo_queries, "photo_id_for_client", _slow(7))
    result, ticks = await _ticks_during(
        tracking_service.upload_photo(
            DEVICE,  # ty: ignore[invalid-argument-type]
            b"",
            client_id="c",
            kind="proof",
            t=datetime.now(UTC),
            value=None,
            lat=None,
            lng=None,
        )
    )
    assert result == {"id": 7, "duplicate": True}
    assert ticks >= 10


async def test_flag_review_does_not_block_the_loop(monkeypatch):
    from src.services.queries import flags as flag_queries

    monkeypatch.setattr(flag_queries, "review_flag", _slow({"id": 3}))
    result, ticks = await _ticks_during(flag_service.review_flag(3, "dismissed", ""))
    assert result == {"id": 3}
    assert ticks >= 10


def test_processing_is_sync():
    """process_shift is called from threads (to_thread, the scheduler), never awaited."""
    assert not inspect.iscoroutinefunction(processing.process_shift)
