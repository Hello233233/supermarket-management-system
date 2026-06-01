from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from random import Random

from dotenv import load_dotenv
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session, joinedload

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app import create_app  # noqa: E402
from app.models.enums import OrderStatus, PromotionType, RecordStatus  # noqa: E402
from app.models.member import Member  # noqa: E402
from app.models.order import Order  # noqa: E402
from app.models.order_detail import OrderDetail  # noqa: E402
from app.models.product import Product  # noqa: E402
from app.models.product_batch import ProductBatch  # noqa: E402
from app.models.promotion import PromotionRelation, PromotionStrategy  # noqa: E402
from app.models.staff import Staff  # noqa: E402
from app.models.supplier import Supplier  # noqa: E402
from app.models.system_log import SystemLog  # noqa: E402
from app.repositories.system_repository import SystemRepository  # noqa: E402
from app.services.points_service import PointsService  # noqa: E402
from app.services.promotion_engine import CartLine, PromotionEngine  # noqa: E402
from app.services.stock_service import (  # noqa: E402
    SHELF_AREAS,
    SHELF_LEVELS,
    SHELF_NUMBERS,
    StockService,
)
from app.services.unit_of_work import UnitOfWork  # noqa: E402
from app.services.void_approval_service import VoidApprovalService  # noqa: E402
from app.services.void_rejection_service import VoidRejectionService  # noqa: E402
from app.services.void_request_service import VoidRequestService  # noqa: E402
from app.utils.db import get_session  # noqa: E402
from app.utils.errors import ValidationError  # noqa: E402
from app.utils.security import hash_password  # noqa: E402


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


@dataclass(frozen=True, slots=True)
class SeedValidationSummary:
    table_counts: dict[str, int]
    demo_accounts_ok: bool
    shelf_total: int
    shelf_valid: int
    shelf_invalid: int
    order_min_date: date | None
    order_max_date: date | None
    system_log_min_date: date | None
    system_log_max_date: date | None
    day_buckets: int
    week_buckets: int
    month_buckets: int
    promotion_status_counts: dict[str, int]
    historical_promotion_hits: dict[str, int]
    order_status_counts: dict[int, int]
    member_level_counts: dict[str, int]
    negative_stock_rows: int
    invalid_promotion_relations: int
    order_total_mismatches: int
    service_logs_collapsed_to_run_date: bool
    mode: str
    seed: int
    scale: str
    as_of: date


@dataclass(frozen=True, slots=True)
class PlannedSupplier:
    supplier_id: str
    company_name: str
    contact_person: str
    contact_phone: str
    business_status: int
    address: str | None


@dataclass(frozen=True, slots=True)
class PlannedProduct:
    product_id: str
    supplier_id: str
    product_name: str
    unit: str
    retail_price: Decimal
    product_status: int
    category: str


@dataclass(frozen=True, slots=True)
class PlannedBatch:
    batch_id: str
    product_id: str
    manufacture_date: date
    expiry_date: date
    purchase_price: Decimal
    warehouse_stock: int
    shelf_stock: int
    shelf_location: str | None
    batch_status: int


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
class PlannedStaff:
    staff_id: str
    staff_name: str
    role: int
    account: str
    active: bool
    phone: str | None


@dataclass(frozen=True, slots=True)
class PlannedMember:
    member_id: str
    member_name: str
    birthday: date | None
    phone: str
    points: Decimal
    member_level: str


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

REQUIRED_DEMO_STAFF = [
    PlannedStaff("M1001", "演示管理员", 0, "admin01", True, "13800001001"),
    PlannedStaff("M1002", "演示收银员", 1, "cashier01", True, "13800002001"),
    PlannedStaff("M1003", "演示仓库员", 2, "warehouse01", True, "13800003001"),
    PlannedStaff("M1004", "演示财务员", 3, "finance01", True, "13800004001"),
]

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

DEFAULT_AS_OF = date(2026, 5, 27)

ALLOWED_MEMBER_LEVELS = {"standard", "bronze", "silver", "gold", "platinum", "diamond"}

APPEND_PREFLIGHT_ONLY_MESSAGE = (
    "append mode is preflight-only/experimental; no data was inserted. "
    "Use --mode clear --yes for the supported final demo seed path."
)

CATEGORIES = [
    ("乳制品", "盒", Decimal("6.80")),
    ("烘焙食品", "袋", Decimal("9.90")),
    ("饮料", "瓶", Decimal("4.50")),
    ("休闲零食", "包", Decimal("12.80")),
    ("粮油调味", "桶", Decimal("49.90")),
    ("生鲜食品", "盒", Decimal("18.80")),
    ("冷冻食品", "袋", Decimal("22.80")),
    ("日用品", "件", Decimal("16.90")),
    ("个人护理", "瓶", Decimal("29.90")),
    ("文具用品", "件", Decimal("5.90")),
]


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
    parser.add_argument("--as-of", type=_parse_date, default=DEFAULT_AS_OF)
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


