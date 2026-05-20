from __future__ import annotations

import pytest

from app.models.enums import OrderStatus
from app.services.order_state_machine import (
    can_request_void,
    can_review_void,
    can_transition,
    ensure_transition,
)
from app.services.void_approval_service import VoidApprovalService
from app.services.void_request_service import VoidRequestService
from app.utils.errors import ConflictError, ValidationError


def test_only_completed_orders_can_request_void() -> None:
    assert can_request_void(OrderStatus.COMPLETED)
    assert not can_request_void(OrderStatus.PENDING_VOID)
    assert not can_request_void(OrderStatus.VOIDED)
    assert not can_request_void(OrderStatus.VOID_REJECTED)


def test_pending_void_orders_are_the_only_reviewable_orders() -> None:
    assert can_review_void(OrderStatus.PENDING_VOID)
    assert not can_review_void(OrderStatus.COMPLETED)
    assert not can_review_void(OrderStatus.VOIDED)
    assert not can_review_void(OrderStatus.VOID_REJECTED)


def test_rejected_void_orders_are_final_and_cannot_be_resubmitted_or_reviewed() -> None:
    assert not can_request_void(OrderStatus.VOID_REJECTED)
    assert not can_review_void(OrderStatus.VOID_REJECTED)
    assert not can_transition(OrderStatus.VOID_REJECTED, OrderStatus.PENDING_VOID)
    assert not can_transition(OrderStatus.VOID_REJECTED, OrderStatus.VOIDED)

    with pytest.raises(ConflictError):
        ensure_transition(
            OrderStatus.VOID_REJECTED,
            OrderStatus.PENDING_VOID,
            failure_message="Rejected void orders are final.",
        )


def test_state_machine_rejects_illegal_transition() -> None:
    assert can_transition(OrderStatus.COMPLETED, OrderStatus.PENDING_VOID)
    assert not can_transition(OrderStatus.COMPLETED, OrderStatus.VOIDED)

    with pytest.raises(ConflictError):
        ensure_transition(
            OrderStatus.COMPLETED,
            OrderStatus.VOIDED,
            failure_message="Only orders pending void review can be approved.",
        )


def test_partial_void_payload_is_rejected_for_request_and_approval() -> None:
    payload = {"items": [{"batchId": "B001", "quantity": "1.000"}]}

    with pytest.raises(ValidationError):
        VoidRequestService._validate_whole_order_only(payload)

    with pytest.raises(ValidationError):
        VoidApprovalService._validate_whole_order_only(payload)
