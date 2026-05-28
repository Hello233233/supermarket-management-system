from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import Boolean, Integer, SmallInteger, select
from sqlalchemy.dialects import mssql

from app.models.enums import PromotionType, RecordStatus
from app.models.order_detail import OrderDetail
from app.models.product_batch import ProductBatch
from app.models.promotion import PromotionStrategy
from app.repositories.product_batch_repository import ProductBatchRepository
from app.repositories.promotion_repository import (
    PromotionRepository,
    _is_not_permanent_condition,
    _is_permanent_condition,
)
from app.services.checkout_service import CheckoutService
from app.services.promotion_admin_service import PromotionAdminService
from app.services.stock_service import StockService
from app.utils.errors import ValidationError
from tests.conftest import seed_product_graph


def test_phase22_models_expose_integer_stock_batch_status_and_permanent_flag() -> None:
    assert isinstance(ProductBatch.__table__.c.WarehouseStock.type, Integer)
    assert isinstance(ProductBatch.__table__.c.ShelfStock.type, Integer)
    assert isinstance(ProductBatch.__table__.c.BatchStatus.type, SmallInteger)
    assert ProductBatch.__table__.c.BatchStatus.nullable is False
    assert isinstance(OrderDetail.__table__.c.Quantity.type, Integer)
    assert isinstance(PromotionStrategy.__table__.c.IsPermanent.type, Boolean)
    assert PromotionStrategy.__table__.c.IsPermanent.nullable is False
    assert PromotionStrategy.__table__.c.EndTime.nullable is True

    batch = ProductBatch(warehouse_stock=2, shelf_stock=3, batch_status=0)

    assert batch.total_stock == 5
    assert batch.is_archived is True


def test_phase22_promotion_bit_conditions_compile_for_sql_server() -> None:
    permanent_sql = str(
        select(PromotionStrategy)
        .where(_is_permanent_condition())
        .compile(dialect=mssql.dialect())
    )
    not_permanent_sql = str(
        select(PromotionStrategy)
        .where(_is_not_permanent_condition())
        .compile(dialect=mssql.dialect())
    )

    assert "[PromotionStrategies].[IsPermanent] = 1" in permanent_sql
    assert "[PromotionStrategies].[IsPermanent] = 0" in not_permanent_sql
    assert " IS 1" not in permanent_sql
    assert " IS 0" not in not_permanent_sql


def test_phase22_promotion_model_is_active_handles_permanent_null_end_time() -> None:
    now = datetime(2026, 5, 13, 12, 0, 0)
    active_permanent = PromotionStrategy(
        strategy_id="PROMO-PERM",
        strategy_name="Permanent",
        discount_type=PromotionType.DISCOUNT.value,
        start_time=now - timedelta(days=1),
        end_time=None,
        is_permanent_flag=True,
        status=RecordStatus.ACTIVE.value,
    )
    future_permanent = PromotionStrategy(
        strategy_id="PROMO-FUTURE",
        strategy_name="Future Permanent",
        discount_type=PromotionType.DISCOUNT.value,
        start_time=now + timedelta(days=1),
        end_time=None,
        is_permanent_flag=True,
        status=RecordStatus.ACTIVE.value,
    )
    expired_normal = PromotionStrategy(
        strategy_id="PROMO-OLD",
        strategy_name="Expired",
        discount_type=PromotionType.DISCOUNT.value,
        start_time=now - timedelta(days=2),
        end_time=now - timedelta(seconds=1),
        is_permanent_flag=False,
        status=RecordStatus.ACTIVE.value,
    )

    assert active_permanent.is_active(now) is True
    assert active_permanent.is_permanent is True
    assert future_permanent.is_active(now) is False
    assert expired_normal.is_active(now) is False


