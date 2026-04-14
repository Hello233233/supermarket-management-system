"""Promotion administration workflows."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.enums import PromotionType, RecordStatus
from app.models.promotion import PromotionStrategy
from app.repositories.product_repository import ProductRepository
from app.repositories.promotion_repository import PromotionRepository
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class PromotionAdminService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.promotions = PromotionRepository(session)
        self.products = ProductRepository(session)

    def list_strategies(self) -> list[PromotionStrategy]:
        return self.promotions.list_all()

    def create_strategy(self, payload: Mapping[str, object], *, actor_id: str) -> PromotionStrategy:
        strategy_id = str(payload.get("strategy_id") or payload.get("strategyId") or "").strip()
        if not strategy_id:
            raise ValidationError("Strategy ID is required.")
        if self.promotions.get_by_id(strategy_id) is not None:
            raise ConflictError(f"Promotion strategy '{strategy_id}' already exists.")

        strategy = PromotionStrategy(strategy_id=strategy_id)
        self._apply_payload(strategy, payload, require_full_payload=True)

        with UnitOfWork.from_session(self.session) as uow:
            uow.promotions.add_strategy(strategy)
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="promotion.create",
                message=f"Created promotion {strategy.strategy_id}",
                metadata={
                    "strategy_id": strategy.strategy_id,
                    "discount_type": strategy.discount_type,
                    "product_id": strategy.product_id,
                    "status": strategy.status,
                },
            )
        return strategy

    def update_strategy(
        self,
        strategy_id: str,
        payload: Mapping[str, object],
        *,
        actor_id: str,
    ) -> PromotionStrategy:
        with UnitOfWork.from_session(self.session) as uow:
            strategy = uow.promotions.get_by_id(strategy_id)
            if strategy is None:
                raise NotFoundError(f"Promotion strategy '{strategy_id}' was not found.")
            self._apply_payload(strategy, payload, require_full_payload=False)
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="promotion.update",
                message=f"Updated promotion {strategy.strategy_id}",
                metadata={
                    "strategy_id": strategy.strategy_id,
                    "discount_type": strategy.discount_type,
                    "product_id": strategy.product_id,
                    "status": strategy.status,
                },
            )
        return strategy

    def _apply_payload(
        self,
        strategy: PromotionStrategy,
        payload: Mapping[str, object],
        *,
        require_full_payload: bool,
    ) -> None:
        if require_full_payload or "strategy_name" in payload or "strategyName" in payload:
            strategy.strategy_name = self._text(
                payload.get("strategy_name") or payload.get("strategyName"),
                field_name="Strategy name",
            )

        if require_full_payload or "discount_type" in payload or "discountType" in payload:
            raw_discount_type = self._text(
                payload.get("discount_type") or payload.get("discountType"),
                field_name="Discount type",
            ).lower()
            try:
                strategy.discount_type = PromotionType(raw_discount_type).value
            except ValueError as exc:
                raise ValidationError("Discount type is invalid.") from exc

        if require_full_payload or "discount_value" in payload or "discountValue" in payload:
            strategy.discount_value = self._optional_decimal(
                payload.get("discount_value") or payload.get("discountValue")
            )
        if require_full_payload or "threshold_amount" in payload or "thresholdAmount" in payload:
            strategy.threshold_amount = self._optional_decimal(
                payload.get("threshold_amount") or payload.get("thresholdAmount")
            )
        if require_full_payload or "member_level_req" in payload or "memberLevelReq" in payload:
            strategy.member_level_req = (
                str(payload.get("member_level_req") or payload.get("memberLevelReq") or "")
                .strip()
                .lower()
                or None
            )
        if require_full_payload or "remarks" in payload:
            strategy.remarks = str(payload.get("remarks") or "").strip() or None
        if require_full_payload or "product_id" in payload or "productId" in payload:
            product_id = (
                str(payload.get("product_id") or payload.get("productId") or "").strip() or None
            )
            if product_id is not None and self.products.get_by_id(product_id) is None:
                raise NotFoundError(f"Product '{product_id}' was not found.")
            strategy.product_id = product_id
        if require_full_payload or "start_time" in payload or "startTime" in payload:
            strategy.start_time = self._datetime(
                payload.get("start_time") or payload.get("startTime"),
                field_name="Start time",
            )
        if require_full_payload or "end_time" in payload or "endTime" in payload:
            strategy.end_time = self._datetime(
                payload.get("end_time") or payload.get("endTime"),
                field_name="End time",
            )
        if require_full_payload or "status" in payload:
            strategy.status = self._status(payload.get("status", RecordStatus.ACTIVE.value))

        self._validate(strategy)

    @staticmethod
    def _validate(strategy: PromotionStrategy) -> None:
        if not strategy.strategy_name:
            raise ValidationError("Strategy name is required.")
        if strategy.start_time > strategy.end_time:
            raise ValidationError("Start time must be earlier than end time.")
        if (
            strategy.product_id is None
            and strategy.member_level_req is None
            and strategy.threshold_amount is None
        ):
            raise ValidationError(
                "Promotion must target a product, a member level, or an order threshold."
            )
        if strategy.discount_type in {
            PromotionType.DISCOUNT.value,
            PromotionType.REDUCTION.value,
            PromotionType.BOGO.value,
        } and strategy.discount_value in (None, Decimal("0")):
            raise ValidationError("Discount value is required for this promotion type.")
        if (
            strategy.discount_type == PromotionType.DISCOUNT.value
            and strategy.discount_value is not None
            and (strategy.discount_value <= 0 or strategy.discount_value > 1)
        ):
            raise ValidationError("Percentage discount must be between 0 and 1.")
        if (
            strategy.discount_type in {PromotionType.REDUCTION.value, PromotionType.BOGO.value}
            and strategy.discount_value is not None
            and strategy.discount_value <= 0
        ):
            raise ValidationError("Discount value must be greater than zero.")

    @staticmethod
    def _text(raw: object, *, field_name: str) -> str:
        value = str(raw or "").strip()
        if not value:
            raise ValidationError(f"{field_name} is required.")
        return value

    @staticmethod
    def _optional_decimal(raw: object) -> Decimal | None:
        if raw in (None, ""):
            return None
        try:
            return Decimal(str(raw))
        except Exception as exc:  # pragma: no cover
            raise ValidationError("Decimal field is invalid.") from exc

    @staticmethod
    def _datetime(raw: object, *, field_name: str) -> datetime:
        if raw in (None, ""):
            raise ValidationError(f"{field_name} is required.")
        try:
            return datetime.fromisoformat(str(raw))
        except ValueError as exc:
            raise ValidationError(f"{field_name} is invalid.") from exc

    @staticmethod
    def _status(raw: object) -> int:
        try:
            parsed = int(raw)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Promotion status is invalid.") from exc
        if parsed not in {int(RecordStatus.INACTIVE), int(RecordStatus.ACTIVE)}:
            raise ValidationError("Promotion status is invalid.")
        return parsed
