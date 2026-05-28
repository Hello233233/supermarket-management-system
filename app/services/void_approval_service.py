"""Void-approval workflow."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.enums import OrderStatus
from app.services.common import format_quantity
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
        self,
        order_id: str,
        payload: Mapping[str, object],
        *,
        actor_id: str,
        occurred_at: datetime | None = None,
        commit_on_exit: bool = True,
    ) -> dict[str, object]:
        self._validate_whole_order_only(payload)
        reason = str(payload.get("reason") or payload.get("remark") or "").strip() or None

        with UnitOfWork.from_session(self.session, commit_on_exit=commit_on_exit) as uow:
            order = uow.orders.get_by_id_for_update(order_id)
            if order is None:
                raise NotFoundError(f"未找到订单 {order_id}。")
            ensure_transition(
                order.order_status,
                OrderStatus.VOIDED,
                failure_message="只有待作废审批的订单才能批准作废。",
            )

            stock = StockService(uow)
            restored_batches: list[dict[str, str]] = []
            for detail in sorted(order.order_details, key=lambda item: item.order_detail_id):
                stock.rollback_sale(
                    detail.batch_id,
                    detail.quantity,
                    actor_id=actor_id,
                    source=order_id,
                    occurred_at=occurred_at,
                )
                restored_batches.append(
                    {
                        "batchId": detail.batch_id,
                        "quantity": format_quantity(detail.quantity),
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
                    occurred_at=occurred_at,
                )

            order.order_status = int(OrderStatus.VOIDED)
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="void.approve",
                message=f"已批准订单 {order_id} 作废",
                metadata={
                    "order_id": order_id,
                    "reason": reason,
                    "status": OrderStatus.VOIDED.key,
                    "restored_batches": restored_batches,
                    "points_rolled_back": f"{points_rolled_back:.2f}",
                },
                occurred_at=occurred_at,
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
                raise ValidationError("当前仅支持整单作废。")
