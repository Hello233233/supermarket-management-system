"""Checkout transaction service."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.order_detail import OrderDetail
from app.models.promotion import PromotionRelation
from app.repositories.order_repository import OrderRepository
from app.services.common import format_quantity
from app.services.points_service import PointsService
from app.services.promotion_engine import CartLine, PromotionEngine, PromotionEvaluation
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError
from app.utils.formatting import truncate_to_seconds

MONEY = Decimal("0.01")


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(MONEY, rounding=ROUND_HALF_UP)


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


class CheckoutService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.orders = OrderRepository(session)

    def checkout(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, object]:
        raw_items = payload.get("items")
        if not isinstance(raw_items, Sequence) or isinstance(raw_items, str | bytes):
            raise ValidationError("结账商品不能为空。")
        if not raw_items:
            raise ValidationError("结账商品不能为空。")

        member_id = _optional_text(payload.get("member_id"))
        aggregated = self._aggregate_items(raw_items)

        with UnitOfWork.from_session(self.session) as uow:
            order_id = self._next_order_id()
            lines, member, evaluation = self._resolve_cart(
                uow, aggregated, member_id, for_write=True
            )

            order = Order(
                order_id=order_id,
                staff_id=actor_id,
                member_id=member.member_id if member is not None else None,
                total_amount=evaluation.total_amount,
                actual_amount=evaluation.actual_amount,
                transaction_time=truncate_to_seconds(datetime.utcnow()),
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
                message=f"已完成结账 {order_id}",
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
                        "quantity": format_quantity(line.quantity),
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
            raise NotFoundError(f"未找到订单 {order_id}。")
        return order

    def _next_order_id(self) -> str:
        """Generate ORD + YYYYMMDD + 4-digit daily sequence."""
        today_str = date.today().strftime("%Y%m%d")
        prefix = f"ORD{today_str}"

        max_id = self.session.scalar(
            select(func.max(Order.order_id)).where(
                Order.order_id.like(f"{prefix}%")
            )
        )
        seq = int(max_id[-4:]) + 1 if max_id else 1
        if seq > 9999:
            raise ConflictError("当日订单号已达上限，无法继续结账。")
        return f"{prefix}{seq:04d}"

    @staticmethod
    def _aggregate_items(raw_items: Sequence[object]) -> dict[str, int]:
        aggregated: dict[str, int] = defaultdict(int)
        for raw_item in raw_items:
            if not isinstance(raw_item, Mapping):
                raise ValidationError("每条结账商品都必须是对象。")
            batch_id = str(raw_item.get("batch_id") or raw_item.get("batchId") or "").strip()
            if not batch_id:
                raise ValidationError("每条结账商品都必须填写批次号。")
            quantity = raw_item.get("quantity")
            if quantity in (None, ""):
                raise ValidationError("每条结账商品都必须填写数量。")
            try:
                amount = Decimal(str(quantity))
            except Exception as exc:  # pragma: no cover
                raise ValidationError("数量格式不正确。") from exc
            if amount <= 0 or amount != amount.to_integral_value():
                raise ValidationError("数量必须为正整数。")
            aggregated[batch_id] += int(amount)
        return aggregated

    def preview(self, payload: Mapping[str, object]) -> dict[str, object]:
        """Return a read-only checkout preview without any DB side effects."""
        raw_items = payload.get("items")
        if not isinstance(raw_items, Sequence) or isinstance(raw_items, str | bytes):
            raise ValidationError("结账商品不能为空。")
        if not raw_items:
            raise ValidationError("结账商品不能为空。")

        member_id = _optional_text(payload.get("member_id"))
        aggregated = self._aggregate_items(raw_items)

        with UnitOfWork.from_session(self.session) as uow:
            lines, member, evaluation = self._resolve_cart(
                uow, aggregated, member_id, for_write=False
            )
            # Preview explicitly rolled back — no writes occur.
            uow.rollback()
            return {
                "memberId": member.member_id if member is not None else None,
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
                        "quantity": format_quantity(line.quantity),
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

    @staticmethod
    def _resolve_cart(
        uow: UnitOfWork,
        aggregated: dict[str, int],
        member_id: str | None,
        *,
        for_write: bool,
    ) -> tuple[list[CartLine], object | None, PromotionEvaluation]:
        """Shared cart resolution: resolve member, fetch batches, evaluate promotions.

        When *for_write* is True, batches are fetched with a row lock; otherwise
        a plain read is used (suitable for preview).
        """
        member = uow.members.get_by_id(member_id) if member_id else None
        if member_id and member is None:
            raise NotFoundError(f"未找到会员 {member_id}。")

        lines: list[CartLine] = []
        for batch_id, quantity in aggregated.items():
            if for_write:
                batch = uow.product_batches.get_by_id_for_update(batch_id)
            else:
                batch = uow.product_batches.get_by_id(batch_id)
            if batch is None:
                raise NotFoundError(f"未找到批次 {batch_id}。")
            if batch.product is None or not batch.product.is_active or not batch.is_sellable():
                raise ConflictError(f"批次 {batch_id} 当前不可售。")
            if batch.shelf_stock < quantity:
                raise ConflictError("货架库存不足，无法完成结账。")
            lines.append(
                CartLine(
                    batch_id=batch.batch_id,
                    product_id=batch.product_id,
                    product_name=batch.product.product_name,
                    quantity=quantity,
                    unit_price=_money(batch.product.retail_price),
                )
            )

        lines.sort(key=lambda item: (item.product_id, item.batch_id))
        evaluation = PromotionEngine(uow.promotions).evaluate(lines, member=member)
        return lines, member, evaluation