def raise_if_existing_identity_conflicts(
    identities: GeneratedIdentitySet,
    existing: dict[str, set[str]],
) -> None:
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
    conflicts: list[str] = []
    for field_name, values in fields.items():
        hit_values = sorted(set(values) & existing.get(field_name, set()))
        if hit_values:
            sample = ", ".join(hit_values[:5])
            conflicts.append(f"{field_name}: {sample}")
    if conflicts:
        raise AppendUniquenessError(
            "append preflight found existing database identity conflicts: "
            + "; ".join(conflicts)
        )


def _existing_values(session: Session, column, values: list[str]) -> set[str]:
    unique_values = sorted(set(values))
    if not unique_values:
        return set()
    found: set[str] = set()
    for offset in range(0, len(unique_values), 900):
        chunk = unique_values[offset : offset + 900]
        found.update(str(item) for item in session.scalars(select(column).where(column.in_(chunk))))
    return found


def preflight_no_db_identity_conflicts(session: Session, identities: GeneratedIdentitySet) -> None:
    existing = {
        "staff_ids": _existing_values(session, Staff.staff_id, identities.staff_ids),
        "accounts": _existing_values(session, Staff.account, identities.accounts),
        "supplier_ids": _existing_values(session, Supplier.supplier_id, identities.supplier_ids),
        "product_ids": _existing_values(session, Product.product_id, identities.product_ids),
        "batch_ids": _existing_values(session, ProductBatch.batch_id, identities.batch_ids),
        "member_ids": _existing_values(session, Member.member_id, identities.member_ids),
        "member_phones": _existing_values(session, Member.member_phone, identities.member_phones),
        "strategy_ids": _existing_values(
            session,
            PromotionStrategy.strategy_id,
            identities.strategy_ids,
        ),
        "order_ids": _existing_values(session, Order.order_id, identities.order_ids),
    }
    raise_if_existing_identity_conflicts(identities, existing)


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


def assert_validation_passes(summary: SeedValidationSummary) -> None:
    failures: list[str] = []
    if not summary.demo_accounts_ok:
        failures.append("missing demo accounts")
    if summary.shelf_invalid:
        failures.append(f"invalid shelf locations: {summary.shelf_invalid}")
    if summary.negative_stock_rows:
        failures.append(f"negative stock rows: {summary.negative_stock_rows}")
    if summary.invalid_promotion_relations:
        failures.append(f"invalid promotion relations: {summary.invalid_promotion_relations}")
    if summary.order_total_mismatches:
        failures.append(f"order total mismatches: {summary.order_total_mismatches}")
    unknown_member_levels = sorted(
        level
        for level, count in summary.member_level_counts.items()
        if level not in ALLOWED_MEMBER_LEVELS and count > 0
    )
    if unknown_member_levels:
        failures.append(f"unknown member level: {', '.join(unknown_member_levels)}")

    if summary.scale == "large":
        large_profile = SCALE_PROFILES["large"]
        if summary.table_counts.get("Orders", 0) != large_profile.orders:
            failures.append(
                f"large order count expected {large_profile.orders}: "
                f"{summary.table_counts.get('Orders', 0)}"
            )
        detail_count = summary.table_counts.get("OrderDetails", 0)
        if detail_count < large_profile.min_order_details:
            failures.append(f"order detail count below target: {detail_count}")
        if detail_count > large_profile.max_order_details:
            failures.append(f"order detail count above target: {detail_count}")
        for status in ["active", "not_started", "expired", "inactive"]:
            if summary.promotion_status_counts.get(status, 0) <= 0:
                failures.append(f"missing promotion status: {status}")
        for hit_type in ["discount", "reduction", "bogo", "member_level"]:
            if summary.historical_promotion_hits.get(hit_type, 0) <= 0:
                failures.append(f"missing historical promotion hit: {hit_type}")
        if summary.order_status_counts.get(0, 0) <= 0:
            failures.append("missing completed orders")
        for status in [1, 2, 3]:
            count = summary.order_status_counts.get(status, 0)
            if count < 15:
                failures.append(f"order status {status} count below 15: {count}")
        if summary.month_buckets < 12:
            failures.append(f"month coverage below 12: {summary.month_buckets}")
        if summary.week_buckets < 48:
            failures.append(f"week coverage below 48: {summary.week_buckets}")
        if summary.day_buckets < 300:
            failures.append(f"day coverage below 300: {summary.day_buckets}")
        if summary.service_logs_collapsed_to_run_date:
            failures.append("service logs collapsed to run date")

    if failures:
        raise RuntimeError("seed validation failed: " + "; ".join(failures))


def _format_date(value: date | None) -> str:
    return value.isoformat() if value is not None else "-"


def _format_str_counts(counts: dict[str, int]) -> str:
    if not counts:
        return "-"
    return " ".join(f"{key}={counts[key]}" for key in sorted(counts))


