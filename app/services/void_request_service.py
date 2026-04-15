"""Void-request workflow."""

from __future__ import annotations

from collections.abc import Mapping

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
                OrderStatus.PENDING_VOID,
                failure_message="Only completed orders can be submitted for void review.",
            )

            order.order_status = int(OrderStatus.PENDING_VOID)
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="void.request",
                message=f"Submitted order {order_id} for void review",
                metadata={
                    "order_id": order_id,
                    "reason": reason,
                    "status": OrderStatus.PENDING_VOID.key,
                },
            )
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="void.pending_review",
                message=f"Order {order_id} is awaiting manager review",
                metadata={"order_id": order_id, "reason": reason},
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
                raise ValidationError("Only whole-order void is supported.")
