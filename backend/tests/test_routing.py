"""domain/routing.py: the straight-line route plan (IMPLEMENTATION_PLAN T1.1, P-1)."""

import pytest

from src.domain.geo import haversine_m
from src.domain.routing import DWELL_PER_STOP_S, TOWN_SPEED_KMH, straight_line_plan

A, B, C = (-6.2, 106.8), (-6.21, 106.8), (-6.21, 106.81)


def test_legs_between_consecutive_stops():
    plan = straight_line_plan([A, B, C])
    assert plan.provider == "straight"
    assert len(plan.legs) == 2
    assert plan.legs[0].distance_m == round(haversine_m(*A, *B))
    assert plan.distance_m == sum(leg.distance_m for leg in plan.legs)


def test_duration_is_drive_time_at_town_speed_plus_the_stops():
    plan = straight_line_plan([A, B, C])
    leg = plan.legs[0]
    assert leg.duration_s == pytest.approx(leg.distance_m / (TOWN_SPEED_KMH / 3.6), abs=1)
    drive = sum(leg.duration_s for leg in plan.legs)
    assert plan.duration_s == drive + 2 * DWELL_PER_STOP_S


@pytest.mark.parametrize("stops", [[], [A]])
def test_no_legs_without_two_stops(stops):
    plan = straight_line_plan(stops)
    assert plan.legs == [] and plan.distance_m == 0 and plan.duration_s == 0


def test_as_dict_is_the_answer_shape():
    d = straight_line_plan([A, B]).as_dict()
    assert set(d) == {"provider", "legs", "distance_m", "duration_s"}
    assert set(d["legs"][0]) == {"distance_m", "duration_s"}
