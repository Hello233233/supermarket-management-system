from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app.models.enums import PromotionType
from app.models.member import Member
from app.models.promotion import PromotionStrategy
from app.services.promotion_admin_service import PromotionAdminService
from app.services.promotion_engine import CartLine, PromotionEngine
from app.utils.errors import ValidationError
from tests.conftest import seed_product_graph


class StubPromotionRepository:
    def __init__(self, strategies: list[PromotionStrategy]) -> None:
        self._strategies = strategies

    def list_active(self, *, when: datetime | None = None) -> list[PromotionStrategy]:
        current_time = when or datetime.utcnow()
        return [strategy for strategy in self._strategies if strategy.is_active(current_time)]


def _promotion(
    *,
    strategy_id: str,
    strategy_name: str,
    discount_type: str,
    discount_value: str | None = None,
    threshold_amount: str | None = None,
    member_level_req: str | None = None,
    product_id: str | None = None,
) -> PromotionStrategy:
    now = datetime.utcnow()
    return PromotionStrategy(
        strategy_id=strategy_id,
        strategy_name=strategy_name,
        discount_type=discount_type,
        discount_value=Decimal(discount_value) if discount_value is not None else None,
        threshold_amount=Decimal(threshold_amount) if threshold_amount is not None else None,
        member_level_req=member_level_req,
        start_time=now - timedelta(days=1),
        end_time=now + timedelta(days=1),
        status=1,
        remarks=None,
        product_id=product_id,
    )


def _member(level: str = "gold") -> Member:
    return Member(
        member_id="M001",
        member_name="VIP",
        birthday=date(1998, 1, 1),
        member_phone="13900000000",
        points=Decimal("30.00"),
        member_level=level,
    )


def test_promotion_engine_applies_product_then_order_promotions_in_fixed_order() -> None:
    engine = PromotionEngine(
        StubPromotionRepository(
            [
                _promotion(
                    strategy_id="PROMO-PRODUCT",
                    strategy_name="Milk 10% Off",
                    discount_type="discount",
                    discount_value="0.10",
                    product_id="PRD1",
                ),
                _promotion(
                    strategy_id="PROMO-MEMBER",
                    strategy_name="Gold 5% Off",
                    discount_type="discount",
                    discount_value="0.05",
                    member_level_req="gold",
                ),
                _promotion(
                    strategy_id="PROMO-ORDER",
                    strategy_name="Spend 20 Save 5",
                    discount_type="reduction",
                    discount_value="5.00",
                    threshold_amount="20.00",
                ),
            ]
        )
    )

    evaluation = engine.evaluate(
        [
            CartLine(
                batch_id="B001",
                product_id="PRD1",
                product_name="Milk",
                quantity=Decimal("2.000"),
                unit_price=Decimal("12.50"),
            )
        ],
        member=_member("gold"),
    )

    assert evaluation.total_amount == Decimal("25.00")
    assert evaluation.discount_amount == Decimal("7.50")
    assert evaluation.actual_amount == Decimal("17.50")
    assert [item.strategy_id for item in evaluation.applied_promotions] == [
        "PROMO-PRODUCT",
        "PROMO-ORDER",
    ]


def test_promotion_engine_prefers_member_discount_when_it_beats_product_promotion() -> None:
    engine = PromotionEngine(
        StubPromotionRepository(
            [
                _promotion(
                    strategy_id="PROMO-PRODUCT",
                    strategy_name="Tea 10% Off",
                    discount_type="discount",
                    discount_value="0.10",
                    product_id="PRD2",
                ),
                _promotion(
                    strategy_id="PROMO-MEMBER",
                    strategy_name="Gold 20% Off",
                    discount_type="discount",
                    discount_value="0.20",
                    member_level_req="gold",
                ),
            ]
        )
    )

    evaluation = engine.evaluate(
        [
            CartLine(
                batch_id="B002",
                product_id="PRD2",
                product_name="Tea",
                quantity=Decimal("2.000"),
                unit_price=Decimal("10.00"),
            )
        ],
        member=_member("gold"),
    )

    assert evaluation.total_amount == Decimal("20.00")
    assert evaluation.discount_amount == Decimal("4.00")
    assert evaluation.actual_amount == Decimal("16.00")
    assert [item.strategy_id for item in evaluation.applied_promotions] == ["PROMO-MEMBER"]


