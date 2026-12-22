"""Pure detectors: given one shift's data, compute stops, place visits, checkpoint status,
GPS km and flags. No database here, so all of it is unit-tested directly.

The whole shift is recomputed every time (a day of one van is a few thousand points), so late
buffered data is handled for free. Flag keys are stable (`kind:<start time>` and the like), so
the upsert keeps a flag's review across recomputes.

Thresholds are the spec's working defaults (ROUTERS_SPEC §4); tune them in `Thresholds`."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from src.config import settings
from src.domain.geo import haversine_m


@dataclass(frozen=True)
class Thresholds:
    max_accuracy_m: float = 60.0  # fixes worse than this are ignored for stops and km
    stop_radius_m: float = 60.0
    stop_min: timedelta = timedelta(minutes=3)
    unexplained_warn: timedelta = timedelta(minutes=10)
    unexplained_high: timedelta = timedelta(minutes=30)
    heartbeat_gap: timedelta = timedelta(minutes=5)
    no_fix_gap: timedelta = timedelta(minutes=10)
    offline_info: timedelta = timedelta(minutes=10)  # data that arrived this late
    max_speed_kmh: float = 160.0  # jumps faster than this are GPS noise, not km
    low_battery: int = 15
    start_photo_grace: timedelta = timedelta(minutes=30)
    odo_diff_ratio: float = 0.10
    odo_diff_km: float = 3.0


T = Thresholds()


@dataclass
class P:
    t: datetime
    lat: float
    lng: float
    accuracy: float | None = None
    speed: float | None = None
    is_mock: bool = False
    received_at: datetime | None = None


@dataclass
class HB:
    t: datetime
    battery: int | None = None
    charging: bool | None = None
    gps_enabled: bool | None = None
    location_permission: str | None = None
    received_at: datetime | None = None


@dataclass
class Ev:
    t: datetime
    kind: str
    detail: dict = field(default_factory=dict)


@dataclass
class Area:
    """A circle to check against: a known place or a route checkpoint."""

    id: int
    name: str
    lat: float
    lng: float
    radius_m: float
    kind: str = "other"
    watched: bool = False
    max_dwell_min: int | None = None
    seq: int | None = None  # route checkpoints only

    def contains(self, lat: float, lng: float, slack_m: float = 0) -> bool:
        return haversine_m(self.lat, self.lng, lat, lng) <= self.radius_m + slack_m


@dataclass
class Stop:
    start: datetime
    end: datetime
    lat: float
    lng: float
    ongoing: bool
    n: int
    classification: str = "unexplained"  # checkpoint | place | unexplained
    area_name: str | None = None
    place_id: int | None = None
    route_stop_id: int | None = None
    reason: str | None = None
    reason_note: str | None = None

    @property
    def duration(self) -> timedelta:
        return self.end - self.start


@dataclass
class Visit:
    area: Area
    enter: datetime
    exit: datetime
    inside_now: bool

    @property
    def duration(self) -> timedelta:
        return self.exit - self.enter


@dataclass
class FlagOut:
    key: str
    kind: str
    severity: str
    t_start: datetime
    t_end: datetime | None
    title: str
    detail: dict[str, Any] = field(default_factory=dict)
    lat: float | None = None
    lng: float | None = None


@dataclass
class ShiftInput:
    started_at: datetime
    ended_at: datetime | None
    points: list[P]
    heartbeats: list[HB]
    events: list[Ev]
    places: list[Area]
    checkpoints: list[Area]
    photo_kinds: set[str]
    start_odo_km: float | None
    end_odo_km: float | None
    now: datetime


@dataclass
class ShiftResult:
    stops: list[Stop]
    visits: list[Visit]
    checkpoints: list[dict]
    gps_km: float
    flags: list[FlagOut]
    summary: dict[str, Any]


def _mins(d: timedelta) -> int:
    return int(d.total_seconds() // 60)


def _hhmm(t: datetime) -> str:
    """Local time of the operations, for flag titles."""
    return t.astimezone(settings.tz).strftime("%H:%M")


def good_points(points: list[P], th: Thresholds = T) -> list[P]:
    """Accurate, non-mock fixes in time order, without impossible jumps."""
    out: list[P] = []
    for p in sorted(points, key=lambda p: p.t):
        if p.is_mock or (p.accuracy is not None and p.accuracy > th.max_accuracy_m):
            continue
        if out:
            prev = out[-1]
            dt = (p.t - prev.t).total_seconds()
            if dt <= 0:
                continue
            kmh = haversine_m(prev.lat, prev.lng, p.lat, p.lng) / dt * 3.6
            if kmh > th.max_speed_kmh:
                continue
        out.append(p)
    return out


def distance_km(points: list[P]) -> float:
    return (
        sum(
            haversine_m(a.lat, a.lng, b.lat, b.lng)
            for a, b in zip(points, points[1:], strict=False)
        )
        / 1000
    )


def find_stops(points: list[P], ongoing_open: bool, th: Thresholds = T) -> list[Stop]:
    """Dwell detection: a run of fixes that stay within `stop_radius_m` of their running
    centroid for at least `stop_min`. The phone samples slowly while still, so a stop can be
    a handful of points minutes apart."""
    stops: list[Stop] = []
    i = 0
    n = len(points)
    while i < n:
        clat, clng, cnt = points[i].lat, points[i].lng, 1
        j = i + 1
        while j < n and haversine_m(clat, clng, points[j].lat, points[j].lng) <= th.stop_radius_m:
            cnt += 1
            clat += (points[j].lat - clat) / cnt
            clng += (points[j].lng - clng) / cnt
            j += 1
        start, end = points[i].t, points[j - 1].t
        if end - start >= th.stop_min:
            stops.append(Stop(start, end, clat, clng, ongoing=ongoing_open and j == n, n=cnt))
            i = j
        else:
            i += 1
    return stops


def find_visits(points: list[P], areas: list[Area], is_last_open: bool) -> list[Visit]:
    """Enter/exit times per area, from the fixes inside it (passing through counts too)."""
    visits: list[Visit] = []
    for area in areas:
        current: Visit | None = None
        last_inside: datetime | None = None
        for p in points:
            if area.contains(p.lat, p.lng):
                if current is None:
                    current = Visit(area, p.t, p.t, False)
                current.exit = p.t
                last_inside = p.t
            elif current is not None:
                visits.append(current)
                current = None
        if current is not None:
            current.inside_now = is_last_open and last_inside == points[-1].t
            visits.append(current)
    return sorted(visits, key=lambda v: v.enter)


def classify_stops(stops: list[Stop], places: list[Area], checkpoints: list[Area]) -> None:
    for s in stops:
        cp = next((c for c in checkpoints if c.contains(s.lat, s.lng, 20)), None)
        if cp:
            s.classification, s.area_name, s.route_stop_id = "checkpoint", cp.name, cp.id
            continue
        pl = next((a for a in places if a.contains(s.lat, s.lng, 20)), None)
        if pl:
            s.classification, s.area_name, s.place_id = "place", pl.name, pl.id
            continue
        s.classification = "unexplained"


def attach_reasons(stops: list[Stop], events: list[Ev]) -> None:
    """A `stop_reason` event from the phone explains the stop nearest in time to when the phone
    believes the stop began (detail.since), within 5 minutes; unexplained stops win ties."""
    slack = timedelta(minutes=5)
    for e in events:
        if e.kind != "stop_reason":
            continue
        since = e.detail.get("since")
        t0 = datetime.fromisoformat(since) if since else e.t

        def gap(s: Stop) -> timedelta:
            return max(s.start - t0, t0 - s.end, timedelta())

        near = [s for s in stops if gap(s) <= slack]
        if not near:
            continue
        best = min(near, key=lambda s: (gap(s), s.classification != "unexplained"))
        best.reason = e.detail.get("reason")
        best.reason_note = e.detail.get("note")


def checkpoint_status(
    checkpoints: list[Area], visits: list[Visit], events: list[Ev], points: list[P]
) -> list[dict]:
    out = []
    confirms = {e.detail.get("route_stop_id"): e for e in events if e.kind == "checkpoint_confirm"}
    for cp in sorted(checkpoints, key=lambda c: c.seq or 0):
        vs = [v for v in visits if v.area is cp]
        confirm = confirms.get(cp.id)
        confirm_inside = None
        if confirm is not None:
            lat, lng = confirm.detail.get("lat"), confirm.detail.get("lng")
            if lat is not None and lng is not None:
                confirm_inside = cp.contains(lat, lng, 50)
        out.append(
            {
                "route_stop_id": cp.id,
                "seq": cp.seq,
                "name": cp.name,
                "arrived_at": vs[0].enter.isoformat() if vs else None,
                "left_at": vs[-1].exit.isoformat() if vs and not vs[-1].inside_now else None,
                "dwell_min": _mins(sum((v.duration for v in vs), timedelta())) if vs else None,
                "confirmed_at": confirm.t.isoformat() if confirm else None,
                "confirm_inside": confirm_inside,
                "status": "visited" if vs else ("confirmed" if confirm else "pending"),
            }
        )
    return out


def _gaps(times: list[datetime], start: datetime, end: datetime, gap: timedelta):
    """Intervals longer than `gap` with no timestamp, between start and end."""
    edges = [start, *sorted(times), end]
    for a, b in zip(edges, edges[1:], strict=False):
        if b - a > gap:
            yield a, b


def _spans(hbs: list[HB], pred) -> list[tuple[datetime, datetime]]:
    spans, cur = [], None
    for h in hbs:
        if pred(h):
            cur = (cur[0], h.t) if cur else (h.t, h.t)
        elif cur:
            spans.append((cur[0], h.t))
            cur = None
    if cur:
        spans.append(cur)
    return spans


def analyse(inp: ShiftInput, th: Thresholds = T) -> ShiftResult:
    is_open = inp.ended_at is None
    end = inp.ended_at or inp.now
    pts = good_points(inp.points, th)
    flags: list[FlagOut] = []

    stops = find_stops(pts, is_open, th)
    if is_open and stops and stops[-1].ongoing:
        # The phone samples every minute while still: an ongoing stop lasts until "now" as
        # long as the phone is alive (last heartbeat), not just until the last stored fix.
        last_alive = max([h.t for h in inp.heartbeats] + [stops[-1].end])
        stops[-1].end = max(stops[-1].end, min(last_alive, inp.now))
    classify_stops(stops, inp.places, inp.checkpoints)
    attach_reasons(stops, inp.events)
    visits = find_visits(pts, inp.places + inp.checkpoints, is_open) if pts else []
    checkpoints = checkpoint_status(inp.checkpoints, visits, inp.events, pts)
    km = distance_km(pts)

    # --- stops -------------------------------------------------------------------------
    for s in stops:
        if s.classification != "unexplained" or s.duration < th.unexplained_warn:
            continue
        sev = "high" if s.duration >= th.unexplained_high else "warn"
        reason = f" · driver: {s.reason}" if s.reason else " · no reason given"
        flags.append(
            FlagOut(
                key=f"stop:{s.start.isoformat()}",
                kind="unexplained_stop",
                severity=sev,
                t_start=s.start,
                t_end=None if s.ongoing else s.end,
                title=f"Unexplained stop {_mins(s.duration)} min{' (ongoing)' if s.ongoing else ''}"
                + reason,
                detail={
                    "minutes": _mins(s.duration),
                    "reason": s.reason,
                    "note": s.reason_note,
                    "ongoing": s.ongoing,
                },
                lat=s.lat,
                lng=s.lng,
            )
        )

    # --- watched places (the suspected warehouses) ---------------------------------------
    for v in visits:
        a = v.area
        if a.seq is not None or not a.watched:
            continue
        over = a.max_dwell_min is not None and v.duration > timedelta(minutes=a.max_dwell_min)
        state = "inside now" if v.inside_now else f"left {_hhmm(v.exit)}"
        flags.append(
            FlagOut(
                key=f"visit:{a.id}:{v.enter.isoformat()}",
                kind="watched_visit",
                severity="warn" if over else "info",
                t_start=v.enter,
                t_end=None if v.inside_now else v.exit,
                title=f"At {a.name} {_mins(v.duration)} min ({state})"
                + (f" · over {a.max_dwell_min} min" if over else ""),
                detail={"place_id": a.id, "minutes": _mins(v.duration), "over": over},
                lat=a.lat,
                lng=a.lng,
            )
        )

    # --- phone health: heartbeats ---------------------------------------------------------
    hbs = sorted(inp.heartbeats, key=lambda h: h.t)
    boots = [e.t for e in inp.events if e.kind == "boot"]
    # The last minutes of an open shift are not a gap yet (the live watchdog covers them).
    gap_end = end if not is_open else max([h.t for h in hbs] + [inp.started_at])
    for a, b in _gaps([h.t for h in hbs], inp.started_at, gap_end, th.heartbeat_gap):
        rebooted = any(a <= t <= b for t in boots)
        flags.append(
            FlagOut(
                key=f"hb_gap:{a.isoformat()}",
                kind="phone_off" if rebooted else "app_not_running",
                severity="high",
                t_start=a,
                t_end=b,
                title=(
                    f"Phone off / rebooted {_mins(b - a)} min"
                    if rebooted
                    else f"Tracking app not running {_mins(b - a)} min"
                ),
                detail={"minutes": _mins(b - a)},
            )
        )
    for a, b in _spans(hbs, lambda h: h.gps_enabled is False):
        flags.append(
            FlagOut(
                key=f"gps_off:{a.isoformat()}",
                kind="gps_off",
                severity="high",
                t_start=a,
                t_end=b,
                title=f"GPS switched off {max(1, _mins(b - a))} min",
            )
        )
    for a, b in _spans(hbs, lambda h: h.location_permission not in (None, "always")):
        flags.append(
            FlagOut(
                key=f"perm:{a.isoformat()}",
                kind="permission_lost",
                severity="high",
                t_start=a,
                t_end=b,
                title="Location permission not 'Allow all the time'",
            )
        )
    for a, b in _spans(
        hbs, lambda h: h.battery is not None and h.battery < th.low_battery and not h.charging
    ):
        flags.append(
            FlagOut(
                key=f"battery:{a.isoformat()}",
                kind="low_battery",
                severity="info",
                t_start=a,
                t_end=b,
                title=f"Battery below {th.low_battery}% and not charging",
            )
        )
    # Heartbeats that reached the server much later than they were written: no network.
    for a, b in _spans(
        hbs,
        lambda h: h.received_at is not None and h.received_at - h.t > th.offline_info,
    ):
        if b - a >= th.offline_info:
            flags.append(
                FlagOut(
                    key=f"offline:{a.isoformat()}",
                    kind="offline",
                    severity="info",
                    t_start=a,
                    t_end=b,
                    title=f"No network {_mins(b - a)} min (data arrived later)",
                )
            )

    # --- GPS: no fix while the app ran, fake location ---------------------------------------
    alive = [h.t for h in hbs if h.gps_enabled is not False]
    if pts and alive:
        hb_end = max(alive)
        for a, b in _gaps([p.t for p in pts], inp.started_at, min(end, hb_end), th.no_fix_gap):
            # Only when the app ran inside the gap (a gap in heartbeats is its own flag).
            if any(a < t < b for t in alive):
                flags.append(
                    FlagOut(
                        key=f"no_fix:{a.isoformat()}",
                        kind="no_fix",
                        severity="info",
                        t_start=a,
                        t_end=b,
                        title=f"No GPS fix {_mins(b - a)} min while the app ran",
                    )
                )
    mocks = sorted(
        [p.t for p in inp.points if p.is_mock]
        + [e.t for e in inp.events if e.kind == "mock_location"]
    )
    if mocks:
        flags.append(
            FlagOut(
                key="mock",
                kind="mock_location",
                severity="high",
                t_start=mocks[0],
                t_end=mocks[-1],
                title=f"Fake (mock) location detected ({len(mocks)}×)",
            )
        )
    for e in inp.events:
        if e.kind == "service_stop" and not e.detail.get("shift_end"):
            flags.append(
                FlagOut(
                    key=f"svc_stop:{e.t.isoformat()}",
                    kind="tracking_stopped",
                    severity="high",
                    t_start=e.t,
                    t_end=None,
                    title="Tracking stopped during the shift",
                    detail=e.detail,
                )
            )

    # --- photos and odometer ---------------------------------------------------------------
    if inp.now - inp.started_at > th.start_photo_grace:
        missing = [k for k in ("start_odo", "start_fuel") if k not in inp.photo_kinds]
        if missing:
            flags.append(
                FlagOut(
                    key="photos:start",
                    kind="missing_photo",
                    severity="warn",
                    t_start=inp.started_at,
                    t_end=None,
                    title="Missing start photo: " + ", ".join(missing),
                )
            )
    if not is_open:
        missing = [k for k in ("end_odo", "end_fuel") if k not in inp.photo_kinds]
        if missing:
            flags.append(
                FlagOut(
                    key="photos:end",
                    kind="missing_photo",
                    severity="warn",
                    t_start=end,
                    t_end=None,
                    title="Missing end photo: " + ", ".join(missing),
                )
            )
    odo_km = None
    if inp.start_odo_km is not None and inp.end_odo_km is not None:
        odo_km = inp.end_odo_km - inp.start_odo_km
        diff = abs(odo_km - km)
        if odo_km < 0 or (diff > th.odo_diff_km and diff > th.odo_diff_ratio * max(km, 1)):
            flags.append(
                FlagOut(
                    key="odo_vs_gps",
                    kind="odo_mismatch",
                    severity="warn",
                    t_start=inp.started_at,
                    t_end=end,
                    title=f"Odometer {odo_km:.1f} km vs GPS {km:.1f} km",
                    detail={"odo_km": round(odo_km, 1), "gps_km": round(km, 1)},
                )
            )

    # --- route -----------------------------------------------------------------------------
    for c in checkpoints:
        if c["confirm_inside"] is False:
            flags.append(
                FlagOut(
                    key=f"cp_confirm:{c['route_stop_id']}",
                    kind="checkpoint_outside",
                    severity="warn",
                    t_start=datetime.fromisoformat(c["confirmed_at"]),
                    t_end=None,
                    title=f"Checkpoint '{c['name']}' confirmed away from it",
                )
            )
        if not is_open and c["status"] == "pending":
            flags.append(
                FlagOut(
                    key=f"cp_missed:{c['route_stop_id']}",
                    kind="checkpoint_missed",
                    severity="warn",
                    t_start=end,
                    t_end=None,
                    title=f"Checkpoint '{c['name']}' not visited",
                )
            )
    visited = [c for c in checkpoints if c["arrived_at"]]
    order = [c["seq"] for c in sorted(visited, key=lambda c: c["arrived_at"])]
    if order != sorted(order):
        flags.append(
            FlagOut(
                key="cp_order",
                kind="checkpoint_order",
                severity="info",
                t_start=inp.started_at,
                t_end=None,
                title="Checkpoints visited out of the planned order",
                detail={"order": order},
            )
        )

    stop_time = {
        k: _mins(sum((s.duration for s in stops if s.classification == k), timedelta()))
        for k in ("checkpoint", "place", "unexplained")
    }
    summary = {
        "gps_km": round(km, 2),
        "odo_km": round(odo_km, 1) if odo_km is not None else None,
        "points": len(inp.points),
        "good_points": len(pts),
        "stops": len(stops),
        "stop_minutes": stop_time,
        "duration_min": _mins(end - inp.started_at),
        "checkpoints_done": sum(1 for c in checkpoints if c["status"] != "pending"),
        "checkpoints_total": len(checkpoints),
    }
    return ShiftResult(stops, visits, checkpoints, km, flags, summary)
