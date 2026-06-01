"""Supplier management service."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from math import ceil
from typing import Any

from sqlalchemy.orm import Session

from app.models.enums import BusinessStatus
from app.models.supplier import Supplier
from app.repositories.supplier_repository import SupplierRepository
from app.repositories.system_repository import SystemRepository
from app.utils.errors import ConflictError, NotFoundError, ValidationError


@dataclass(slots=True)
class SupplierListFilters:
    query: str = ""
    keywords: tuple[str, ...] = ()
    active_only: bool = False
    status: str = "all"
    page: int = 1
    page_size: int = 20


@dataclass(slots=True)
class SupplierListResult:
    items: list[Supplier]
    filters: SupplierListFilters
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


class SupplierService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.suppliers = SupplierRepository(session)
        self.system = SystemRepository(session)

    def list_suppliers(self, payload: Mapping[str, object] | None = None) -> SupplierListResult:
        filters = self._parse_list_filters(payload or {})
        items, total = self.suppliers.list_filtered(
            keywords=filters.keywords,
            status=filters.status,
            page=filters.page,
            page_size=filters.page_size,
        )

        if total and filters.page > max(1, ceil(total / filters.page_size)):
            filters.page = max(1, ceil(total / filters.page_size))
            items, total = self.suppliers.list_filtered(
                keywords=filters.keywords,
                status=filters.status,
                page=filters.page,
                page_size=filters.page_size,
            )

        return SupplierListResult(items=items, filters=filters, total=total)

    def get_supplier(self, supplier_id: str) -> Supplier:
        supplier = self.suppliers.get_by_id(supplier_id)
        if supplier is None:
            raise NotFoundError(f"未找到供应商 {supplier_id}。")
        return supplier

    def get_next_supplier_id(self) -> str:
        prefix = "SUP"
        width = 4
        max_number = 0

        for supplier_id in self.suppliers.list_supplier_ids():
            match = re.fullmatch(r"([A-Za-z]+)(\d+)", supplier_id)
            if not match:
                continue
            current_prefix, number_text = match.groups()
            current_number = int(number_text)
            if current_number >= max_number:
                prefix = current_prefix
                width = max(width, len(number_text))
                max_number = current_number

        return f"{prefix}{max_number + 1:0{width}d}"

    def create_supplier(self, payload: Mapping[str, object], *, actor_id: str) -> Supplier:
        supplier_id = (
            str(payload.get("supplier_id", "") or "").strip() or self.get_next_supplier_id()
        )
        if self.suppliers.get_by_id(supplier_id):
            raise ConflictError(f"供应商 {supplier_id} 已存在。")

        supplier = Supplier(
            supplier_id=supplier_id,
            company_name=str(payload.get("company_name", "")).strip(),
            contact_person=str(payload.get("contact_person", "")).strip(),
            contact_phone=str(payload.get("contact_phone", "")).strip(),
            address=str(payload.get("address", "")).strip() or None,
            business_status=int(payload.get("business_status", BusinessStatus.ACTIVE.value)),
        )
        self._validate_supplier(supplier)
        self.suppliers.add(supplier)
        self.system.add_log(
            staff_id=actor_id,
            operation_type="supplier.create",
            operation_description=f"已创建供应商 {supplier.supplier_id}",
        )
        self.session.commit()
        return supplier

    def update_supplier(
        self, supplier_id: str, payload: Mapping[str, object], *, actor_id: str
    ) -> Supplier:
        supplier = self.get_supplier(supplier_id)
        if "company_name" in payload:
            supplier.company_name = str(payload.get("company_name", "")).strip()
        if "contact_person" in payload:
            supplier.contact_person = str(payload.get("contact_person", "")).strip()
        if "contact_phone" in payload:
            supplier.contact_phone = str(payload.get("contact_phone", "")).strip()
        if "address" in payload:
            supplier.address = str(payload.get("address", "")).strip() or None
        if "business_status" in payload and payload.get("business_status") is not None:
            supplier.business_status = int(payload["business_status"])

        self._validate_supplier(supplier)
        self.system.add_log(
            staff_id=actor_id,
            operation_type="supplier.update",
            operation_description=f"已更新供应商 {supplier.supplier_id}",
        )
        self.session.commit()
        return supplier

    def disable_supplier(self, supplier_id: str, *, actor_id: str) -> Supplier:
        supplier = self.get_supplier(supplier_id)
        supplier.business_status = int(BusinessStatus.DISABLED)
        self.system.add_log(
            staff_id=actor_id,
            operation_type="supplier.disable",
            operation_description=f"已停用供应商 {supplier.supplier_id}",
        )
        self.session.commit()
        return supplier

    def _validate_supplier(self, supplier: Supplier) -> None:
        if not supplier.company_name:
            raise ValidationError("公司名称不能为空。")
        if not supplier.contact_person:
            raise ValidationError("联系人不能为空。")
        if not supplier.contact_phone:
            raise ValidationError("联系电话不能为空。")
        if not all(c.isdigit() or c == "-" for c in supplier.contact_phone):
            raise ValidationError("联系电话只能包含数字和 -。")
        if supplier.business_status not in {int(item) for item in BusinessStatus}:
            raise ValidationError("供应商状态不正确。")

    def _parse_list_filters(self, payload: Mapping[str, object]) -> SupplierListFilters:
        query = str(payload.get("q", "") or "").strip()
        status = str(payload.get("status", "all") or "all").strip()
        active_only = self._parse_bool(payload.get("active_only"))

        # Backward compat: old active_only=1 is equivalent to status=enabled
        if status == "all" and active_only:
            status = "enabled"

        if status not in {"all", "enabled", "disabled"}:
            raise ValidationError("供应商状态筛选条件不正确。")

        return SupplierListFilters(
            query=query,
            keywords=tuple(self._split_keywords(query)),
            active_only=active_only,
            status=status,
            page=self._parse_positive_int(payload.get("page"), default=1),
        )

    @staticmethod
    def _split_keywords(query: str) -> list[str]:
        return [keyword for keyword in re.split(r"\s+", query) if keyword]

    @staticmethod
    def _parse_bool(raw_value: Any) -> bool:
        if raw_value in (None, "", 0, "0", False, "false", "False", "off"):
            return False
        return True

    @staticmethod
    def _parse_positive_int(raw_value: Any, *, default: int) -> int:
        if raw_value in (None, ""):
            return default
        try:
            parsed = int(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValidationError("分页参数不正确。") from exc
        if parsed < 1:
            raise ValidationError("分页参数不正确。")
        return parsed