def test_promotion_engine_ignores_undefined_member_level_requirement() -> None:
    engine = PromotionEngine(
        StubPromotionRepository(
            [
                _promotion(
                    strategy_id="PROMO-UNKNOWN",
                    strategy_name="Unknown Level 50% Off",
                    discount_type="discount",
                    discount_value="0.50",
                    member_level_req="black",
                ),
            ]
        )
    )

    evaluation = engine.evaluate(
        [
            CartLine(
                batch_id="B003",
                product_id="PRD3",
                product_name="Coffee",
                quantity=Decimal("1.000"),
                unit_price=Decimal("30.00"),
            )
        ],
        member=_member("black"),
    )

    assert evaluation.discount_amount == Decimal("0.00")
    assert evaluation.applied_promotions == []


def test_promotion_admin_rejects_undefined_member_level(db_session) -> None:
    payload = {
        "strategy_id": "PROMO-UNKNOWN",
        "strategy_name": "Unknown Level 50% Off",
        "discount_type": "discount",
        "discount_value": "50",
        "member_level_req": "black",
        "start_time": "2026-04-01",
        "end_time": "2026-04-30",
        "status": "1",
    }

    with pytest.raises(ValidationError):
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")


def test_bogo_rejects_fractional_quantities() -> None:
    strategy = _promotion(
        strategy_id="PROMO-BOGO",
        strategy_name="Buy One Get One",
        discount_type="bogo",
        product_id="PRD3",
    )

    discount = PromotionEngine._compute_discount(
        strategy,
        base_amount=Decimal("15.00"),
        quantity=Decimal("1.500"),
    )

    assert discount == Decimal("0.00")


