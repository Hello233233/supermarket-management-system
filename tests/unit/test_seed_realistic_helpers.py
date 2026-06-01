from __future__ import annotations

import re
from collections import Counter
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from random import Random
from types import SimpleNamespace

import pytest

import scripts.seed_realistic_data as seed_module
from app.models.enums import OrderStatus, StaffRole
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.services.product_service import ProductService
from app.services.promotion_engine import CartLine
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from scripts.seed_realistic_data import (
    DEFAULT_AS_OF,
    AppendUniquenessError,
    GeneratedIdentitySet,
    PromotionHitRequirement,
    SeedValidationSummary,
    apply_seed_order_status,
    assert_validation_passes,
    build_cart_lines_from_batches,
    build_order_times,
    classify_planned_promotion,
    create_seed_order,
    format_validation_summary,
    generate_shelf_location,
    month_window,
    parse_args,
    plan_members,
    plan_order_statuses,
    plan_products_and_batches,
    plan_promotions,
    plan_staff,
    preflight_unique_identity_sets,
    raise_if_existing_identity_conflicts,
    resolve_scale_profile,
    run_seed,
    validate_shelf_locations,
)
from tests.conftest import seed_batch, seed_product_graph, seed_staff


def _valid_large_validation_summary() -> SeedValidationSummary:
    return SeedValidationSummary(
        table_counts={
            "Staff": 20,
            "Suppliers": 40,
            "Products": 500,
            "ProductBatches": 1500,
            "Members": 3000,
            "PromotionStrategies": 50,
            "Orders": 20000,
            "OrderDetails": 54000,
            "PromotionRelations": 800,
            "SystemLogs": 5200,
        },
        demo_accounts_ok=True,
        shelf_total=1400,
        shelf_valid=1400,
        shelf_invalid=0,
        order_min_date=date(2025, 6, 1),
        order_max_date=date(2026, 5, 27),
        system_log_min_date=date(2025, 6, 1),
        system_log_max_date=date(2026, 5, 27),
        day_buckets=361,
        week_buckets=52,
        month_buckets=12,
        promotion_status_counts={
            "active": 28,
            "not_started": 8,
            "expired": 10,
            "inactive": 4,
        },
        historical_promotion_hits={
            "discount": 120,
            "reduction": 90,
            "bogo": 40,
            "member_level": 30,
        },
        order_status_counts={0: 19955, 1: 15, 2: 15, 3: 15},
        member_level_counts={
            "standard": 1600,
            "bronze": 600,
            "silver": 360,
            "gold": 240,
            "platinum": 150,
            "diamond": 50,
        },
        negative_stock_rows=0,
        invalid_promotion_relations=0,
        order_total_mismatches=0,
        service_logs_collapsed_to_run_date=False,
        mode="clear",
        seed=20260527,
        scale="large",
        as_of=date(2026, 5, 27),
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


def test_parse_args_default_as_of_is_deterministic(monkeypatch):
    class FakeDate(date):
        @classmethod
        def today(cls):
            return cls(2030, 1, 2)

    monkeypatch.setattr(seed_module, "date", FakeDate)

    args = parse_args(["--mode", "clear", "--yes"])

    assert args.as_of == DEFAULT_AS_OF


def test_unit_of_work_default_commits_but_commit_on_exit_false_skips_commit():
    class FakeSession:
        def __init__(self) -> None:
            self.commits = 0
            self.rollbacks = 0
            self.flushes = 0

        def commit(self) -> None:
            self.commits += 1

        def rollback(self) -> None:
            self.rollbacks += 1

        def flush(self) -> None:
            self.flushes += 1

    default_session = FakeSession()
    with UnitOfWork.from_session(default_session):
        pass

    no_commit_session = FakeSession()
    with UnitOfWork.from_session(no_commit_session, commit_on_exit=False):
        pass

    assert default_session.commits == 1
    assert default_session.rollbacks == 0
    assert no_commit_session.commits == 0
    assert no_commit_session.rollbacks == 0
    assert no_commit_session.flushes == 1


def test_seed_void_status_can_see_uncommitted_seed_order(db_session):
    cashier = seed_staff(
        db_session,
        staff_id="M1002",
        account="cashier01",
        role=StaffRole.CASHIER,
    )
    admin = seed_staff(
        db_session,
        staff_id="M1001",
        account="admin01",
        role=StaffRole.ADMIN,
    )
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(
        db_session,
        batch_id="BAT-SEED-FLUSH",
        product_id=product.product_id,
        shelf_stock="5",
    )
    transaction_time = datetime(2026, 5, 28, 10, 30, 0)
    order_id = "ORD202605280001"

    create_seed_order(
        db_session,
        order_id=order_id,
        staff_id=cashier.staff_id,
        member_id=None,
        lines=[
            CartLine(
                batch_id=batch.batch_id,
                product_id=product.product_id,
                product_name=product.product_name,
                quantity=1,
                unit_price=product.retail_price,
            )
        ],
        transaction_time=transaction_time,
    )

    apply_seed_order_status(
        db_session,
        order_id=order_id,
        target_status=int(OrderStatus.PENDING_VOID),
        cashier_id=cashier.staff_id,
        admin_id=admin.staff_id,
        transaction_time=transaction_time,
    )

    assert db_session.get(seed_module.Order, order_id).order_status == int(
        OrderStatus.PENDING_VOID
    )


def test_generate_shelf_location_uses_current_stock_service_rules():
    rng = Random(20260527)
    locations = [generate_shelf_location(rng) for _ in range(500)]

    assert all(StockService.normalize_shelf_location(item) == item for item in locations)
    summary = validate_shelf_locations(locations)
    assert summary.total == 500
    assert summary.valid == 500
    assert summary.invalid == 0


def test_validation_rejects_invalid_shelf_locations():
    summary = _valid_large_validation_summary()
    invalid_summary = replace(summary, shelf_valid=1399, shelf_invalid=1)

    with pytest.raises(RuntimeError, match="invalid shelf"):
        assert_validation_passes(invalid_summary)


def test_large_validation_summary_passes_required_coverage():
    assert_validation_passes(_valid_large_validation_summary())


def test_large_validation_rejects_missing_completed_orders():
    summary = _valid_large_validation_summary()
    missing_completed = replace(summary, order_status_counts={1: 15, 2: 15, 3: 15})

    with pytest.raises(RuntimeError, match="completed orders"):
        assert_validation_passes(missing_completed)


def test_validation_rejects_unknown_member_levels():
    summary = _valid_large_validation_summary()
    unknown_level = replace(summary, member_level_counts={**summary.member_level_counts, "vip": 1})

    with pytest.raises(RuntimeError, match="unknown member level"):
        assert_validation_passes(unknown_level)


def test_format_validation_summary_includes_key_signals():
    output = format_validation_summary(_valid_large_validation_summary())

    assert "Validation summary for seed=20260527 scale=large mode=clear as_of=2026-05-27" in output
    assert "Table counts:" in output
    assert "Demo accounts: ok" in output
    assert "Shelf locations: total=1400 valid=1400 invalid=0" in output
    assert "Order dates: 2025-06-01 to 2026-05-27 (days=361 weeks=52 months=12)" in output
    assert "Promotion statuses: active=28 expired=10 inactive=4 not_started=8" in output
    assert "Historical promotion hits: bogo=40 discount=120 member_level=30 reduction=90" in output
    assert "Order statuses: 0=19955 1=15 2=15 3=15" in output
    assert (
        "Integrity: negative_stock_rows=0 invalid_promotion_relations=0 "
        "order_total_mismatches=0"
    ) in output


def test_plan_staff_keeps_required_demo_accounts():
    profile = resolve_scale_profile("large")
    staff = plan_staff(profile, Random(20260527))
    by_account = {item.account: item for item in staff}

    assert by_account["admin01"].role == 0
    assert by_account["cashier01"].role == 1
    assert by_account["warehouse01"].role == 2
    assert by_account["finance01"].role == 3
    assert all(
        by_account[account].active
        for account in ["admin01", "cashier01", "warehouse01", "finance01"]
    )


def test_plan_members_includes_all_member_levels():
    profile = resolve_scale_profile("medium")
    members = plan_members(profile, Random(20260527))
    levels = {item.member_level for item in members}

    assert {"standard", "bronze", "silver", "gold", "platinum", "diamond"} <= levels


def test_plan_products_and_batches_hits_profile_counts_and_valid_locations():
    profile = resolve_scale_profile("small")
    products, batches = plan_products_and_batches(
        profile,
        Random(20260527),
        as_of=date(2026, 5, 27),
    )

    assert len(products) == profile.products
    assert len(batches) == profile.batches
    assert len({item.product_id for item in products}) == profile.products
    assert len({item.batch_id for item in batches}) == profile.batches
    assert all(item.expiry_date >= item.manufacture_date for item in batches)
    assert (
        validate_shelf_locations(
            [item.shelf_location for item in batches if item.shelf_location]
        ).invalid
        == 0
    )


def test_realistic_seed_ids_follow_application_generation_formats():
    profile = resolve_scale_profile("small")
    as_of = date(2026, 5, 27)
    products, batches = plan_products_and_batches(
        profile,
        Random(20260527),
        as_of=as_of,
    )
    members = plan_members(profile, Random(20260527), as_of=as_of)
    promotions = plan_promotions(
        profile,
        Random(20260527),
        as_of,
        product_ids=[item.product_id for item in products],
    )

    assert all(re.fullmatch(r"PRD20260527\d{4}", item.product_id) for item in products)
    assert all(re.fullmatch(r"BAT20260527\d{4}", item.batch_id) for item in batches)
    assert all(re.fullmatch(r"VIP20260527\d{4}", item.member_id) for item in members)
    assert all(re.fullmatch(r"DIS2026-\d{2}", item.strategy_id) for item in promotions)


def test_product_and_batch_plan_is_deterministic_and_anchored_to_as_of():
    profile = resolve_scale_profile("small")
    as_of = date(2024, 2, 20)

    first = plan_products_and_batches(profile, Random(20260527), as_of=as_of)
    second = plan_products_and_batches(profile, Random(20260527), as_of=as_of)
    _products, batches = first
    order_start, _order_end = month_window(as_of)

    assert first == second
    assert min(item.manufacture_date for item in batches) >= order_start - date.resolution * 119
    assert max(item.manufacture_date for item in batches) <= order_start - date.resolution * 7
    assert all(
        item.manufacture_date <= order_start and item.expiry_date > as_of
        for item in batches
        if item.batch_status == 1
    )


def test_archived_batches_have_no_stock_or_shelf_location():
    profile = resolve_scale_profile("small")
    _products, batches = plan_products_and_batches(
        profile,
        Random(20260527),
        as_of=date(2026, 5, 27),
    )

    archived = [item for item in batches if item.batch_status == 0]

    assert archived
    assert all(item.warehouse_stock == 0 for item in archived)
    assert all(item.shelf_stock == 0 for item in archived)
    assert all(item.shelf_location is None for item in archived)


def test_generated_product_units_match_product_service_validator():
    profile = resolve_scale_profile("small")
    products, _batches = plan_products_and_batches(
        profile,
        Random(20260527),
        as_of=date(2026, 5, 27),
    )

    assert all(
        ProductService._normalize_unit({"unit": item.unit}) == item.unit for item in products
    )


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


def test_large_order_status_plan_includes_required_void_statuses():
    profile = resolve_scale_profile("large")
    statuses = plan_order_statuses(profile, Random(20260527))
    counts = Counter(statuses)

    assert len(statuses) == profile.orders
    assert counts[0] > 19000
    assert counts[1] >= 15
    assert counts[2] >= 15
    assert counts[3] >= 15


def test_cart_line_builder_excludes_expired_batches_for_reference_date():
    product = Product(
        product_id="PRD_VALID",
        supplier_id="SUP001",
        product_name="Valid Product",
        unit="piece",
        retail_price=Decimal("12.50"),
        product_status=0,
        category="test",
    )
    expired = ProductBatch(
        batch_id="BAT_EXPIRED",
        product_id=product.product_id,
        manufacture_date=date(2026, 1, 1),
        expiry_date=date(2026, 5, 26),
        purchase_price=Decimal("8.00"),
        warehouse_stock=0,
        shelf_stock=5,
        shelf_location="A-01-01",
        batch_status=1,
        product=product,
    )
    valid = ProductBatch(
        batch_id="BAT_VALID",
        product_id=product.product_id,
        manufacture_date=date(2026, 1, 1),
        expiry_date=date(2026, 5, 27),
        purchase_price=Decimal("8.00"),
        warehouse_stock=0,
        shelf_stock=5,
        shelf_location="A-01-02",
        batch_status=1,
        product=product,
    )

    lines = build_cart_lines_from_batches(
        Random(0),
        [expired, valid],
        on_date=date(2026, 5, 27),
    )

    assert [line.batch_id for line in lines] == ["BAT_VALID"]


def test_cart_line_builder_excludes_future_manufactured_batches_for_reference_date():
    product = Product(
        product_id="PRD_VALID",
        supplier_id="SUP001",
        product_name="Valid Product",
        unit="piece",
        retail_price=Decimal("12.50"),
        product_status=0,
        category="test",
    )
    future = ProductBatch(
        batch_id="BAT_FUTURE",
        product_id=product.product_id,
        manufacture_date=date(2026, 5, 28),
        expiry_date=date(2026, 12, 31),
        purchase_price=Decimal("8.00"),
        warehouse_stock=0,
        shelf_stock=5,
        shelf_location="A-01-01",
        batch_status=1,
        product=product,
    )
    valid = ProductBatch(
        batch_id="BAT_VALID",
        product_id=product.product_id,
        manufacture_date=date(2026, 5, 27),
        expiry_date=date(2026, 12, 31),
        purchase_price=Decimal("8.00"),
        warehouse_stock=0,
        shelf_stock=5,
        shelf_location="A-01-02",
        batch_status=1,
        product=product,
    )

    lines = build_cart_lines_from_batches(
        Random(0),
        [future, valid],
        on_date=date(2026, 5, 27),
    )

    assert [line.batch_id for line in lines] == ["BAT_VALID"]


def test_cart_line_builder_requires_historical_reference_date():
    with pytest.raises(ValueError, match="on_date"):
        build_cart_lines_from_batches(Random(0), [])


def test_large_promotion_plan_has_required_as_of_status_distribution():
    profile = resolve_scale_profile("large")
    plans = plan_promotions(
        profile,
        Random(20260527),
        date(2026, 5, 27),
        product_ids=[f"PRD{i:04d}" for i in range(1, 80)],
    )
    counts = Counter(classify_planned_promotion(item, date(2026, 5, 27)) for item in plans)

    assert len(plans) == 50
    assert counts["active"] == 28
    assert counts["not_started"] == 8
    assert counts["expired"] == 10
    assert counts["inactive"] == 4


def test_promotion_plan_contains_historical_hit_requirements_for_all_core_types():
    profile = resolve_scale_profile("large")
    plans = plan_promotions(
        profile,
        Random(20260527),
        date(2026, 5, 27),
        product_ids=[f"PRD{i:04d}" for i in range(1, 80)],
    )

    requirements = {item.hit_requirement for item in plans if item.hit_requirement is not None}

    assert PromotionHitRequirement.PRODUCT_DISCOUNT in requirements
    assert PromotionHitRequirement.ORDER_REDUCTION in requirements
    assert PromotionHitRequirement.PRODUCT_BOGO in requirements
    assert PromotionHitRequirement.MEMBER_LEVEL in requirements


def test_not_started_promotions_start_after_as_of_and_have_no_hit_requirement():
    profile = resolve_scale_profile("large")
    as_of = date(2026, 5, 27)
    plans = plan_promotions(
        profile,
        Random(20260527),
        as_of,
        product_ids=[f"PRD{i:04d}" for i in range(1, 80)],
    )

    not_started = [
        item for item in plans if classify_planned_promotion(item, as_of) == "not_started"
    ]

    assert not_started
    assert all(item.start_time.date() > as_of for item in not_started)
    assert all(item.hit_requirement is None for item in not_started)


def test_expired_promotions_overlap_earlier_historical_order_window():
    profile = resolve_scale_profile("large")
    as_of = date(2026, 5, 27)
    order_start, _order_end = month_window(as_of)
    plans = plan_promotions(
        profile,
        Random(20260527),
        as_of,
        product_ids=[f"PRD{i:04d}" for i in range(1, 80)],
    )

    expired = [item for item in plans if classify_planned_promotion(item, as_of) == "expired"]

    assert expired
    assert any(
        item.start_time.date() >= order_start and item.end_time.date() < as_of
        for item in expired
        if item.end_time is not None
    )


def test_clear_mode_requires_yes_flag():
    with pytest.raises(SystemExit):
        parse_args(["--mode", "clear", "--scale", "small"])


def test_clear_mode_accepts_yes_flag():
    args = parse_args(
        ["--mode", "clear", "--scale", "small", "--yes", "--seed", "99", "--as-of", "2026-05-27"]
    )

    assert args.mode == "clear"
    assert args.yes is True
    assert args.seed == 99
    assert args.as_of.isoformat() == "2026-05-27"


def test_append_preflight_rejects_duplicate_generated_identity_values():
    identities = GeneratedIdentitySet(
        staff_ids=["M1001"],
        accounts=["admin01", "admin01"],
        supplier_ids=[],
        product_ids=[],
        batch_ids=[],
        member_ids=[],
        member_phones=[],
        strategy_ids=[],
        order_ids=[],
    )

    with pytest.raises(AppendUniquenessError, match="accounts"):
        preflight_unique_identity_sets(identities)


def test_append_preflight_rejects_existing_db_identity_conflicts():
    identities = GeneratedIdentitySet(
        staff_ids=["M1001"],
        accounts=["admin01"],
        supplier_ids=[],
        product_ids=[],
        batch_ids=[],
        member_ids=[],
        member_phones=["13900000001"],
        strategy_ids=[],
        order_ids=[],
    )
    existing = {
        "staff_ids": {"M1001"},
        "accounts": set(),
        "supplier_ids": set(),
        "product_ids": set(),
        "batch_ids": set(),
        "member_ids": set(),
        "member_phones": {"13900000001"},
        "strategy_ids": set(),
        "order_ids": set(),
    }

    with pytest.raises(AppendUniquenessError, match="existing database"):
        raise_if_existing_identity_conflicts(identities, existing)


def test_append_mode_stops_after_preflight_before_inserting(monkeypatch):
    identities = GeneratedIdentitySet(
        staff_ids=[],
        accounts=[],
        supplier_ids=[],
        product_ids=[],
        batch_ids=[],
        member_ids=[],
        member_phones=[],
        strategy_ids=[],
        order_ids=[],
    )
    args = SimpleNamespace(
        seed=1,
        mode="append",
        as_of=date(2026, 5, 27),
        batch_size=10,
    )
    preflight_calls = []

    monkeypatch.setattr(seed_module, "plan_staff", lambda profile, rng: [])
    monkeypatch.setattr(seed_module, "plan_suppliers", lambda profile, rng: [])
    monkeypatch.setattr(
        seed_module,
        "plan_products_and_batches",
        lambda profile, rng, *, as_of: ([], []),
    )
    monkeypatch.setattr(seed_module, "plan_members", lambda profile, rng, *, as_of: [])
    monkeypatch.setattr(
        seed_module,
        "plan_promotions",
        lambda profile, rng, as_of, *, product_ids: [],
    )
    monkeypatch.setattr(seed_module, "build_order_times", lambda profile, rng, as_of: [])
    monkeypatch.setattr(seed_module, "plan_order_statuses", lambda profile, rng: [])
    monkeypatch.setattr(seed_module, "build_generated_identities", lambda **kwargs: identities)
    monkeypatch.setattr(
        seed_module,
        "preflight_no_db_identity_conflicts",
        lambda session, generated: preflight_calls.append(generated),
    )

    def fail_insert(*args, **kwargs):
        raise AssertionError("append mode must not insert data")

    for helper_name in [
        "insert_staff",
        "insert_suppliers",
        "insert_products",
        "insert_batches",
        "insert_members",
        "insert_promotions",
        "generate_orders",
        "add_supplemental_logs",
    ]:
        monkeypatch.setattr(seed_module, helper_name, fail_insert)

    with pytest.raises(RuntimeError, match="append mode is preflight-only"):
        run_seed(object(), profile=resolve_scale_profile("small"), args=args)

    assert preflight_calls == [identities]


def test_clear_mode_commits_once_after_validation(monkeypatch):
    identities = GeneratedIdentitySet(
        staff_ids=[],
        accounts=[],
        supplier_ids=[],
        product_ids=[],
        batch_ids=[],
        member_ids=[],
        member_phones=[],
        strategy_ids=[],
        order_ids=[],
    )
    events: list[str] = []

    class FakeSession:
        def flush(self) -> None:
            events.append("flush")

        def commit(self) -> None:
            events.append("commit")

        def rollback(self) -> None:
            events.append("rollback")

    args = SimpleNamespace(
        seed=1,
        mode="clear",
        as_of=date(2026, 5, 27),
        batch_size=10,
    )
    summary = _valid_large_validation_summary()

    monkeypatch.setattr(seed_module, "plan_staff", lambda profile, rng: [])
    monkeypatch.setattr(seed_module, "plan_suppliers", lambda profile, rng: [])
    monkeypatch.setattr(
        seed_module,
        "plan_products_and_batches",
        lambda profile, rng, *, as_of: ([], []),
    )
    monkeypatch.setattr(seed_module, "plan_members", lambda profile, rng, *, as_of: [])
    monkeypatch.setattr(
        seed_module,
        "plan_promotions",
        lambda profile, rng, as_of, *, product_ids: [],
    )
    monkeypatch.setattr(seed_module, "build_order_times", lambda profile, rng, as_of: [])
    monkeypatch.setattr(seed_module, "plan_order_statuses", lambda profile, rng: [])
    monkeypatch.setattr(seed_module, "build_generated_identities", lambda **kwargs: identities)

    for helper_name in [
        "clear_core_tables",
        "insert_staff",
        "insert_suppliers",
        "insert_products",
        "insert_batches",
        "insert_members",
        "insert_promotions",
        "generate_orders",
        "add_supplemental_logs",
    ]:
        monkeypatch.setattr(
            seed_module,
            helper_name,
            lambda *args, helper_name=helper_name, **kwargs: events.append(helper_name),
        )

    def collect_summary(*args, **kwargs):
        events.append("collect_validation_summary")
        return summary

    def assert_summary(candidate):
        events.append("assert_validation_passes")
        assert candidate is summary

    monkeypatch.setattr(seed_module, "collect_validation_summary", collect_summary)
    monkeypatch.setattr(seed_module, "assert_validation_passes", assert_summary)

    assert run_seed(FakeSession(), profile=resolve_scale_profile("small"), args=args) is summary
    assert events == [
        "clear_core_tables",
        "insert_staff",
        "insert_suppliers",
        "insert_products",
        "insert_batches",
        "insert_members",
        "insert_promotions",
        "flush",
        "generate_orders",
        "add_supplemental_logs",
        "flush",
        "collect_validation_summary",
        "assert_validation_passes",
        "commit",
    ]
