from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import StrEnum
from random import Random

from app.models.enums import PromotionType, RecordStatus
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


class PromotionHitRequirement(StrEnum):
    PRODUCT_DISCOUNT = "product_discount"
    ORDER_REDUCTION = "order_reduction"
    PRODUCT_BOGO = "product_bogo"
    MEMBER_LEVEL = "member_level"


@dataclass(frozen=True, slots=True)
class PlannedPromotion:
    strategy_id: str
    strategy_name: str
    discount_type: str
    discount_value: Decimal | None
    threshold_amount: Decimal | None
    member_level_req: str | None
    start_time: datetime
    end_time: datetime | None
    is_permanent: bool
    status: int
    product_id: str | None
    remarks: str | None
    hit_requirement: PromotionHitRequirement | None


@dataclass(frozen=True, slots=True)
class GeneratedIdentitySet:
    staff_ids: list[str]
    accounts: list[str]
    supplier_ids: list[str]
    product_ids: list[str]
    batch_ids: list[str]
    member_ids: list[str]
    member_phones: list[str]
    strategy_ids: list[str]
    order_ids: list[str]


class AppendUniquenessError(RuntimeError):
    pass


SCALE_PROFILES: dict[str, ScaleProfile] = {
    "small": ScaleProfile("small", 10, 10, 80, 220, 300, 20, 1000, 2000, 3500, 500),
    "medium": ScaleProfile("medium", 14, 25, 240, 700, 1400, 40, 6000, 15000, 22000, 2200),
    "large": ScaleProfile("large", 20, 40, 500, 1500, 3000, 50, 20000, 50000, 70000, 5000),
}

CLEAR_TABLE_ORDER = [
    "PromotionRelations",
    "OrderDetails",
    "Orders",
    "PromotionStrategies",
    "ProductBatches",
    "Products",
    "Members",
    "Suppliers",
    "SystemLogs",
    "Staff",
]

IDENTITY_TABLES = ["PromotionRelations", "OrderDetails", "SystemLogs"]


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("date must use YYYY-MM-DD") from exc


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed realistic supermarket data.")
    parser.add_argument("--seed", type=int, default=20260527)
    parser.add_argument("--scale", choices=sorted(SCALE_PROFILES), default="large")
    parser.add_argument("--mode", choices=["clear", "append"], default="clear")
    parser.add_argument("--as-of", type=_parse_date, default=date.today())
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    if args.mode == "clear" and not args.yes:
        parser.error("--mode clear requires --yes")
    if args.batch_size <= 0:
        parser.error("--batch-size must be positive")
    return args


def _duplicate_values(values: list[str]) -> set[str]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        seen.add(value)
    return duplicates


def preflight_unique_identity_sets(identities: GeneratedIdentitySet) -> None:
    fields = {
        "staff_ids": identities.staff_ids,
        "accounts": identities.accounts,
        "supplier_ids": identities.supplier_ids,
        "product_ids": identities.product_ids,
        "batch_ids": identities.batch_ids,
        "member_ids": identities.member_ids,
        "member_phones": identities.member_phones,
        "strategy_ids": identities.strategy_ids,
        "order_ids": identities.order_ids,
    }
    for field_name, values in fields.items():
        duplicates = _duplicate_values(values)
        if duplicates:
            sample = ", ".join(sorted(duplicates)[:5])
            raise AppendUniquenessError(f"duplicate generated {field_name}: {sample}")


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


def classify_planned_promotion(plan: PlannedPromotion, as_of: date) -> str:
    current = datetime.combine(as_of, time(23, 59, 59))
    if plan.status != int(RecordStatus.ACTIVE):
        return "inactive"
    if current < plan.start_time:
        return "not_started"
    if plan.is_permanent:
        return "active"
    if plan.end_time is not None and current > plan.end_time:
        return "expired"
    return "active"


def _promotion_datetime(day: date, hour: int) -> datetime:
    return datetime.combine(day, time(hour, 0, 0))