def test_promotion_admin_rejects_start_time_exceeding_one_year(db_session) -> None:
    from datetime import date, timedelta

    far_future = (date.today() + timedelta(days=366)).isoformat()
    payload = {
        "strategy_id": "PROMO-FAR",
        "strategy_name": "Far Future Start",
        "discount_type": "discount",
        "discount_value": "10",
        "threshold_amount": "100.00",
        "start_time": far_future,
        "end_time": far_future,
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "开始时间不能超过一年后" in str(exc_info.value)


def test_promotion_admin_accepts_start_time_within_one_year(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-NEAR",
        "strategy_name": "Near Future Start",
        "discount_type": "discount",
        "discount_value": "10",
        "threshold_amount": "100.00",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    strategy = PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert strategy.strategy_id == "PROMO-NEAR"


def test_promotion_admin_permanent_payload_sets_far_future_end_time(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    payload = {
        "strategy_id": "PROMO-PERM",
        "strategy_name": "Permanent Promotion",
        "discount_type": "discount",
        "discount_value": "10",
        "threshold_amount": "100.00",
        "start_time": tomorrow,
        "end_time": tomorrow,
        "permanent": "1",
        "status": "1",
    }
    strategy = PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert strategy.end_time.year == 9999
    assert strategy.end_time.month == 12
    assert strategy.end_time.day == 31


def test_promotion_admin_permanent_does_not_relax_start_time_validation(db_session) -> None:
    from datetime import date, timedelta

    far_future = (date.today() + timedelta(days=400)).isoformat()
    payload = {
        "strategy_id": "PROMO-PERM-FAR",
        "strategy_name": "Permanent Far Start",
        "discount_type": "discount",
        "discount_value": "10",
        "threshold_amount": "100.00",
        "start_time": far_future,
        "end_time": far_future,
        "permanent": "1",
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "开始时间不能超过一年后" in str(exc_info.value)


def test_promotion_admin_update_with_permanent_sets_far_future_end(db_session) -> None:
    from datetime import date, datetime, timedelta

    tomorrow = datetime.combine(date.today() + timedelta(days=1), datetime.min.time())
    end_date = datetime.combine(date.today() + timedelta(days=31), datetime.max.time())

    seed_promotion = PromotionStrategy(
        strategy_id="PROMO-UPD-PERM",
        strategy_name="Update Permanent Test",
        discount_type="discount",
        discount_value=Decimal("0.10"),
        threshold_amount=Decimal("100.00"),
        start_time=tomorrow,
        end_time=end_date,
        status=1,
    )
    db_session.add(seed_promotion)
    db_session.flush()

    payload = {"permanent": "1"}
    strategy = PromotionAdminService(db_session).update_strategy(
        "PROMO-UPD-PERM", payload, actor_id="A001"
    )
    assert strategy.end_time.year == 9999


def test_promotion_admin_update_cancel_permanent_defaults_thirty_days(db_session) -> None:
    from datetime import date, datetime, timedelta

    start_dt = datetime.combine(date.today() + timedelta(days=1), datetime.min.time())
    far_end = datetime(9999, 12, 31, 23, 59, 59)

    seed_promotion = PromotionStrategy(
        strategy_id="PROMO-CANCEL-PERM",
        strategy_name="Cancel Permanent Test",
        discount_type="discount",
        discount_value=Decimal("0.10"),
        threshold_amount=Decimal("100.00"),
        start_time=start_dt,
        end_time=far_end,
        status=1,
    )
    db_session.add(seed_promotion)
    db_session.flush()

    payload = {"permanent": "0"}
    strategy = PromotionAdminService(db_session).update_strategy(
        "PROMO-CANCEL-PERM", payload, actor_id="A001"
    )
    expected_end = (date.today() + timedelta(days=30))
    assert strategy.end_time.date() == expected_end


def test_promotion_admin_update_cancel_permanent_with_json_false(db_session) -> None:
    """JSON API sends permanent=false (bool, not string) — must cancel permanent."""
    from datetime import date, datetime, timedelta

    start_dt = datetime.combine(date.today() + timedelta(days=1), datetime.min.time())
    far_end = datetime(9999, 12, 31, 23, 59, 59)

    seed_promotion = PromotionStrategy(
        strategy_id="PROMO-JSON-FALSE",
        strategy_name="JSON False Test",
        discount_type="discount",
        discount_value=Decimal("0.10"),
        threshold_amount=Decimal("100.00"),
        start_time=start_dt,
        end_time=far_end,
        status=1,
    )
    db_session.add(seed_promotion)
    db_session.flush()

    strategy = PromotionAdminService(db_session).update_strategy(
        "PROMO-JSON-FALSE", {"permanent": False}, actor_id="A001"
    )
    expected_end = (date.today() + timedelta(days=30))
    assert strategy.end_time.date() == expected_end


def test_promotion_admin_rejects_start_time_exceeding_one_year_boundary(db_session) -> None:
    from datetime import date, timedelta

    far_future = (date.today() + timedelta(days=367)).isoformat()
    payload = {
        "strategy_id": "PROMO-BOUNDARY",
        "strategy_name": "One Year Boundary",
        "discount_type": "discount",
        "discount_value": "10",
        "threshold_amount": "100.00",
        "start_time": far_future,
        "end_time": far_future,
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "开始时间不能超过一年后" in str(exc_info.value)


# ── Phase 17 T162: BOGO & REDUCTION backend unit tests ──

def test_bogo_threshold_amount_null_normalized_to_zero(db_session) -> None:
    seed_product_graph(db_session)
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-BOGO-NORM",
        "strategy_name": "BOGO Normalization Test",
        "discount_type": "bogo",
        "product_id": "PRD1",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    strategy = PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert strategy.threshold_amount == Decimal("0")
    assert strategy.discount_value is None


def test_bogo_threshold_amount_zero_accepted(db_session) -> None:
    seed_product_graph(db_session)
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-BOGO-ZERO",
        "strategy_name": "BOGO Zero Threshold",
        "discount_type": "bogo",
        "threshold_amount": "0",
        "product_id": "PRD1",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    strategy = PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert strategy.threshold_amount == Decimal("0")


def test_bogo_update_without_discount_type_still_normalizes_fields(db_session) -> None:
    seed_product_graph(db_session)
    from datetime import date, datetime, timedelta

    start_dt = datetime.combine(date.today() + timedelta(days=1), datetime.min.time())
    end_dt = datetime.combine(date.today() + timedelta(days=31), datetime.max.time())
    strategy = PromotionStrategy(
        strategy_id="PROMO-BOGO-UPDATE",
        strategy_name="BOGO Update",
        discount_type=PromotionType.BOGO.value,
        discount_value=None,
        threshold_amount=Decimal("0"),
        start_time=start_dt,
        end_time=end_dt,
        status=1,
        product_id="PRD1",
    )
    db_session.add(strategy)
    db_session.flush()

    updated = PromotionAdminService(db_session).update_strategy(
        "PROMO-BOGO-UPDATE",
        {
            "discount_value": "25",
            "threshold_amount": "",
        },
        actor_id="A001",
    )

    assert updated.discount_value is None
    assert updated.threshold_amount == Decimal("0")


def test_bogo_rejects_missing_product_id(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-BOGO-NOPRD",
        "strategy_name": "BOGO No Product",
        "discount_type": "bogo",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "必须指定商品" in str(exc_info.value)


def test_reduction_rejects_missing_threshold_amount(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-RED-NOTHR",
        "strategy_name": "Reduction No Threshold",
        "discount_type": "reduction",
        "discount_value": "10.00",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "必须填写门槛金额" in str(exc_info.value)


def test_reduction_rejects_zero_threshold_amount(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-RED-ZERO",
        "strategy_name": "Reduction Zero Threshold",
        "discount_type": "reduction",
        "discount_value": "10.00",
        "threshold_amount": "0",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "门槛金额必须大于 0" in str(exc_info.value)


def test_reduction_rejects_missing_discount_value(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-RED-NODISCOUNT",
        "strategy_name": "Reduction No Discount Value",
        "discount_type": "reduction",
        "discount_value": "",
        "threshold_amount": "100",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "当前优惠类型必须填写优惠值" in str(exc_info.value)


# ── Phase 17 T163: DISCOUNT scope & percentage conversion unit tests ──

def test_discount_full_field_requires_threshold(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-DISC-NOTHR",
        "strategy_name": "Discount No Threshold",
        "discount_type": "discount",
        "discount_value": "35",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "普通全场折扣必须填写门槛金额" in str(exc_info.value)


def test_discount_member_level_exempts_threshold(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=30)).isoformat()
    payload = {
        "strategy_id": "PROMO-DISC-MEMBER",
        "strategy_name": "Member Discount No Threshold",
        "discount_type": "discount",
        "discount_value": "3",
        "member_level_req": "bronze",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    strategy = PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert strategy.discount_value == Decimal("0.03")
    assert strategy.threshold_amount is None


def test_discount_product_exempts_threshold(db_session) -> None:
    seed_product_graph(db_session)
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-DISC-PRD",
        "strategy_name": "Product Discount No Threshold",
        "discount_type": "discount",
        "discount_value": "10",
        "product_id": "PRD1",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    strategy = PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert strategy.discount_value == Decimal("0.10")
    assert strategy.threshold_amount is None


def test_discount_value_35_stored_as_0_35(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-DISC-35",
        "strategy_name": "35 Percent Off",
        "discount_type": "discount",
        "discount_value": "35",
        "threshold_amount": "100.00",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    strategy = PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert strategy.discount_value == Decimal("0.35")


def test_discount_value_3_stored_as_0_03(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-DISC-3",
        "strategy_name": "3 Percent Off",
        "discount_type": "discount",
        "discount_value": "3",
        "threshold_amount": "100.00",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    strategy = PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert strategy.discount_value == Decimal("0.03")


def test_discount_value_0_35_rejected(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-DISC-FRAC",
        "strategy_name": "Fraction Rejected",
        "discount_type": "discount",
        "discount_value": "0.35",
        "threshold_amount": "100.00",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "1-100" in str(exc_info.value)


def test_discount_value_101_rejected(db_session) -> None:
    from datetime import date, timedelta

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    end_date = (date.today() + timedelta(days=31)).isoformat()
    payload = {
        "strategy_id": "PROMO-DISC-101",
        "strategy_name": "Over 100 Rejected",
        "discount_type": "discount",
        "discount_value": "101",
        "threshold_amount": "100.00",
        "start_time": tomorrow,
        "end_time": end_date,
        "status": "1",
    }
    with pytest.raises(ValidationError) as exc_info:
        PromotionAdminService(db_session).create_strategy(payload, actor_id="A001")
    assert "1-100" in str(exc_info.value)


def test_discount_engine_0_03_means_3_percent_off() -> None:
    strategy = _promotion(
        strategy_id="PROMO-3PCT",
        strategy_name="3% Off",
        discount_type="discount",
        discount_value="0.03",
        product_id="PRD1",
    )
    discount = PromotionEngine._compute_discount(
        strategy,
        base_amount=Decimal("100.00"),
        quantity=Decimal("1.000"),
    )
    assert discount == Decimal("3.00")
