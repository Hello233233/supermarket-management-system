"""Promotion evaluation pipeline."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from app.models.enums import PromotionType
from app.services.member_level_service import MemberLevelService
from app.utils.errors import ValidationError

if TYPE_CHECKING:
    from app.models.member import Member
    from app.models.promotion import PromotionStrategy
    from app.repositories.promotion_repository import PromotionRepository


MONEY = Decimal("0.01")


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(MONEY, rounding=ROUND_HALF_UP)


@dataclass(slots=True)
class CartLine:
    batch_id: str
    product_id: str
    product_name: str
    quantity: Decimal | int
    unit_price: Decimal

    @property
    def line_total(self) -> Decimal:
        return _money(Decimal(str(self.quantity)) * self.unit_price)


@dataclass(slots=True)
class AppliedPromotion:
    strategy_id: str
    strategy_name: str
    discount_amount: Decimal


@dataclass(slots=True)
class PromotionEvaluation:
    total_amount: Decimal
    discount_amount: Decimal
    actual_amount: Decimal
    applied_promotions: list[AppliedPromotion]


class PromotionEngine:
    def __init__(self, promotion_repository: PromotionRepository) -> None:
        self.promotion_repository = promotion_repository

    def evaluate(
        self,
        lines: list[CartLine],
        *,
        member: Member | None = None,
        when: datetime | None = None,
    ) -> PromotionEvaluation:
        total_amount = _money(sum((line.line_total for line in lines), start=Decimal("0.00")))
        active = self.promotion_repository.list_active(when=when)

        product_promotions = [
            strategy
            for strategy in active
            if strategy.product_id and self._member_matches(strategy, member)
        ]
        member_promotions = [
            strategy
            for strategy in active
            if strategy.member_level_req
            and strategy.product_id is None
            and strategy.threshold_amount is None
        ]
        order_promotions = [
            strategy
            for strategy in active
            if strategy.product_id is None
            and strategy.threshold_amount is not None
            and self._member_matches(strategy, member)
        ]

        grouped_lines: dict[str, list[CartLine]] = defaultdict(list)
        for line in lines:
            grouped_lines[line.product_id].append(line)

        product_stage: list[AppliedPromotion] = []
        for product_id, product_lines in grouped_lines.items():
            base_amount = sum((line.line_total for line in product_lines), start=Decimal("0.00"))
            total_quantity = sum((line.quantity for line in product_lines), start=Decimal("0.000"))
            candidate = self._best_promotion(
                [item for item in product_promotions if item.product_id == product_id],
                base_amount=base_amount,
                quantity=total_quantity,
            )
            if candidate is not None:
                product_stage.append(candidate)

        product_discount = sum(
            (item.discount_amount for item in product_stage), start=Decimal("0.00")
        )

        member_stage = self._best_promotion(
            [item for item in member_promotions if self._member_matches(item, member)],
            base_amount=total_amount,
            quantity=sum((line.quantity for line in lines), start=Decimal("0.000")),
        )
        member_discount = (
            member_stage.discount_amount if member_stage is not None else Decimal("0.00")
        )

        applied: list[AppliedPromotion]
        stage_discount: Decimal
        if member_stage is not None and member_discount > product_discount:
            applied = [member_stage]
            stage_discount = member_discount
        else:
            applied = product_stage
            stage_discount = product_discount

        subtotal_after_stage = _money(total_amount - stage_discount)
        order_stage = self._best_promotion(
            [
                item
                for item in order_promotions
                if item.threshold_amount is not None
                and subtotal_after_stage >= item.threshold_amount
            ],
            base_amount=subtotal_after_stage,
            quantity=sum((line.quantity for line in lines), start=Decimal("0.000")),
        )
        if order_stage is not None:
            applied = [*applied, order_stage]

        total_discount = _money(
            stage_discount
            + (order_stage.discount_amount if order_stage is not None else Decimal("0.00"))
        )
        return PromotionEvaluation(
            total_amount=total_amount,
            discount_amount=total_discount,
            actual_amount=_money(total_amount - total_discount),
            applied_promotions=applied,
        )

    def list_active_promotions(self, *, when: datetime | None = None) -> list[PromotionStrategy]:
        return self.promotion_repository.list_active(when=when)

    def _best_promotion(
        self,
        strategies: list[PromotionStrategy],
        *,
        base_amount: Decimal,
        quantity: Decimal,
    ) -> AppliedPromotion | None:
        best: AppliedPromotion | None = None
        for strategy in strategies:
            discount = self._compute_discount(strategy, base_amount=base_amount, quantity=quantity)
            if discount <= 0:
                continue
            candidate = AppliedPromotion(
                strategy_id=strategy.strategy_id,
                strategy_name=strategy.strategy_name,
                discount_amount=discount,
            )
            if best is None or candidate.discount_amount > best.discount_amount:
                best = candidate
        return best

    @staticmethod
    def _member_matches(strategy: PromotionStrategy, member: Member | None) -> bool:
        if not strategy.member_level_req:
            return True
        if not MemberLevelService.is_defined_level(strategy.member_level_req):
            return False
        if member is None:
            return False
        try:
            member_level = MemberLevelService.validate_level_key(member.member_level)
            required_level = MemberLevelService.validate_level_key(strategy.member_level_req)
        except ValidationError:
            return False
        return member_level == required_level

    @staticmethod
    def _compute_discount(
        strategy: PromotionStrategy,
        *,
        base_amount: Decimal,
        quantity: Decimal,
    ) -> Decimal:
        if base_amount <= 0:
            return Decimal("0.00")

        quantity_value = Decimal(str(quantity))
        discount_value = strategy.discount_value or Decimal("0.00")
        promotion_type = PromotionType(strategy.discount_type)

        if promotion_type is PromotionType.DISCOUNT:
            if discount_value <= 0:
                return Decimal("0.00")
            return _money(base_amount * discount_value)
        if promotion_type is PromotionType.REDUCTION:
            return _money(min(discount_value, base_amount))
        if promotion_type is PromotionType.BOGO:
            integral_quantity = quantity_value.to_integral_value()
            if quantity_value != integral_quantity:
                return Decimal("0.00")
            free_units = int(integral_quantity) // 2
            if free_units <= 0 or quantity_value == 0:
                return Decimal("0.00")
            unit_price = base_amount / quantity_value
            return _money(unit_price * Decimal(free_units))
        return Decimal("0.00")