def test_phase22_integer_quantity_helpers_return_ints_and_reject_fractional_values() -> None:
    assert StockService._normalize("2.000") == 2
    assert isinstance(StockService._normalize("2.000"), int)

    aggregated = CheckoutService._aggregate_items(
        [{"batchId": "B001", "quantity": "1"}, {"batch_id": "B001", "quantity": "2.000"}]
    )

    assert aggregated == {"B001": 3}
    assert isinstance(aggregated["B001"], int)

    with pytest.raises(ValidationError):
        StockService._normalize("1.500")
    with pytest.raises(ValidationError):
        CheckoutService._aggregate_items([{"batchId": "B001", "quantity": "1.500"}])


def test_phase22_product_batch_repository_filters_archived_batches(db_session) -> None:
    seed_product_graph(db_session)
    today = date.today()
    active = ProductBatch(
        batch_id="B-ACTIVE",
        product_id="PRD1",
        manufacture_date=today - timedelta(days=1),
        expiry_date=today + timedelta(days=10),
        purchase_price=8,
        warehouse_stock=1,
        shelf_stock=2,
        shelf_location="A-01-01",
        batch_status=1,
    )
    archived = ProductBatch(
        batch_id="B-ARCHIVED",
        product_id="PRD1",
        manufacture_date=today - timedelta(days=1),
        expiry_date=today + timedelta(days=10),
        purchase_price=8,
        warehouse_stock=1,
        shelf_stock=2,
        shelf_location="A-01-02",
        batch_status=0,
    )
    db_session.add_all([active, archived])
    db_session.commit()

    repository = ProductBatchRepository(db_session)

    assert [batch.batch_id for batch in repository.list_by_product("PRD1")] == ["B-ACTIVE"]
    listed_with_archived = repository.list_by_product("PRD1", include_archived=True)
    assert [batch.batch_id for batch in listed_with_archived] == [
        "B-ACTIVE",
        "B-ARCHIVED",
    ]
    assert [batch.batch_id for batch in repository.list_sellable_batches("PRD1")] == ["B-ACTIVE"]
    assert [
        batch.batch_id
        for batch in repository.list_for_shelf_workbench(state="sellable", on_date=today)
    ] == ["B-ACTIVE"]
    assert [
        batch.batch_id
        for batch in repository.list_for_shelf_workbench(
            state="sellable",
            on_date=today,
            include_archived=True,
        )
    ] == ["B-ACTIVE", "B-ARCHIVED"]


def test_phase22_promotion_admin_sets_permanent_flag_and_requires_end_when_cancelled(
    db_session,
) -> None:
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-PERM",
        "strategy_name": "Permanent Promotion",
        "discount_type": PromotionType.DISCOUNT.value,
        "discount_value": "10",
        "threshold_amount": "100.00",
        "start_time": tomorrow,
        "end_time": end_date,
        "permanent": "1",
        "status": "1",
    }

    service = PromotionAdminService(db_session)
    strategy = service.create_strategy(payload, actor_id="A001")

    assert strategy.is_permanent_flag is True
    assert strategy.end_time is None

    with pytest.raises(ValidationError, match="非永久生效促销必须填写结束时间"):
        service.update_strategy("PROMO-PERM", {"permanent": "0"}, actor_id="A001")


def test_phase22_promotion_admin_derives_business_statuses() -> None:
    now = datetime(2026, 5, 13, 12, 0, 0)

    def strategy(**overrides) -> PromotionStrategy:
        data = {
            "strategy_id": "PROMO",
            "strategy_name": "Promotion",
            "discount_type": PromotionType.DISCOUNT.value,
            "start_time": now - timedelta(days=1),
            "end_time": now + timedelta(days=1),
            "is_permanent_flag": False,
            "status": RecordStatus.ACTIVE.value,
        }
        data.update(overrides)
        return PromotionStrategy(**data)

    assert (
        PromotionAdminService.derive_business_status(
            strategy(status=RecordStatus.INACTIVE.value),
            now=now,
        )
        == "inactive"
    )
    assert (
        PromotionAdminService.derive_business_status(
            strategy(start_time=now + timedelta(days=1), end_time=None, is_permanent_flag=True),
            now=now,
        )
        == "not_started"
    )
    assert (
        PromotionAdminService.derive_business_status(
            strategy(end_time=None, is_permanent_flag=True),
            now=now,
        )
        == "permanent-active"
    )
    assert (
        PromotionAdminService.derive_business_status(
            strategy(end_time=now - timedelta(seconds=1)),
            now=now,
        )
        == "expired"
    )
    assert PromotionAdminService.derive_business_status(strategy(), now=now) == "active"


