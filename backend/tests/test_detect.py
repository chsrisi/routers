from datetime import UTC, datetime, timedelta

from src.services import detect
from src.services.detect import HB, P, Area, Ev, ShiftInput

T0 = datetime(2026, 12, 20, 1, 0, tzinfo=UTC)  # 08:00 WIB
DEPOT = Area(1, "Depot warehouse", -6.2000, 106.8000, 100, "depot", watched=True, max_dwell_min=20)
OPS = Area(2, "Operations", -6.2100, 106.8150, 100, "operations")


def m(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def drive(lat0, lng0, lat1, lng1, t0, t1, every_s=10):
    n = int((t1 - t0) * 60 / every_s)
    return [
        P(m(t0 + i * every_s / 60), lat0 + (lat1 - lat0) * i / n, lng0 + (lng1 - lng0) * i / n, 8)
        for i in range(n + 1)
    ]


def still(lat, lng, t0, t1, every_s=60):
    n = int((t1 - t0) * 60 / every_s)
    return [P(m(t0 + i * every_s / 60), lat, lng, 10) for i in range(n + 1)]


def hbs(t0, t1, **kw):
    return [
        HB(
            m(t),
            battery=80,
            charging=False,
            gps_enabled=True,
            location_permission="always",
            received_at=m(t),
            **kw,
        )
        for t in range(t0, t1 + 1)
    ]


def inp(points, heartbeats=None, events=None, ended=None, now=None, **kw):
    return ShiftInput(
        started_at=T0,
        ended_at=ended,
        points=points,
        heartbeats=heartbeats if heartbeats is not None else hbs(0, 120),
        events=events or [],
        places=kw.pop("places", [DEPOT, OPS]),
        checkpoints=kw.pop("checkpoints", []),
        photo_kinds=kw.pop("photo_kinds", {"start_odo", "start_fuel"}),
        start_odo_km=kw.pop("start_odo_km", None),
        end_odo_km=kw.pop("end_odo_km", None),
        now=now or m(120),
    )


def kinds(res):
    return sorted(f.kind for f in res.flags)


def test_stop_at_known_place_is_not_flagged_but_watched_visit_is_logged():
    pts = still(DEPOT.lat, DEPOT.lng, 0, 15) + drive(
        DEPOT.lat, DEPOT.lng, OPS.lat, OPS.lng, 15.5, 30
    )
    res = detect.analyse(inp(pts))
    assert res.stops[0].classification == "place"
    assert "unexplained_stop" not in kinds(res)
    visit = next(f for f in res.flags if f.kind == "watched_visit")
    assert visit.severity == "info" and "Depot warehouse" in visit.title


def test_long_dwell_at_watched_place_warns():
    pts = still(DEPOT.lat, DEPOT.lng, 0, 40) + drive(
        DEPOT.lat, DEPOT.lng, OPS.lat, OPS.lng, 40.5, 55
    )
    res = detect.analyse(inp(pts))
    visit = next(f for f in res.flags if f.kind == "watched_visit")
    assert visit.severity == "warn"


def test_unexplained_stop_severity_and_reason():
    mid = (-6.2050, 106.8300)  # nowhere known
    pts = (
        drive(DEPOT.lat, DEPOT.lng, *mid, 0, 10)
        + still(*mid, 10.5, 45)
        + drive(*mid, OPS.lat, OPS.lng, 45.5, 60)
    )
    res = detect.analyse(inp(pts))
    f = next(f for f in res.flags if f.kind == "unexplained_stop")
    assert f.severity == "high"  # 34 min
    assert "no reason" in f.title
    ev = Ev(m(20), "stop_reason", {"reason": "traffic", "since": m(11).isoformat()})
    res = detect.analyse(inp(pts, events=[ev]))
    f = next(f for f in res.flags if f.kind == "unexplained_stop")
    assert f.detail["reason"] == "traffic"
    assert (
        abs((f.t_start - m(10.5)).total_seconds()) < 60 and f.key == f"stop:{f.t_start.isoformat()}"
    )


def test_short_stop_is_not_flagged():
    mid = (-6.2050, 106.8300)
    pts = (
        drive(DEPOT.lat, DEPOT.lng, *mid, 0, 10)
        + still(*mid, 10.5, 16)
        + drive(*mid, OPS.lat, OPS.lng, 16.5, 30)
    )
    assert "unexplained_stop" not in kinds(detect.analyse(inp(pts)))


def test_ongoing_stop_extends_to_last_heartbeat():
    mid = (-6.2050, 106.8300)
    pts = drive(DEPOT.lat, DEPOT.lng, *mid, 0, 10) + still(*mid, 10.5, 14)
    res = detect.analyse(inp(pts, heartbeats=hbs(0, 40), now=m(40)))
    f = next(f for f in res.flags if f.kind == "unexplained_stop")
    assert f.t_end is None and f.detail["ongoing"] and f.detail["minutes"] >= 29


def test_heartbeat_gap_is_app_not_running_or_phone_off():
    pts = still(OPS.lat, OPS.lng, 0, 120)
    beats = hbs(0, 30) + hbs(50, 120)
    assert "app_not_running" in kinds(detect.analyse(inp(pts, heartbeats=beats)))
    res = detect.analyse(inp(pts, heartbeats=beats, events=[Ev(m(49), "boot")]))
    assert "phone_off" in kinds(res)


def test_gps_off_mock_and_tracking_stopped():
    pts = still(OPS.lat, OPS.lng, 0, 120)
    pts[5].is_mock = True
    beats = hbs(0, 120)
    for h in beats[30:40]:
        h.gps_enabled = False
    res = detect.analyse(inp(pts, heartbeats=beats, events=[Ev(m(60), "service_stop")]))
    k = kinds(res)
    assert {"gps_off", "mock_location", "tracking_stopped"} <= set(k)


def test_offline_period_is_info_not_a_gap():
    pts = still(OPS.lat, OPS.lng, 0, 120)
    beats = hbs(0, 120)
    for h in beats[20:50]:
        h.received_at = m(51)
    res = detect.analyse(inp(pts, heartbeats=beats))
    assert "offline" in kinds(res) and "app_not_running" not in kinds(res)


def test_missing_photos_and_odometer_mismatch():
    pts = drive(DEPOT.lat, DEPOT.lng, OPS.lat, OPS.lng, 0, 20)  # ~2 km
    res = detect.analyse(
        inp(pts, photo_kinds=set(), ended=m(120), start_odo_km=1000, end_odo_km=1030)
    )
    k = kinds(res)
    assert k.count("missing_photo") == 2 and "odo_mismatch" in k


def test_gps_km_ignores_jumps_and_bad_accuracy():
    pts = drive(DEPOT.lat, DEPOT.lng, OPS.lat, OPS.lng, 0, 20)
    clean = detect.distance_km(detect.good_points(pts))
    pts.insert(10, P(m(1.68), -7.0, 107.0, 8))  # 100 km away: noise
    pts.insert(20, P(m(3.34), -6.3, 106.9, 500))  # terrible accuracy
    assert abs(detect.distance_km(detect.good_points(pts)) - clean) < 0.01
    assert 1.5 < clean < 2.5


def test_route_checkpoints_visit_order_missed_and_confirm_outside():
    a = Area(11, "Cust A", -6.2020, 106.8050, 60, "checkpoint", seq=1)
    b = Area(12, "Cust B", -6.2060, 106.8100, 60, "checkpoint", seq=2)
    c = Area(13, "Cust C", -6.2300, 106.8400, 60, "checkpoint", seq=3)
    pts = (
        drive(DEPOT.lat, DEPOT.lng, b.lat, b.lng, 0, 10)
        + still(b.lat, b.lng, 10.5, 15)
        + drive(b.lat, b.lng, a.lat, a.lng, 15.5, 25)
        + still(a.lat, a.lng, 25.5, 30)
    )
    confirm = Ev(m(40), "checkpoint_confirm", {"route_stop_id": 13, "lat": a.lat, "lng": a.lng})
    res = detect.analyse(inp(pts, checkpoints=[a, b, c], events=[confirm], ended=m(120)))
    k = kinds(res)
    assert "checkpoint_order" in k and "checkpoint_outside" in k
    assert [cp["status"] for cp in res.checkpoints] == ["visited", "visited", "confirmed"]
    assert res.stops[0].classification == "checkpoint"


def test_reason_goes_to_the_stop_it_names_not_the_previous_one():
    mid = (-6.2050, 106.8300)
    pts = still(DEPOT.lat, DEPOT.lng, 0, 24) + still(*mid, 25, 59)
    ev = Ev(m(40), "stop_reason", {"reason": "meal", "since": m(26).isoformat()})
    res = detect.analyse(inp(pts, events=[ev]))
    assert [s.reason for s in res.stops] == [None, "meal"]


def test_app_not_running_is_not_also_a_no_fix_gap():
    pts = still(OPS.lat, OPS.lng, 0, 30) + still(OPS.lat, OPS.lng, 45, 120)
    beats = hbs(0, 30) + hbs(45, 120)
    k = kinds(detect.analyse(inp(pts, heartbeats=beats)))
    assert "app_not_running" in k and "no_fix" not in k


def test_titles_use_local_time():
    pts = still(DEPOT.lat, DEPOT.lng, 0, 15) + drive(
        DEPOT.lat, DEPOT.lng, OPS.lat, OPS.lng, 15.5, 30
    )
    visit = next(f for f in detect.analyse(inp(pts)).flags if f.kind == "watched_visit")
    assert "(left 08:1" in visit.title  # 01:1x UTC, shown in Asia/Jakarta
