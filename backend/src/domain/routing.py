"""Route plans: the length and drive time of a route's legs (ROUTERS_DELTA round 1, Q3).

Pure: a provider that calls a routing service lives in services/routing_service.py and answers
the same `RoutePlan`. The straight line is the fallback every provider falls back to.
"""

from dataclasses import asdict, dataclass
from typing import Any

from src.domain.geo import haversine_m

# Planning default P-1 (IMPLEMENTATION_PLAN step 1): town speed and time spent at a stop.
TOWN_SPEED_KMH = 25.0
DWELL_PER_STOP_S = 120


@dataclass(frozen=True)
class Leg:
    distance_m: int
    duration_s: int


@dataclass(frozen=True)
class RoutePlan:
    """`provider` names who measured the legs (`straight` is an estimate). `duration_s` is the
    drive time plus the time at each stop after the first."""

    provider: str
    legs: list[Leg]
    distance_m: int
    duration_s: int

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def straight_line_plan(
    stops: list[tuple[float, float]],
    speed_kmh: float = TOWN_SPEED_KMH,
    dwell_s: int = DWELL_PER_STOP_S,
) -> RoutePlan:
    """Legs between consecutive stops as the crow flies, at `speed_kmh`."""
    speed = speed_kmh / 3.6
    legs = []
    for (lat1, lng1), (lat2, lng2) in zip(stops, stops[1:], strict=False):
        d = haversine_m(lat1, lng1, lat2, lng2)
        legs.append(Leg(round(d), round(d / speed)))
    drive = sum(leg.duration_s for leg in legs)
    return RoutePlan(
        provider="straight",
        legs=legs,
        distance_m=sum(leg.distance_m for leg in legs),
        duration_s=drive + dwell_s * len(legs),
    )
