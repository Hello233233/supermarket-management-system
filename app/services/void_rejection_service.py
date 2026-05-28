"""Void-rejection workflow."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.enums import OrderStatus
from app.services.order_state_machine import ensure_transition
from app.services.unit_of_work import UnitOfWork
from app.services.void_request_service import PARTIAL_VOID_KEYS
from app.utils.errors import NotFoundError, ValidationError


class VoidRejectionService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def reject(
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
                OrderStatus.VOID_REJECTED,
                failure_message="只有待作废审批的订单才能驳回。",
            )

            order.order_status = int(OrderStatus.VOID_REJECTED)
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="void.reject",
                message=f"已驳回订单 {order_id} 的作废申请",
                metadata={
                    "order_id": order_id,
                    "reason": reason,
                    "status": OrderStatus.VOID_REJECTED.key,
                },
                occurred_at=occurred_at,
            )
            return {
                "orderId": order_id,
                "status": OrderStatus.VOID_REJECTED.key,
                "reason": reason,
            }

    @staticmethod
    def _validate_whole_order_only(payload: Mapping[str, object]) -> None:
        for key in PARTIAL_VOID_KEYS:
            value = payload.get(key)
            if value not in (None, "", [], {}):
                raise ValidationError("当前仅支持整单作废。")
