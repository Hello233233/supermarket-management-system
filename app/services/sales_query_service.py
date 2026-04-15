"""Sales list and detail query workflows."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time

from sqlalchemy.orm import Session

from app.models.enums import OrderStatus
from app.models.order import Order
from app.repositories.order_repository import OrderRepository
from app.services.order_state_machine import can_request_void, can_review_void
from app.utils.errors import NotFoundError, ValidationError


@dataclass(slots=True)
class SalesFilters:
    status: int | None = None
    staff_id: str | None = None
    start: datetime | None = None
    end: datetime | None = None


class SalesQueryService:
    def __init__(self, session: Session) -> None:
        self.orders = OrderRepository(session)

    def parse_filters(self, payload: Mapping[str, object]) -> SalesFilters:
        return SalesFilters(
            status=self._parse_status(payload.get("status")),
            staff_id=str(payload.get("staff_id") or payload.get("staffId") or "").strip() or None,
            start=self._parse_datetime(payload.get("start"), field_name="start", is_end=False),
            end=self._parse_datetime(payload.get("end"), field_name="end", is_end=True),
        )

    def list_orders(self, payload: Mapping[str, object]) -> tuple[SalesFilters, list[Order]]:
        filters = self.parse_filters(payload)
        if filters.start and filters.end and filters.start > filters.end:
            raise ValidationError("Start time must be earlier than end time.")
        orders = self.orders.list_filtered(
            status=filters.status,
            staff_id=filters.staff_id,
            start=filters.start,
            end=filters.end,
        )
        return filters, orders

    def get_order(self, order_id: str) -> Order:
        order = self.orders.get_by_id(order_id)
        if order is None:
            raise NotFoundError(f"Order '{order_id}' was not found.")
        return order

    @staticmethod
    def counts_toward_sales(order: Order) -> bool:
        return order.order_status != int(OrderStatus.VOIDED)

    @staticmethod
    def can_request_void(order: Order) -> bool:
        return can_request_void(order.order_status)

    @staticmethod
    def can_review_void(order: Order) -> bool:
        return can_review_void(order.order_status)

    @staticmethod
    def _parse_status(raw_value: object) -> int | None:
        if raw_value in (None, ""):
            return None

        text = str(raw_value).strip()
        normalized = text.lower()
        for status in OrderStatus:
            if normalized in {status.key, status.name.lower()}:
                return int(status)

        try:
            parsed = int(text)
        except ValueError as exc:
            raise ValidationError("Order status filter is invalid.") from exc

        if parsed not in {int(item) for item in OrderStatus}:
            raise ValidationError("Order status filter is invalid.")
        return parsed

    @staticmethod
    def _parse_datetime(raw_value: object, *, field_name: str, is_end: bool) -> datetime | None:
        if raw_value in (None, ""):
            return None

        text = str(raw_value).strip()
        try:
            if "T" in text or " " in text:
                return datetime.fromisoformat(text)
            parsed_date = date.fromisoformat(text)
        except ValueError as exc:
            raise ValidationError(f"{field_name.title()} time is invalid.") from exc

        boundary = time.max if is_end else time.min
        return datetime.combine(parsed_date, boundary)
