from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from random import Random

from app.services.stock_service import SHELF_AREAS, SHELF_LEVELS, SHELF_NUMBERS, StockService
from app.utils.errors import ValidationError


@dataclass(frozen=True, slots=True)
class ScaleProfile:
    name: str
    staff: int
    suppliers: int
    products: int
    batches: int
    members: int
    promotions: int
    orders: int
    min_order_details: int
    max_order_details: int
    min_system_logs: int


@dataclass(frozen=True, slots=True)
class ShelfValidationSummary:
    total: int
    valid: int
    invalid: int


SCALE_PROFILES: dict[str, ScaleProfile] = {
    "small": ScaleProfile("small", 10, 10, 80, 220, 300, 20, 1000, 2000, 3500, 500),
    "medium": ScaleProfile("medium", 14, 25, 240, 700, 1400, 40, 6000, 15000, 22000, 2200),
    "large": ScaleProfile("large", 20, 40, 500, 1500, 3000, 50, 20000, 50000, 70000, 5000),
}


def resolve_scale_profile(name: str) -> ScaleProfile:
    try:
        return SCALE_PROFILES[name]
    except KeyError as exc:
        allowed = ", ".join(sorted(SCALE_PROFILES))
        raise ValueError(f"unknown scale {name!r}; expected one of {allowed}") from exc


def generate_shelf_location(rng: Random) -> str:
    area = rng.choice(SHELF_AREAS)
    shelf = rng.choice(SHELF_NUMBERS)
    level = rng.choice(SHELF_LEVELS)
    location = f"{area}-{shelf}-{level}"
    return StockService.normalize_shelf_location(location)


def validate_shelf_locations(locations: list[str]) -> ShelfValidationSummary:
    valid = 0
    invalid = 0
    for location in locations:
        try:
            StockService.normalize_shelf_location(location)
        except ValidationError:
            invalid += 1
        else:
            valid += 1
    return ShelfValidationSummary(total=len(locations), valid=valid, invalid=invalid)


def _shift_month(year: int, month: int, offset: int) -> tuple[int, int]:
    zero_based = year * 12 + (month - 1) + offset
    return zero_based // 12, zero_based % 12 + 1


def month_window(as_of: date) -> tuple[date, date]:
    start_year, start_month = _shift_month(as_of.year, as_of.month, -11)
    return date(start_year, start_month, 1), as_of


def _date_range(start: date, end: date) -> list[date]:
    days = (end - start).days
    return [start + timedelta(days=offset) for offset in range(days + 1)]


def _day_weight(day: date) -> int:
    weight = 10
    if day.weekday() >= 5:
        weight += 7
    if day.day <= 3 or day.day >= 26:
        weight += 3
    if day.month in {6, 7, 8, 12, 1, 2}:
        weight += 2
    if (day.month, day.day) in {(1, 1), (5, 1), (10, 1), (12, 24), (12, 25)}:
        weight += 6
    return weight


def build_order_times(profile: ScaleProfile, rng: Random, as_of: date) -> list[datetime]:
    start, end = month_window(as_of)
    days = _date_range(start, end)
    weights = [_day_weight(day) for day in days]
    selected_days = rng.choices(days, weights=weights, k=profile.orders)

    for required_day in days:
        if len(selected_days) >= profile.orders:
            selected_days[rng.randrange(profile.orders)] = required_day

    result: list[datetime] = []
    for day in selected_days:
        hour = rng.choices(
            population=[8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21],
            weights=[2, 4, 7, 8, 9, 6, 6, 7, 8, 9, 10, 8, 5, 2],
            k=1,
        )[0]
        result.append(datetime.combine(day, time(hour, rng.randrange(60), rng.randrange(60))))
    result.sort()
    return result
