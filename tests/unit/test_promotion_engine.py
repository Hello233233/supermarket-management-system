from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app.models.member import Member
from app.models.promotion import PromotionStrategy
from app.services.promotion_admin_service import PromotionAdminService
from app.services.promotion_engine import CartLine, PromotionEngine
from app.utils.errors import ValidationError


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
                    member_level_req="diamond",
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
        member=_member("diamond"),
    )

    assert evaluation.discount_amount == Decimal("0.00")
    assert evaluation.applied_promotions == []


def test_promotion_admin_rejects_undefined_member_level(db_session) -> None:
    payload = {
        "strategy_id": "PROMO-DIAMOND",
        "strategy_name": "Diamond Level 50% Off",
        "discount_type": "discount",
        "discount_value": "0.50",
        "member_level_req": "diamond",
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
