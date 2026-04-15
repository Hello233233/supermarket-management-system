"""Supplier management service."""

from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy.orm import Session

from app.models.enums import BusinessStatus
from app.models.supplier import Supplier
from app.repositories.supplier_repository import SupplierRepository
from app.repositories.system_repository import SystemRepository
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class SupplierService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.suppliers = SupplierRepository(session)
        self.system = SystemRepository(session)

    def list_suppliers(self) -> list[Supplier]:
        return self.suppliers.list_all()

    def get_supplier(self, supplier_id: str) -> Supplier:
        supplier = self.suppliers.get_by_id(supplier_id)
        if supplier is None:
            raise NotFoundError(f"未找到供应商 {supplier_id}。")
        return supplier

    def create_supplier(self, payload: Mapping[str, object], *, actor_id: str) -> Supplier:
        supplier_id = str(payload.get("supplier_id", "")).strip()
        if not supplier_id:
            raise ValidationError("供应商编号不能为空。")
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