def _format_int_counts(counts: dict[int, int]) -> str:
    if not counts:
        return "-"
    return " ".join(f"{key}={counts[key]}" for key in sorted(counts))


def format_validation_summary(summary: SeedValidationSummary) -> str:
    lines = [
        (
            "Validation summary for "
            f"seed={summary.seed} scale={summary.scale} mode={summary.mode} "
            f"as_of={summary.as_of.isoformat()}"
        ),
        f"Table counts: {_format_str_counts(summary.table_counts)}",
        f"Demo accounts: {'ok' if summary.demo_accounts_ok else 'missing'}",
        (
            "Shelf locations: "
            f"total={summary.shelf_total} valid={summary.shelf_valid} "
            f"invalid={summary.shelf_invalid}"
        ),
        (
            "Order dates: "
            f"{_format_date(summary.order_min_date)} to {_format_date(summary.order_max_date)} "
            f"(days={summary.day_buckets} weeks={summary.week_buckets} "
            f"months={summary.month_buckets})"
        ),
        (
            "System log dates: "
            f"{_format_date(summary.system_log_min_date)} to "
            f"{_format_date(summary.system_log_max_date)}"
        ),
        f"Promotion statuses: {_format_str_counts(summary.promotion_status_counts)}",
        f"Historical promotion hits: {_format_str_counts(summary.historical_promotion_hits)}",
        f"Order statuses: {_format_int_counts(summary.order_status_counts)}",
        f"Member levels: {_format_str_counts(summary.member_level_counts)}",
        (
            "Integrity: "
            f"negative_stock_rows={summary.negative_stock_rows} "
            f"invalid_promotion_relations={summary.invalid_promotion_relations} "
            f"order_total_mismatches={summary.order_total_mismatches}"
        ),
        (
            "Service logs collapsed to run date: "
            f"{summary.service_logs_collapsed_to_run_date}"
        ),
    ]
    return "\n".join(lines)


def dated_seed_id(prefix: str, as_of: date, sequence: int) -> str:
    return f"{prefix}{as_of.strftime('%Y%m%d')}{sequence:04d}"


def plan_suppliers(profile: ScaleProfile, rng: Random) -> list[PlannedSupplier]:
    suppliers: list[PlannedSupplier] = []
    for index in range(1, profile.suppliers + 1):
        suppliers.append(
            PlannedSupplier(
                supplier_id=f"SUP{index:04d}",
                company_name=f"种子供应商{index:03d}有限公司",
                contact_person=f"联系人{index:03d}",
                contact_phone=f"021-{60000000 + index:08d}"[-12:],
                business_status=0 if rng.random() > 0.10 else 1,
                address=f"上海市演示区业务路{index}号",
            )
        )
    return suppliers


def plan_products_and_batches(
    profile: ScaleProfile,
    rng: Random,
    *,
    as_of: date = DEFAULT_AS_OF,
) -> tuple[list[PlannedProduct], list[PlannedBatch]]:
    suppliers = [f"SUP{index:04d}" for index in range(1, profile.suppliers + 1)]
    products: list[PlannedProduct] = []
    batches: list[PlannedBatch] = []
    for index in range(1, profile.products + 1):
        category, unit, base_price = CATEGORIES[(index - 1) % len(CATEGORIES)]
        price = (base_price + Decimal(rng.randrange(0, 2000)) / Decimal("100")).quantize(
            Decimal("0.01")
        )
        product_id = dated_seed_id("PRD", as_of, index)
        products.append(
            PlannedProduct(
                product_id=product_id,
                supplier_id=rng.choice(suppliers),
                product_name=f"{category}商品{index:04d}",
                unit=unit,
                retail_price=price,
                product_status=0 if rng.random() > 0.04 else 1,
                category=category,
            )
        )

    order_start, _order_end = month_window(as_of)
    product_cycle = [item.product_id for item in products]
    product_prices = {item.product_id: item.retail_price for item in products}
    for index in range(1, profile.batches + 1):
        product_id = product_cycle[(index - 1) % len(product_cycle)]
        manufacture = order_start - timedelta(days=rng.randrange(7, 120))
        shelf_life = (as_of - manufacture).days + rng.randrange(45, 420)
        expiry = manufacture + timedelta(days=shelf_life)
        batch_status = 1 if rng.random() > 0.05 else 0
        if batch_status == 0:
            shelf_stock = 0
            warehouse_stock = 0
            shelf_location = None
        else:
            shelf_stock = rng.randrange(120, 260)
            warehouse_stock = rng.randrange(180, 420)
            shelf_location = generate_shelf_location(rng) if shelf_stock > 0 else None
        purchase_ratio = Decimal(rng.randrange(45, 81)) / Decimal("100")
        purchase_price = (product_prices[product_id] * purchase_ratio).quantize(Decimal("0.01"))
        batches.append(
            PlannedBatch(
                batch_id=dated_seed_id("BAT", as_of, index),
                product_id=product_id,
                manufacture_date=manufacture,
                expiry_date=expiry,
                purchase_price=purchase_price,
                warehouse_stock=warehouse_stock,
                shelf_stock=shelf_stock,
                shelf_location=shelf_location,
                batch_status=batch_status,
            )
        )
    return products, batches