def plan_promotions(
    profile: ScaleProfile,
    rng: Random,
    as_of: date,
    *,
    product_ids: list[str],
) -> list[PlannedPromotion]:
    order_start, _order_end = month_window(as_of)
    active_count = max(4, int(profile.promotions * 0.56))
    not_started_count = max(2, int(profile.promotions * 0.16))
    expired_count = max(2, int(profile.promotions * 0.20))
    inactive_count = profile.promotions - active_count - not_started_count - expired_count

    hit_cycle = [
        PromotionHitRequirement.PRODUCT_DISCOUNT,
        PromotionHitRequirement.ORDER_REDUCTION,
        PromotionHitRequirement.PRODUCT_BOGO,
        PromotionHitRequirement.MEMBER_LEVEL,
    ]
    plans: list[PlannedPromotion] = []

    for index in range(active_count):
        requirement = hit_cycle[index % len(hit_cycle)]
        product_id = (
            rng.choice(product_ids)
            if requirement
            in {
                PromotionHitRequirement.PRODUCT_DISCOUNT,
                PromotionHitRequirement.PRODUCT_BOGO,
            }
            else None
        )
        discount_type = (
            PromotionType.BOGO.value
            if requirement is PromotionHitRequirement.PRODUCT_BOGO
            else PromotionType.DISCOUNT.value
        )
        discount_value = Decimal("0.10")
        threshold_amount = None
        member_level_req = None
        if requirement is PromotionHitRequirement.ORDER_REDUCTION:
            discount_type = PromotionType.REDUCTION.value
            discount_value = Decimal("12.00")
            threshold_amount = Decimal("120.00")
        if requirement is PromotionHitRequirement.MEMBER_LEVEL:
            member_level_req = rng.choice(["gold", "platinum", "diamond"])
            discount_type = PromotionType.DISCOUNT.value
            discount_value = Decimal("0.08")
        latest_start_offset = max(1, (as_of - order_start).days // 2)
        start = order_start + timedelta(days=rng.randrange(0, latest_start_offset))
        plans.append(
            PlannedPromotion(
                strategy_id=f"PRO{index + 1:04d}",
                strategy_name=f"真实促销{index + 1:04d}",
                discount_type=discount_type,
                discount_value=discount_value,
                threshold_amount=threshold_amount,
                member_level_req=member_level_req,
                start_time=_promotion_datetime(start, 0),
                end_time=_promotion_datetime(as_of + timedelta(days=60 + index), 23),
                is_permanent=False,
                status=int(RecordStatus.ACTIVE),
                product_id=product_id,
                remarks="seed active promotion",
                hit_requirement=requirement,
            )
        )

    base = len(plans)
    for offset in range(expired_count):
        start = order_start + timedelta(days=offset * 5)
        end = start + timedelta(days=45)
        plans.append(
            PlannedPromotion(
                strategy_id=f"PRO{base + offset + 1:04d}",
                strategy_name=f"历史促销{offset + 1:04d}",
                discount_type=PromotionType.REDUCTION.value,
                discount_value=Decimal("8.00"),
                threshold_amount=Decimal("80.00"),
                member_level_req=None,
                start_time=_promotion_datetime(start, 0),
                end_time=_promotion_datetime(min(end, as_of - timedelta(days=15)), 23),
                is_permanent=False,
                status=int(RecordStatus.ACTIVE),
                product_id=None,
                remarks="seed expired promotion",
                hit_requirement=PromotionHitRequirement.ORDER_REDUCTION if offset == 0 else None,
            )
        )

    base = len(plans)
    for offset in range(not_started_count):
        start = as_of + timedelta(days=offset + 1)
        plans.append(
            PlannedPromotion(
                strategy_id=f"PRO{base + offset + 1:04d}",
                strategy_name=f"未来促销{offset + 1:04d}",
                discount_type=PromotionType.DISCOUNT.value,
                discount_value=Decimal("0.05"),
                threshold_amount=None,
                member_level_req=None,
                start_time=_promotion_datetime(start, 0),
                end_time=_promotion_datetime(start + timedelta(days=30), 23),
                is_permanent=False,
                status=int(RecordStatus.ACTIVE),
                product_id=rng.choice(product_ids),
                remarks="seed future promotion",
                hit_requirement=None,
            )
        )

    base = len(plans)
    for offset in range(inactive_count):
        start = order_start + timedelta(days=offset * 9)
        plans.append(
            PlannedPromotion(
                strategy_id=f"PRO{base + offset + 1:04d}",
                strategy_name=f"停用促销{offset + 1:04d}",
                discount_type=PromotionType.DISCOUNT.value,
                discount_value=Decimal("0.05"),
                threshold_amount=None,
                member_level_req=None,
                start_time=_promotion_datetime(start, 0),
                end_time=_promotion_datetime(as_of + timedelta(days=30), 23),
                is_permanent=False,
                status=int(RecordStatus.INACTIVE),
                product_id=rng.choice(product_ids),
                remarks="seed inactive promotion",
                hit_requirement=None,
            )
        )

    return plans