def test_phase22_promotion_repository_filters_permanent_and_business_statuses(
    db_session,
) -> None:
    now = datetime(2026, 5, 13, 12, 0, 0)

    def add_strategy(
        strategy_id: str,
        *,
        start_time: datetime,
        end_time: datetime | None,
        is_permanent_flag: bool,
        status: int = RecordStatus.ACTIVE.value,
    ) -> None:
        db_session.add(
            PromotionStrategy(
                strategy_id=strategy_id,
                strategy_name=strategy_id,
                discount_type=PromotionType.DISCOUNT.value,
                discount_value=0.10,
                threshold_amount=100,
                start_time=start_time,
                end_time=end_time,
                is_permanent_flag=is_permanent_flag,
                status=status,
            )
        )

    add_strategy(
        "PROMO-ACTIVE",
        start_time=now - timedelta(days=1),
        end_time=now + timedelta(days=1),
        is_permanent_flag=False,
    )
    add_strategy(
        "PROMO-PERM-ACTIVE",
        start_time=now - timedelta(days=1),
        end_time=None,
        is_permanent_flag=True,
    )
    add_strategy(
        "PROMO-PERM-FUTURE",
        start_time=now + timedelta(days=1),
        end_time=None,
        is_permanent_flag=True,
    )
    add_strategy(
        "PROMO-EXPIRED",
        start_time=now - timedelta(days=2),
        end_time=now - timedelta(seconds=1),
        is_permanent_flag=False,
    )
    add_strategy(
        "PROMO-INACTIVE",
        start_time=now - timedelta(days=1),
        end_time=now + timedelta(days=1),
        is_permanent_flag=False,
        status=RecordStatus.INACTIVE.value,
    )
    db_session.commit()

    repository = PromotionRepository(db_session)

    assert [item.strategy_id for item in repository.list_active(when=now)] == [
        "PROMO-ACTIVE",
        "PROMO-PERM-ACTIVE",
    ]
    assert {
        item.strategy_id
        for item in repository.list_filtered(keywords=(), status="active", now=now)
    } == {"PROMO-ACTIVE", "PROMO-PERM-ACTIVE"}
    assert {
        item.strategy_id
        for item in repository.list_filtered(keywords=(), status="not_started", now=now)
    } == {"PROMO-PERM-FUTURE"}
    assert {
        item.strategy_id
        for item in repository.list_filtered(keywords=(), status="expired", now=now)
    } == {"PROMO-EXPIRED"}
    assert {
        item.strategy_id
        for item in repository.list_filtered(keywords=(), permanent="1", now=now)
    } == {"PROMO-PERM-ACTIVE", "PROMO-PERM-FUTURE"}


def test_phase22_promotion_repository_paginated_filter_returns_page_and_total(
    db_session,
) -> None:
    now = datetime(2026, 5, 13, 12, 0, 0)
    for index in range(1, 22):
        db_session.add(
            PromotionStrategy(
                strategy_id=f"PROMO-PAGE-{index:02d}",
                strategy_name=f"Page Promotion {index:02d}",
                discount_type=PromotionType.DISCOUNT.value,
                discount_value=0.10,
                threshold_amount=100,
                start_time=now + timedelta(seconds=index),
                end_time=now + timedelta(days=7),
                is_permanent_flag=False,
                status=RecordStatus.ACTIVE.value,
            )
        )
    db_session.commit()

    repository = PromotionRepository(db_session)
    items, total = repository.list_filtered_paginated(
        keywords=("PROMO-PAGE",),
        page=2,
        page_size=20,
        now=now,
    )

    assert total == 21
    assert [item.strategy_id for item in items] == ["PROMO-PAGE-01"]
