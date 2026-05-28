"""Order-status transition helpers shared across query and void workflows."""

from __future__ import annotations

from app.models.enums import OrderStatus
from app.utils.errors import ConflictError

ALLOWED_TRANSITIONS: dict[OrderStatus, frozenset[OrderStatus]] = {
    OrderStatus.COMPLETED: frozenset({OrderStatus.PENDING_VOID}),
    OrderStatus.PENDING_VOID: frozenset({OrderStatus.VOIDED, OrderStatus.VOID_REJECTED}),
    OrderStatus.VOIDED: frozenset(),
    OrderStatus.VOID_REJECTED: frozenset(),
}


def normalize_order_status(status: int | OrderStatus) -> OrderStatus:
    return status if isinstance(status, OrderStatus) else OrderStatus(status)


def can_transition(current: int | OrderStatus, target: int | OrderStatus) -> bool:
    source = normalize_order_status(current)
    destination = normalize_order_status(target)
    return destination in ALLOWED_TRANSITIONS[source]


def can_request_void(status: int | OrderStatus) -> bool:
    return can_transition(status, OrderStatus.PENDING_VOID)


def can_review_void(status: int | OrderStatus) -> bool:
    return normalize_order_status(status) == OrderStatus.PENDING_VOID


def ensure_transition(
    current: int | OrderStatus,
    target: int | OrderStatus,
    *,
    failure_message: str,
) -> None:
    if not can_transition(current, target):
        raise ConflictError(failure_message)
