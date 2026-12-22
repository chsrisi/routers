"""The routing interface (ROUTERS_DELTA round 1, Q3): the one place a provider is chosen.

Today: the straight line (domain/routing.py). Next (IMPLEMENTATION_PLAN T1.3): the Google Routes
API when a key is set, within a monthly call counter, falling back to the straight line on any
failure. Every answer names its provider.
"""

from typing import Any

from src.domain.routing import RoutePlan, straight_line_plan


def plan(stops: list[dict[str, Any]]) -> RoutePlan:
    return straight_line_plan([(s["lat"], s["lng"]) for s in stops])


def with_plan(route: dict[str, Any]) -> dict[str, Any]:
    """A route answer with its `plan`."""
    return route | {"plan": plan(route["stops"]).as_dict()}
