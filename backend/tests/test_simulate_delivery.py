"""scripts.simulate_delivery: the movement plan and the phone-like sending."""

import json
import random

import httpx
import pytest

from scripts.simulate_delivery import Fix, distance_m, move, plan, run

START = (-6.2, 106.82)


def test_move_and_distance_agree():
    north = move(*START, 1000, 0)
    east = move(*START, 1000, 90)
    assert distance_m(START, north) == pytest.approx(1000, rel=0.01)
    assert distance_m(START, east) == pytest.approx(1000, rel=0.01)
    assert north[1] == pytest.approx(START[1]) and east[0] == pytest.approx(START[0])


def test_plan_drives_waits_and_repeats_with_a_seed():
    fixes = list(plan(random.Random(7), START, stops=3, speed_kmh=36, dwell_s=60, fix_every_s=5))
    assert fixes == list(
        plan(random.Random(7), START, stops=3, speed_kmh=36, dwell_s=60, fix_every_s=5)
    )
    # Every drop-off is served, in order, and the run ends waiting at the last one.
    served = [f.stop for f in fixes if f.stop is not None]
    assert sorted(set(served)) == [1, 2, 3] and served == sorted(served)
    assert fixes[-1].stop == 3
    # Fixes are 5 s apart and never jump further than the fastest speed allows.
    for a, b in zip(fixes, fixes[1:], strict=False):
        assert b.offset_s - a.offset_s == 5
        assert distance_m((a.lat, a.lng), (b.lat, b.lng)) <= 10 * 1.3 * 5 + 10
    # While waiting the van stays within a few metres of the drop-off.
    for n in (1, 2, 3):
        at = [(f.lat, f.lng) for f in fixes if f.stop == n]
        assert all(distance_m(at[0], p) < 10 for p in at)
        assert all(f.speed == 0 for f in fixes if f.stop == n)


def test_dwell_is_about_the_asked_time():
    fixes = list(plan(random.Random(1), START, stops=1, dwell_s=100, fix_every_s=5))
    waiting = sum(5 for f in fixes if f.stop == 1)
    assert 70 <= waiting <= 135


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_run_starts_a_shift_batches_in_real_time_and_beats_every_minute():
    calls: list[tuple[str, dict]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content or b"{}")
        calls.append((request.url.path, body))
        if request.url.path == "/api/device/shift/start":
            return httpx.Response(200, json={"shift": {"id": 4}})
        return httpx.Response(
            200,
            json={
                "points": len(body["points"]),
                "heartbeats": len(body["heartbeats"]),
                "events": len(body["events"]),
                "dropped_points": 0,
                "shifts": [4],
            },
        )

    clock = FakeClock()
    fixes = [Fix(5.0 * i, -6.2, 106.82 + i * 1e-4, 8.0, 90.0, None) for i in range(1, 37)]
    with httpx.Client(base_url="http://sim", transport=httpx.MockTransport(handler)) as c:
        sent = run(
            c,
            "rt_1.x",
            iter(fixes),
            upload_every_s=10,
            sleep=clock.sleep,
            clock=clock,
            say=lambda _: None,
        )
    assert calls[0][0] == "/api/device/shift/start"
    batches = [b for p, b in calls if p == "/api/device/ingest"]
    assert sent["points"] == 36 and sum(len(b["points"]) for b in batches) == 36
    assert len(batches) == 18  # one every 10 s over 180 s
    assert clock.t == pytest.approx(180.0)  # waited in real time
    assert sent["heartbeats"] == 4  # one at the start, then every minute
    assert batches[0]["events"][0]["kind"] == "service_start"
