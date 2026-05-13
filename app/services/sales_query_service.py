"""Sales list and detail query workflows."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from math import ceil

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
    name: str | None = None
    start: datetime | None = None
    end: datetime | None = None
    page: int = 1
    page_size: int = 20


@dataclass(slots=True)
class SalesListResult:
    filters: SalesFilters
    items: list[Order]
    total: int

    @property
    def total_pages(self) -> int:
        return max(1, ceil(self.total / self.filters.page_size)) if self.total else 1

    @property
    def has_previous(self) -> bool:
        return self.filters.page > 1

    @property
    def has_next(self) -> bool:
        return self.filters.page < self.total_pages


class SalesQueryService:
    def __init__(self, session: Session) -> None:
        self.orders = OrderRepository(session)

    def parse_filters(self, payload: Mapping[str, object]) -> SalesFilters:
        return SalesFilters(
            status=self._parse_status(payload.get("status")),
            staff_id=str(payload.get("staff_id") or payload.get("staffId") or "").strip() or None,
            name=str(payload.get("name") or payload.get("keyword") or "").strip() or None,
            start=self._parse_datetime(payload.get("start"), field_name="start", is_end=False),
            end=self._parse_datetime(payload.get("end"), field_name="end", is_end=True),
            page=self._parse_positive_int(payload.get("page"), default=1),
        )

    def list_orders(self, payload: Mapping[str, object]) -> SalesListResult:
        # Validate raw user dates before computing half-open datetime bounds
        user_start = self._extract_date(payload.get("start"))
        user_end = self._extract_date(payload.get("end"))
        if user_start and user_end and user_start > user_end:
            raise ValidationError("开始时间必须早于结束时间。")
        if user_start and user_start > date.today():
            raise ValidationError("开始时间不能晚于今天。")
        if user_end and user_end > date.today():
            raise ValidationError("结束时间不能晚于今天。")

        filters = self.parse_filters(payload)

        orders, total = self.orders.list_filtered(
            status=filters.status,
            staff_id=filters.staff_id,
            name=filters.name,
            start=filters.start,
            end=filters.end,
            page=filters.page,
            page_size=filters.page_size,
        )

        if total and filters.page > max(1, ceil(total / filters.page_size)):
            filters.page = max(1, ceil(total / filters.page_size))
            orders, total = self.orders.list_filtered(
                status=filters.status,
                staff_id=filters.staff_id,
                name=filters.name,
                start=filters.start,
                end=filters.end,
                page=filters.page,
                page_size=filters.page_size,
            )

        return SalesListResult(filters=filters, items=orders, total=total)

    def get_order(self, order_id: str) -> Order:
        order = self.orders.get_by_id(order_id)
        if order is None:
            raise NotFoundError(f"未找到订单 {order_id}。")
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
            raise ValidationError("订单状态筛选条件不正确。") from exc

        if parsed not in {int(item) for item in OrderStatus}:
            raise ValidationError("订单状态筛选条件不正确。")
        return parsed

    @staticmethod
    def _parse_datetime(raw_value: object, *, field_name: str, is_end: bool) -> datetime | None:
        return SalesQueryService.parse_datetime_filter(
            raw_value,
            field_name=field_name,
            is_end=is_end,
        )

    @staticmethod
    def parse_datetime_filter(
        raw_value: object,
        *,
        field_name: str,
        is_end: bool,
    ) -> datetime | None:
        if raw_value in (None, ""):
            return None

        text = str(raw_value).strip()
        try:
            if "T" in text or " " in text:
                return datetime.fromisoformat(text)
            parsed_date = date.fromisoformat(SalesQueryService._normalize_date_text(text))
        except ValueError as exc:
            label = "开始时间" if field_name == "start" else "结束时间"
            raise ValidationError(f"{label}格式不正确。") from exc

        if is_end:
            return datetime.combine(parsed_date + timedelta(days=1), time.min)
        return datetime.combine(parsed_date, time.min)

    @staticmethod
    def parse_date_filter(raw_value: object, *, field_label: str) -> date | None:
        if raw_value in (None, ""):
            return None
        text = str(raw_value).strip()
        try:
            return date.fromisoformat(SalesQueryService._normalize_date_text(text))
        except ValueError as exc:
            raise ValidationError(f"{field_label}格式不正确。") from exc

    @staticmethod
    def _extract_date(raw_value: object) -> date | None:
        if raw_value in (None, ""):
            return None
        text = str(raw_value).strip()
        try:
            if "T" in text or " " in text:
                return datetime.fromisoformat(text).date()
            return date.fromisoformat(SalesQueryService._normalize_date_text(text))
        except ValueError:
            return None

    @staticmethod
    def _normalize_date_text(text: str) -> str:
        normalized = re.sub(r"\s+", "", text)
        return (
            normalized.replace("年", "-")
            .replace("月", "-")
            .replace("日", "")
            .replace("/", "-")
            .replace(".", "-")
        )

    @staticmethod
    def _parse_positive_int(raw_value: object, *, default: int) -> int:
        if raw_value in (None, ""):
            return default
        try:
            parsed = int(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValidationError("分页参数不正确。") from exc
        if parsed < 1:
            raise ValidationError("分页参数不正确。")
        return parsed
