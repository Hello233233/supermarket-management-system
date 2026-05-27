"""Void-request workflow."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.enums import OrderStatus
from app.services.order_state_machine import ensure_transition
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import NotFoundError, ValidationError

PARTIAL_VOID_KEYS = {"order_detail_id", "orderDetailId", "batch_id", "batchId", "quantity", "items"}


class VoidRequestService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def submit(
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
            order = uow.orders.get_by_id(order_id)
            if order is None:
                raise NotFoundError(f"未找到订单 {order_id}。")
            ensure_transition(
                order.order_status,
                OrderStatus.PENDING_VOID,
                failure_message="只有已完成订单才能提交作废审批。",
            )

            order.order_status = int(OrderStatus.PENDING_VOID)
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="void.request",
                message=f"订单 {order_id} 已提交作废审批",
                metadata={
                    "order_id": order_id,
                    "reason": reason,
                    "status": OrderStatus.PENDING_VOID.key,
                },
                occurred_at=occurred_at,
            )
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="void.pending_review",
                message=f"订单 {order_id} 正在等待管理员审批",
                metadata={"order_id": order_id, "reason": reason},
                occurred_at=occurred_at,
            )
            return {
                "orderId": order_id,
                "status": OrderStatus.PENDING_VOID.key,
                "reason": reason,
            }

    @staticmethod
    def _validate_whole_order_only(payload: Mapping[str, object]) -> None:
        for key in PARTIAL_VOID_KEYS:
            value = payload.get(key)
            if value not in (None, "", [], {}):
                raise ValidationError("当前仅支持整单作废。")
