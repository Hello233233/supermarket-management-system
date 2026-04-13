"""Checkout transaction service."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.order_detail import OrderDetail
from app.models.promotion import PromotionRelation
from app.repositories.order_repository import OrderRepository
from app.services.points_service import PointsService
from app.services.promotion_engine import CartLine, PromotionEngine
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError

MONEY = Decimal("0.01")
QUANTITY = Decimal("0.001")


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(MONEY, rounding=ROUND_HALF_UP)


def _qty(amount: Decimal) -> Decimal:
    return amount.quantize(QUANTITY, rounding=ROUND_HALF_UP)


class CheckoutService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.orders = OrderRepository(session)

    def checkout(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, object]:
        raw_items = payload.get("items")
        if not isinstance(raw_items, Sequence) or isinstance(raw_items, str | bytes):
            raise ValidationError("Checkout items are required.")
        if not raw_items:
            raise ValidationError("Checkout items are required.")

        order_id = f"ORD-{uuid4().hex[:12].upper()}"
        member_id = str(payload.get("member_id", "")).strip() or None
        aggregated = self._aggregate_items(raw_items)

        with UnitOfWork.from_session(self.session) as uow:
            member = uow.members.get_by_id(member_id) if member_id else None
            if member_id and member is None:
                raise NotFoundError(f"Member '{member_id}' was not found.")

            lines: list[CartLine] = []
            for batch_id, quantity in aggregated.items():
                batch = uow.product_batches.get_by_id_for_update(batch_id)
                if batch is None:
                    raise NotFoundError(f"Batch '{batch_id}' was not found.")
                if batch.product is None or not batch.product.is_active or not batch.is_sellable():
                    raise ConflictError(f"Batch '{batch_id}' is not sellable.")
                if batch.shelf_stock < quantity:
                    raise ConflictError("Shelf stock is insufficient for checkout.")
                lines.append(
                    CartLine(
                        batch_id=batch.batch_id,
                        product_id=batch.product_id,
                        product_name=batch.product.product_name,
                        quantity=_qty(quantity),
                        unit_price=_money(batch.product.retail_price),
                    )
                )

            lines.sort(key=lambda item: (item.product_id, item.batch_id))
            evaluation = PromotionEngine(uow.promotions).evaluate(lines, member=member)

            order = Order(
                order_id=order_id,
                staff_id=actor_id,
                member_id=member.member_id if member is not None else None,
                total_amount=evaluation.total_amount,
                actual_amount=evaluation.actual_amount,
                transaction_time=datetime.utcnow(),
                order_status=0,
            )
            uow.orders.add(order)

            stock = StockService(uow)
            points = PointsService(uow)

            for line in lines:
                uow.session.add(
                    OrderDetail(
                        order_id=order_id,
                        batch_id=line.batch_id,
                        quantity=line.quantity,
                        sales_price=line.unit_price,
                    )
                )
                stock.sell(line.batch_id, line.quantity, actor_id=actor_id, source=order_id)

            for promotion in evaluation.applied_promotions:
                uow.promotions.add_relation(
                    PromotionRelation(
                        order_id=order_id,
                        strategy_id=promotion.strategy_id,
                        discount_amount=promotion.discount_amount,
                    )
                )

            points_earned = Decimal("0.00")
            if member is not None:
                points_earned = _money(evaluation.actual_amount)
                points.accrue(member.member_id, points_earned, actor_id=actor_id, source=order_id)

            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="checkout.complete",
                message=f"Completed checkout {order_id}",
                metadata={
                    "order_id": order_id,
                    "member_id": member.member_id if member is not None else None,
                    "total_amount": f"{evaluation.total_amount:.2f}",
                    "discount_amount": f"{evaluation.discount_amount:.2f}",
                    "actual_amount": f"{evaluation.actual_amount:.2f}",
                    "points_earned": f"{points_earned:.2f}",
                },
            )

            return {
                "orderId": order_id,
                "memberId": member.member_id if member is not None else None,
                "pointsEarned": f"{points_earned:.2f}",
                "totals": {
                    "totalAmount": f"{evaluation.total_amount:.2f}",
                    "discountAmount": f"{evaluation.discount_amount:.2f}",
                    "actualAmount": f"{evaluation.actual_amount:.2f}",
                },
                "items": [
                    {
                        "batchId": line.batch_id,
                        "productId": line.product_id,
                        "productName": line.product_name,
                        "quantity": f"{line.quantity:.3f}",
                        "unitPrice": f"{line.unit_price:.2f}",
                        "lineTotal": f"{line.line_total:.2f}",
                    }
                    for line in lines
                ],
                "appliedPromotions": [
                    {
                        "strategyId": promotion.strategy_id,
                        "strategyName": promotion.strategy_name,
                        "discountAmount": f"{promotion.discount_amount:.2f}",
                    }
                    for promotion in evaluation.applied_promotions
                ],
            }

    def get_order(self, order_id: str) -> Order:
        order = self.orders.get_by_id(order_id)
        if order is None:
            raise NotFoundError(f"Order '{order_id}' was not found.")
        return order

    @staticmethod
    def _aggregate_items(raw_items: Sequence[object]) -> dict[str, Decimal]:
        aggregated: dict[str, Decimal] = defaultdict(lambda: Decimal("0.000"))
        for raw_item in raw_items:
            if not isinstance(raw_item, Mapping):
                raise ValidationError("Each checkout item must be an object.")
            batch_id = str(raw_item.get("batch_id") or raw_item.get("batchId") or "").strip()
            if not batch_id:
                raise ValidationError("Batch ID is required for each checkout item.")
            quantity = raw_item.get("quantity")
            if quantity in (None, ""):
                raise ValidationError("Quantity is required for each checkout item.")
            try:
                amount = Decimal(str(quantity))
            except Exception as exc:  # pragma: no cover
                raise ValidationError("Quantity is invalid.") from exc
            if amount <= 0:
                raise ValidationError("Quantity must be greater than zero.")
            aggregated[batch_id] += amount
        return aggregated
