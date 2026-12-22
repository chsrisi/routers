"""Enrollment codes and the enroll limiter (QR_ENROLLMENT_SPEC §4.2), without a database."""

import random

import pytest

from src.domain import enrollment
from src.services.managers.enroll_limiter import EnrollLimiter


def test_new_codes_are_8_crockford_characters():
    rng = random.Random(1)
    for _ in range(50):
        code = enrollment.new_code(rng.choice)
        assert len(code) == 8 and set(code) <= set(enrollment.ALPHABET)
        assert not set(code) & set("ILOU")


@pytest.mark.parametrize(
    ("typed", "code"),
    [
        ("ABCD-1234", "ABCD1234"),
        (" abcd 1234 ", "ABCD1234"),
        ("abcd-i2l4", "ABCD1214"),  # I and L read as 1
        ("o0o0-o0o0", "00000000"),  # O read as 0
    ],
)
def test_typed_codes_are_normalised(typed, code):
    assert enrollment.normalise(typed) == code


@pytest.mark.parametrize("typed", ["", "ABCD-123", "ABCD-12345", "ABCD-123U", "rt-enroll:1:x:y"])
def test_text_that_cannot_be_a_code_is_refused(typed):
    assert enrollment.normalise(typed) is None


def test_qr_text_and_grouping():
    assert enrollment.qr_text("http://10.0.0.2:8090/", "ABCD1234") == (
        "rt-enroll:1:http://10.0.0.2:8090:ABCD1234"
    )
    assert enrollment.grouped("ABCD1234") == "ABCD-1234"


def test_the_limiter_allows_ten_tries_a_minute_per_ip():
    now = [0.0]
    limiter = EnrollLimiter(limit=10, window_s=60, clock=lambda: now[0])
    assert all(limiter.allow("1.2.3.4") for _ in range(10))
    assert not limiter.allow("1.2.3.4")
    assert limiter.allow("5.6.7.8")
    now[0] = 60.0
    assert limiter.allow("1.2.3.4")
