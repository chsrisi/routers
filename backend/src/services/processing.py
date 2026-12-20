"""Shift analysis: load a shift's data, run the pure detectors (domain/detect.py), save the
flags. Sync code: async callers go through asyncio.to_thread."""

from src.domain import detect
from src.services.queries import flags as flag_queries
from src.services.queries import tracking as tracking_queries


def process_shift(shift_id: int) -> tuple[detect.ShiftResult, list[dict]]:
    """Recompute everything for a shift; returns the result and the flags that are new or
    changed severity (for live alerts)."""
    result = detect.analyse(tracking_queries.load_shift_input(shift_id))
    return result, flag_queries.save_result(shift_id, result)
