"""Void-approval workflow."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.enums import OrderStatus
from app.services.order_state_machine import ensure_transition
from app.services.points_service import PointsService
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.services.void_request_service import PARTIAL_VOID_KEYS
from app.utils.errors import NotFoundError, ValidationError


class VoidApprovalService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def approve(
        self, order_id: str, payload: Mapping[str, object], *, actor_id: str
    ) -> dict[str, object]:
        self._validate_whole_order_only(payload)
        reason = str(payload.get("reason") or payload.get("remark") or "").strip() or None

        with UnitOfWork.from_session(self.session) as uow:
            order = uow.orders.get_by_id(order_id)
            if order is None:
                raise NotFoundError(f"Order '{order_id}' was not found.")
            ensure_transition(
                order.order_status,
                OrderStatus.VOIDED,
                failure_message="Only orders pending void review can be approved.",
            )

            stock = StockService(uow)
            restored_batches: list[dict[str, str]] = []
            for detail in sorted(order.order_details, key=lambda item: item.order_detail_id):
                stock.rollback_sale(
                    detail.batch_id,
                    detail.quantity,
                    actor_id=actor_id,
                    source=order_id,
                )
                restored_batches.append(
                    {
                        "batchId": detail.batch_id,
                        "quantity": f"{detail.quantity:.3f}",
                    }
                )

            points_rolled_back = Decimal("0.00")
            if order.member_id:
                points_rolled_back = order.actual_amount
                PointsService(uow).rollback(
                    order.member_id,
                    points_rolled_back,
                    actor_id=actor_id,
                    source=order_id,
                )

            order.order_status = int(OrderStatus.VOIDED)
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="void.approve",
                message=f"Approved void for order {order_id}",
                metadata={
                    "order_id": order_id,
                    "reason": reason,
                    "status": OrderStatus.VOIDED.key,
                    "restored_batches": restored_batches,
                    "points_rolled_back": f"{points_rolled_back:.2f}",
                },
            )
            return {
                "orderId": order_id,
                "status": OrderStatus.VOIDED.key,
                "reason": reason,
                "restoredBatches": restored_batches,
                "pointsRolledBack": f"{points_rolled_back:.2f}",
            }

    @staticmethod
    def _validate_whole_order_only(payload: Mapping[str, object]) -> None:
        for key in PARTIAL_VOID_KEYS:
            value = payload.get(key)
            if value not in (None, "", [], {}):
                raise ValidationError("Only whole-order void is supported.")
