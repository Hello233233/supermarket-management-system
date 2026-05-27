from __future__ import annotations

from datetime import date
from random import Random

import pytest

from app.services.stock_service import StockService
from scripts.seed_realistic_data import (
    build_order_times,
    generate_shelf_location,
    month_window,
    resolve_scale_profile,
    validate_shelf_locations,
)


def test_large_scale_profile_matches_design_targets():
    profile = resolve_scale_profile("large")

    assert profile.staff == 20
    assert profile.suppliers == 40
    assert profile.products == 500
    assert profile.batches == 1500
    assert profile.members == 3000
    assert profile.promotions == 50
    assert profile.orders == 20000
    assert profile.min_system_logs == 5000


def test_generate_shelf_location_uses_current_stock_service_rules():
    rng = Random(20260527)
    locations = [generate_shelf_location(rng) for _ in range(500)]

    assert all(StockService.normalize_shelf_location(item) == item for item in locations)
    summary = validate_shelf_locations(locations)
    assert summary.total == 500
    assert summary.valid == 500
    assert summary.invalid == 0


@pytest.mark.parametrize(
    "bad_location",
    ["ABC-03-02", "A-123456-23344", "Z-01-01", "A-31-01", "A-01-08"],
)
def test_validate_shelf_locations_counts_invalid_values(bad_location):
    summary = validate_shelf_locations(["A-01-01", bad_location])

    assert summary.total == 2
    assert summary.valid == 1
    assert summary.invalid == 1


def test_month_window_covers_twelve_calendar_months_through_as_of():
    start, end = month_window(date(2026, 5, 27))

    assert start == date(2025, 6, 1)
    assert end == date(2026, 5, 27)


def test_large_order_times_cover_months_weeks_and_many_days():
    profile = resolve_scale_profile("large")
    times = build_order_times(profile, Random(20260527), date(2026, 5, 27))

    month_keys = {item.strftime("%Y-%m") for item in times}
    week_keys = {item.strftime("%G-%V") for item in times}
    day_keys = {item.date() for item in times}
    weekend_count = sum(1 for item in times if item.weekday() >= 5)
    weekday_count = len(times) - weekend_count

    assert len(times) == profile.orders
    assert len(month_keys) == 12
    assert len(week_keys) >= 48
    assert len(day_keys) >= 300
    assert weekend_count / 2 > weekday_count / 5


def test_order_times_are_deterministic_for_same_seed():
    profile = resolve_scale_profile("small")

    first = build_order_times(profile, Random(1234), date(2026, 5, 27))
    second = build_order_times(profile, Random(1234), date(2026, 5, 27))

    assert first == second