def plan_staff(profile: ScaleProfile, rng: Random) -> list[PlannedStaff]:
    staff = list(REQUIRED_DEMO_STAFF)
    roles = [0, 1, 2, 3]
    while len(staff) < profile.staff:
        index = len(staff) + 1
        role = roles[index % len(roles)]
        staff.append(
            PlannedStaff(
                staff_id=f"M{1000 + index:04d}",
                staff_name=f"种子员工{index:02d}",
                role=role,
                account=f"seed_staff_{index:02d}",
                active=rng.random() > 0.08,
                phone=f"13888{index:06d}",
            )
        )
    return staff


def plan_members(
    profile: ScaleProfile,
    rng: Random,
    *,
    as_of: date = DEFAULT_AS_OF,
) -> list[PlannedMember]:
    level_points = {
        "standard": Decimal("0.00"),
        "bronze": Decimal("220.00"),
        "silver": Decimal("520.00"),
        "gold": Decimal("1200.00"),
        "platinum": Decimal("3200.00"),
        "diamond": Decimal("6200.00"),
    }
    members: list[PlannedMember] = []
    levels = list(level_points)
    for index in range(1, profile.members + 1):
        if index <= len(levels):
            level = levels[index - 1]
        else:
            level = rng.choices(
                levels,
                weights=[55, 18, 12, 8, 5, 2],
                k=1,
            )[0]
        members.append(
            PlannedMember(
                member_id=dated_seed_id("VIP", as_of, index),
                member_name=f"种子会员{index:04d}",
                birthday=date(
                    1970 + rng.randrange(35),
                    rng.randrange(1, 13),
                    rng.randrange(1, 28),
                ),
                phone=f"139{index:08d}",
                points=level_points[level],
                member_level=level,
            )
        )
    return members


def insert_staff(session: Session, staff: list[PlannedStaff]) -> None:
    for item in staff:
        session.add(
            Staff(
                staff_id=item.staff_id,
                staff_name=item.staff_name,
                staff_auth=item.role,
                account=item.account,
                password=hash_password("password123"),
                employment_status=1 if item.active else 0,
                staff_phone=item.phone,
            )
        )


def insert_members(session: Session, members: list[PlannedMember]) -> None:
    for item in members:
        session.add(
            Member(
                member_id=item.member_id,
                member_name=item.member_name,
                birthday=item.birthday,
                member_phone=item.phone,
                points=item.points,
                member_level=item.member_level,
            )
        )


def clear_core_tables(session: Session) -> None:
    for table_name in CLEAR_TABLE_ORDER:
        session.execute(text(f"DELETE FROM dbo.{table_name}"))
    for table_name in IDENTITY_TABLES:
        session.execute(text(f"DBCC CHECKIDENT ('dbo.{table_name}', RESEED, 0)"))


def insert_suppliers(session: Session, suppliers: list[PlannedSupplier]) -> None:
    for item in suppliers:
        session.add(
            Supplier(
                supplier_id=item.supplier_id,
                company_name=item.company_name,
                contact_person=item.contact_person,
                contact_phone=item.contact_phone,
                business_status=item.business_status,
                address=item.address,
            )
        )


def insert_products(session: Session, products: list[PlannedProduct]) -> None:
    for item in products:
        session.add(
            Product(
                product_id=item.product_id,
                supplier_id=item.supplier_id,
                product_name=item.product_name,
                unit=item.unit,
                retail_price=item.retail_price,
                product_status=item.product_status,
                category=item.category,
            )
        )


def insert_batches(session: Session, batches: list[PlannedBatch]) -> None:
    for item in batches:
        session.add(
            ProductBatch(
                batch_id=item.batch_id,
                product_id=item.product_id,
                manufacture_date=item.manufacture_date,
                expiry_date=item.expiry_date,
                purchase_price=item.purchase_price,
                warehouse_stock=item.warehouse_stock,
                shelf_stock=item.shelf_stock,
                shelf_location=item.shelf_location,
                batch_status=item.batch_status,
            )
        )


def insert_promotions(session: Session, promotions: list[PlannedPromotion]) -> None:
    for item in promotions:
        session.add(
            PromotionStrategy(
                strategy_id=item.strategy_id,
                strategy_name=item.strategy_name,
                discount_type=item.discount_type,
                discount_value=item.discount_value,
                threshold_amount=item.threshold_amount,
                member_level_req=item.member_level_req,
                start_time=item.start_time,
                end_time=item.end_time,
                is_permanent_flag=item.is_permanent,
                status=item.status,
                remarks=item.remarks,
                product_id=item.product_id,
            )
        )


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


def plan_order_statuses(profile: ScaleProfile, rng: Random) -> list[int]:
    pending = 15 if profile.name == "large" else max(2, profile.orders // 80)
    voided = 15 if profile.name == "large" else max(2, profile.orders // 80)
    rejected = 15 if profile.name == "large" else max(2, profile.orders // 80)
    completed = profile.orders - pending - voided - rejected
    statuses = (
        [int(OrderStatus.COMPLETED)] * completed
        + [int(OrderStatus.PENDING_VOID)] * pending
        + [int(OrderStatus.VOIDED)] * voided
        + [int(OrderStatus.VOID_REJECTED)] * rejected
    )
    rng.shuffle(statuses)
    return statuses


def _next_order_id(transaction_time: datetime, sequence: int) -> str:
    return f"ORD{transaction_time:%Y%m%d}{sequence:04d}"


def create_seed_order(
    session: Session,
    *,
    order_id: str,
    staff_id: str,
    member_id: str | None,
    lines: list[CartLine],
    transaction_time: datetime,
) -> None:
    with UnitOfWork.from_session(session, commit_on_exit=False) as uow:
        member = uow.members.get_by_id(member_id) if member_id else None
        evaluation = PromotionEngine(uow.promotions).evaluate(
            lines,
            member=member,
            when=transaction_time,
        )
        order = Order(
            order_id=order_id,
            staff_id=staff_id,
            member_id=member_id,
            total_amount=evaluation.total_amount,
            actual_amount=evaluation.actual_amount,
            transaction_time=transaction_time,
            order_status=int(OrderStatus.COMPLETED),
        )
        uow.orders.add(order)
        stock = StockService(uow)
        points = PointsService(uow)
        for line in lines:
            uow.session.add(
                OrderDetail(
                    order_id=order_id,
                    batch_id=line.batch_id,
                    quantity=int(line.quantity),
                    sales_price=line.unit_price,
                )
            )
            stock.sell(
                line.batch_id,
                int(line.quantity),
                actor_id=staff_id,
                source=order_id,
                occurred_at=transaction_time,
            )
        for promotion in evaluation.applied_promotions:
            uow.promotions.add_relation(
                PromotionRelation(
                    order_id=order_id,
                    strategy_id=promotion.strategy_id,
                    discount_amount=promotion.discount_amount,
                )
            )
        if member_id:
            points.accrue(
                member_id,
                evaluation.actual_amount,
                actor_id=staff_id,
                source=order_id,
                occurred_at=transaction_time,
            )


def apply_seed_order_status(
    session: Session,
    *,
    order_id: str,
    target_status: int,
    cashier_id: str,
    admin_id: str,
    transaction_time: datetime,
) -> None:
    if target_status == int(OrderStatus.COMPLETED):
        return
    request_time = transaction_time + timedelta(hours=2)
    VoidRequestService(session).submit(
        order_id,
        {"reason": "seed generated void workflow"},
        actor_id=cashier_id,
        occurred_at=request_time,
        commit_on_exit=False,
    )
    if target_status == int(OrderStatus.PENDING_VOID):
        return
    review_time = request_time + timedelta(hours=6)
    if target_status == int(OrderStatus.VOIDED):
        VoidApprovalService(session).approve(
            order_id,
            {"reason": "seed generated approval"},
            actor_id=admin_id,
            occurred_at=review_time,
            commit_on_exit=False,
        )
        return
    if target_status == int(OrderStatus.VOID_REJECTED):
        VoidRejectionService(session).reject(
            order_id,
            {"reason": "seed generated rejection"},
            actor_id=admin_id,
            occurred_at=review_time,
            commit_on_exit=False,
        )
        return
    raise ValueError(f"unsupported order status {target_status}")


def build_cart_lines_from_batches(
    rng: Random,
    batches: list[ProductBatch],
    *,
    max_lines: int = 8,
    on_date: date | None = None,
) -> list[CartLine]:
    if on_date is None:
        raise ValueError("on_date is required for deterministic historical cart selection")
    sellable = [
        batch
        for batch in batches
        if batch.product is not None
        and batch.manufacture_date <= on_date
        and batch.is_sellable(on_date=on_date)
        and batch.product.product_status == 0
    ]
    if not sellable:
        raise RuntimeError("no sellable batches available")
    line_count = rng.choices(
        [1, 2, 3, 4, 5, 6, 7, 8],
        weights=[20, 22, 20, 15, 10, 6, 4, 3],
        k=1,
    )[0]
    selected = rng.sample(sellable, k=min(line_count, len(sellable), max_lines))
    lines: list[CartLine] = []
    for batch in selected:
        quantity = min(
            batch.shelf_stock,
            rng.choices(
                [1, 2, 3, 4, 5, 6],
                weights=[45, 24, 14, 9, 5, 3],
                k=1,
            )[0],
        )
        if quantity <= 0:
            continue
        lines.append(
            CartLine(
                batch_id=batch.batch_id,
                product_id=batch.product_id,
                product_name=batch.product.product_name,
                quantity=quantity,
                unit_price=batch.product.retail_price,
            )
        )
    if not lines:
        raise RuntimeError("unable to build non-empty cart")
    return lines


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
    strategy_prefix = f"DIS{as_of.year}-"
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
                strategy_id=f"{strategy_prefix}{index + 1:02d}",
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
                strategy_id=f"{strategy_prefix}{base + offset + 1:02d}",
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
                strategy_id=f"{strategy_prefix}{base + offset + 1:02d}",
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
                strategy_id=f"{strategy_prefix}{base + offset + 1:02d}",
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


def build_generated_identities(
    *,
    staff: list[PlannedStaff],
    suppliers: list[PlannedSupplier],
    products: list[PlannedProduct],
    batches: list[PlannedBatch],
    members: list[PlannedMember],
    promotions: list[PlannedPromotion],
    order_times: list[datetime],
) -> GeneratedIdentitySet:
    return GeneratedIdentitySet(
        staff_ids=[item.staff_id for item in staff],
        accounts=[item.account for item in staff],
        supplier_ids=[item.supplier_id for item in suppliers],
        product_ids=[item.product_id for item in products],
        batch_ids=[item.batch_id for item in batches],
        member_ids=[item.member_id for item in members],
        member_phones=[item.phone for item in members],
        strategy_ids=[item.strategy_id for item in promotions],
        order_ids=[
            _next_order_id(transaction_time, index + 1)
            for index, transaction_time in enumerate(order_times)
        ],
    )


def generate_orders(
    session: Session,
    *,
    rng: Random,
    profile: ScaleProfile,
    order_times: list[datetime],
    statuses: list[int],
    batch_size: int = 500,
) -> None:
    if len(order_times) != len(statuses):
        raise ValueError("order_times and statuses must have the same length")

    member_ids = list(session.scalars(select(Member.member_id).order_by(Member.member_id)))
    if not member_ids:
        raise RuntimeError("cannot generate orders without members")

    candidate_batches = list(
        session.scalars(
            select(ProductBatch)
            .options(joinedload(ProductBatch.product))
            .join(ProductBatch.product)
            .where(ProductBatch.batch_status == 1)
            .where(ProductBatch.shelf_stock > 0)
            .where(Product.product_status == 0)
        )
    )
    if not candidate_batches:
        raise RuntimeError("cannot generate orders without active sellable batches")

    for index, (transaction_time, status) in enumerate(zip(order_times, statuses, strict=True)):
        order_id = _next_order_id(transaction_time, index + 1)
        member_id = rng.choice(member_ids) if rng.random() < 0.82 else None
        last_error: Exception | None = None
        for _attempt in range(4):
            try:
                lines = build_cart_lines_from_batches(
                    rng,
                    candidate_batches,
                    on_date=transaction_time.date(),
                )
                break
            except RuntimeError as exc:
                last_error = exc
                session.expire_all()
                candidate_batches = list(
                    session.scalars(
                        select(ProductBatch)
                        .options(joinedload(ProductBatch.product))
                        .join(ProductBatch.product)
                        .where(ProductBatch.batch_status == 1)
                        .where(ProductBatch.shelf_stock > 0)
                        .where(Product.product_status == 0)
                    )
                )
        else:
            raise RuntimeError(
                "inventory plan could not produce a cart for "
                f"{order_id} on {transaction_time.date().isoformat()}"
            ) from last_error

        create_seed_order(
            session,
            order_id=order_id,
            staff_id="M1002",
            member_id=member_id,
            lines=lines,
            transaction_time=transaction_time,
        )
        apply_seed_order_status(
            session,
            order_id=order_id,
            target_status=status,
            cashier_id="M1002",
            admin_id="M1001",
            transaction_time=transaction_time,
        )
        if (index + 1) % batch_size == 0:
            print(f"Generated {index + 1}/{profile.orders} orders")


def add_supplemental_logs(
    session: Session,
    *,
    profile: ScaleProfile,
    rng: Random,
    as_of: date,
) -> None:
    current_logs = int(session.scalar(select(func.count()).select_from(SystemLog)) or 0)
    remaining = max(0, profile.min_system_logs - current_logs)
    if remaining == 0:
        return

    start, end = month_window(as_of)
    days = _date_range(start, end)
    repository = SystemRepository(session)
    for index in range(remaining):
        day = days[index % len(days)]
        occurred_at = datetime.combine(
            day,
            time(rng.randrange(8, 22), rng.randrange(60), rng.randrange(60)),
        )
        actor_id = "M1001" if index % 3 == 0 else "M1002"
        repository.add_log(
            staff_id=actor_id,
            operation_type="seed.supplemental",
            operation_description=f"realistic seed supplemental log {index + 1}",
            operation_time=occurred_at,
        )


def classify_planned_status_from_model(strategy: PromotionStrategy, as_of: date) -> str:
    plan = PlannedPromotion(
        strategy_id=strategy.strategy_id,
        strategy_name=strategy.strategy_name,
        discount_type=strategy.discount_type,
        discount_value=strategy.discount_value,
        threshold_amount=strategy.threshold_amount,
        member_level_req=strategy.member_level_req,
        start_time=strategy.start_time,
        end_time=strategy.end_time,
        is_permanent=bool(strategy.is_permanent_flag),
        status=int(strategy.status),
        product_id=strategy.product_id,
        remarks=strategy.remarks,
        hit_requirement=None,
    )
    return classify_planned_promotion(plan, as_of)


def _promotion_hit_type(strategy: PromotionStrategy) -> str:
    if strategy.discount_type == PromotionType.BOGO.value:
        return "bogo"
    if (
        strategy.member_level_req
        and strategy.product_id is None
        and strategy.threshold_amount is None
    ):
        return "member_level"
    if strategy.discount_type == PromotionType.REDUCTION.value:
        return "reduction"
    return "discount"


def required_demo_accounts_exist(session: Session) -> bool:
    expected = {item.account: item for item in REQUIRED_DEMO_STAFF}
    rows = session.scalars(select(Staff).where(Staff.account.in_(expected))).all()
    by_account = {item.account: item for item in rows}
    for account, plan in expected.items():
        staff = by_account.get(account)
        if staff is None:
            return False
        if staff.staff_id != plan.staff_id or int(staff.staff_auth) != plan.role:
            return False
        if int(staff.employment_status) != 1:
            return False
    return True


def count_invalid_promotion_relations(session: Session) -> int:
    statement = (
        select(func.count())
        .select_from(PromotionRelation)
        .outerjoin(Order, PromotionRelation.order_id == Order.order_id)
        .outerjoin(
            PromotionStrategy,
            PromotionRelation.strategy_id == PromotionStrategy.strategy_id,
        )
        .where(
            or_(
                Order.order_id.is_(None),
                PromotionStrategy.strategy_id.is_(None),
                PromotionRelation.discount_amount < 0,
            )
        )
    )
    return int(session.scalar(statement) or 0)


def count_order_total_mismatches(session: Session) -> int:
    detail_totals = (
        select(
            OrderDetail.order_id.label("order_id"),
            func.sum(OrderDetail.quantity * OrderDetail.sales_price).label("detail_total"),
        )
        .group_by(OrderDetail.order_id)
        .subquery()
    )
    rows = session.execute(
        select(
            Order.order_id,
            Order.total_amount,
            Order.actual_amount,
            detail_totals.c.detail_total,
        )
        .outerjoin(detail_totals, Order.order_id == detail_totals.c.order_id)
    )
    mismatches = 0
    for _order_id, total_amount, actual_amount, detail_total in rows:
        expected_total = Decimal(detail_total or 0).quantize(Decimal("0.01"))
        stored_total = Decimal(total_amount or 0).quantize(Decimal("0.01"))
        stored_actual = Decimal(actual_amount or 0).quantize(Decimal("0.01"))
        if stored_total != expected_total or stored_actual < 0 or stored_actual > stored_total:
            mismatches += 1
    return mismatches


def _date_bucket_counts(values: list[datetime]) -> tuple[int, int, int]:
    days = {item.date() for item in values}
    weeks = {item.date().isocalendar()[:2] for item in values}
    months = {(item.year, item.month) for item in values}
    return len(days), len(weeks), len(months)


def collect_validation_summary(
    session: Session,
    *,
    profile: ScaleProfile,
    args: argparse.Namespace,
) -> SeedValidationSummary:
    table_models = {
        "Staff": Staff,
        "Suppliers": Supplier,
        "Products": Product,
        "ProductBatches": ProductBatch,
        "Members": Member,
        "PromotionStrategies": PromotionStrategy,
        "Orders": Order,
        "OrderDetails": OrderDetail,
        "PromotionRelations": PromotionRelation,
        "SystemLogs": SystemLog,
    }
    table_counts = {
        name: int(session.scalar(select(func.count()).select_from(model)) or 0)
        for name, model in table_models.items()
    }
    shelf_locations = [
        item
        for item in session.scalars(select(ProductBatch.shelf_location))
        if item is not None and item != ""
    ]
    shelf_summary = validate_shelf_locations(shelf_locations)

    order_times = list(session.scalars(select(Order.transaction_time)))
    log_times = list(session.scalars(select(SystemLog.operation_time)))
    day_buckets, week_buckets, month_buckets = _date_bucket_counts(order_times)

    promotion_status_counts: dict[str, int] = {}
    for strategy in session.scalars(select(PromotionStrategy)):
        status = classify_planned_status_from_model(strategy, args.as_of)
        promotion_status_counts[status] = promotion_status_counts.get(status, 0) + 1

    historical_promotion_hits: dict[str, int] = {}
    relation_rows = session.execute(
        select(PromotionStrategy)
        .join(PromotionRelation, PromotionRelation.strategy_id == PromotionStrategy.strategy_id)
        .join(Order, Order.order_id == PromotionRelation.order_id)
        .where(Order.transaction_time >= datetime.combine(month_window(args.as_of)[0], time.min))
        .where(Order.transaction_time <= datetime.combine(args.as_of, time.max))
    )
    for (strategy,) in relation_rows:
        hit_type = _promotion_hit_type(strategy)
        historical_promotion_hits[hit_type] = historical_promotion_hits.get(hit_type, 0) + 1

    order_status_counts = {
        int(status): int(count)
        for status, count in session.execute(
            select(Order.order_status, func.count()).group_by(Order.order_status)
        )
    }
    member_level_counts = {
        str(level): int(count)
        for level, count in session.execute(
            select(Member.member_level, func.count()).group_by(Member.member_level)
        )
    }
    negative_stock_rows = int(
        session.scalar(
            select(func.count())
            .select_from(ProductBatch)
            .where((ProductBatch.shelf_stock < 0) | (ProductBatch.warehouse_stock < 0))
        )
        or 0
    )
    service_log_dates = {
        item.date()
        for item in session.scalars(
            select(SystemLog.operation_time).where(
                SystemLog.operation_type.in_(
                    [
                        "stock.sale",
                        "stock.rollback_sale",
                        "points.accrue",
                        "points.rollback",
                        "void.request",
                        "void.pending_review",
                        "void.approve",
                        "void.reject",
                    ]
                )
            )
        )
    }
    return SeedValidationSummary(
        table_counts=table_counts,
        demo_accounts_ok=required_demo_accounts_exist(session),
        shelf_total=shelf_summary.total,
        shelf_valid=shelf_summary.valid,
        shelf_invalid=shelf_summary.invalid,
        order_min_date=min((item.date() for item in order_times), default=None),
        order_max_date=max((item.date() for item in order_times), default=None),
        system_log_min_date=min((item.date() for item in log_times), default=None),
        system_log_max_date=max((item.date() for item in log_times), default=None),
        day_buckets=day_buckets,
        week_buckets=week_buckets,
        month_buckets=month_buckets,
        promotion_status_counts=promotion_status_counts,
        historical_promotion_hits=historical_promotion_hits,
        order_status_counts=order_status_counts,
        member_level_counts=member_level_counts,
        negative_stock_rows=negative_stock_rows,
        invalid_promotion_relations=count_invalid_promotion_relations(session),
        order_total_mismatches=count_order_total_mismatches(session),
        service_logs_collapsed_to_run_date=len(service_log_dates) <= 1 and month_buckets > 1,
        mode=args.mode,
        seed=args.seed,
        scale=profile.name,
        as_of=args.as_of,
    )


def run_seed(
    session: Session,
    *,
    profile: ScaleProfile,
    args: argparse.Namespace,
) -> SeedValidationSummary:
    rng = Random(args.seed)
    staff = plan_staff(profile, rng)
    suppliers = plan_suppliers(profile, rng)
    products, batches = plan_products_and_batches(profile, rng, as_of=args.as_of)
    members = plan_members(profile, rng, as_of=args.as_of)
    promotions = plan_promotions(
        profile,
        rng,
        args.as_of,
        product_ids=[item.product_id for item in products],
    )
    order_times = build_order_times(profile, rng, args.as_of)
    statuses = plan_order_statuses(profile, rng)
    identities = build_generated_identities(
        staff=staff,
        suppliers=suppliers,
        products=products,
        batches=batches,
        members=members,
        promotions=promotions,
        order_times=order_times,
    )
    preflight_unique_identity_sets(identities)

    if args.mode == "append":
        preflight_no_db_identity_conflicts(session, identities)
        raise RuntimeError(APPEND_PREFLIGHT_ONLY_MESSAGE)
    else:
        clear_core_tables(session)

    insert_staff(session, staff)
    insert_suppliers(session, suppliers)
    insert_products(session, products)
    insert_batches(session, batches)
    insert_members(session, members)
    insert_promotions(session, promotions)
    session.flush()

    generate_orders(
        session,
        rng=rng,
        profile=profile,
        order_times=order_times,
        statuses=statuses,
        batch_size=args.batch_size,
    )
    add_supplemental_logs(session, profile=profile, rng=rng, as_of=args.as_of)
    session.flush()
    summary = collect_validation_summary(session, profile=profile, args=args)
    print(format_validation_summary(summary))
    assert_validation_passes(summary)
    session.commit()
    return summary


def run_with_app(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    profile = resolve_scale_profile(args.scale)
    load_dotenv()
    app = create_app()
    with app.app_context():
        session = get_session()
        try:
            run_seed(session, profile=profile, args=args)
        except Exception:
            session.rollback()
            raise
    return 0


def main() -> int:
    return run_with_app()


if __name__ == "__main__":
    raise SystemExit(main())
