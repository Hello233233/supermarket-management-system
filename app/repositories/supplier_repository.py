"""Supplier repository."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import and_, func, or_, select

from app.models.enums import BusinessStatus
from app.models.product import Product
from app.models.supplier import Supplier
from app.repositories.base import BaseRepository


class SupplierRepository(BaseRepository):
    def list_filtered(
        self,
        *,
        keywords: Sequence[str],
        status: str = "all",
        page: int,
        page_size: int,
    ) -> tuple[list[Supplier], int]:
        statement = select(Supplier)
        count_statement = select(func.count()).select_from(Supplier)

        conditions = []
        if status == "enabled":
            conditions.append(Supplier.business_status == int(BusinessStatus.ACTIVE))
        elif status == "disabled":
            conditions.append(Supplier.business_status == int(BusinessStatus.DISABLED))

        for keyword in keywords:
            pattern = f"%{keyword}%"
            conditions.append(
                or_(
                    Supplier.supplier_id.ilike(pattern),
                    Supplier.company_name.ilike(pattern),
                    Supplier.contact_person.ilike(pattern),
                    Supplier.contact_phone.ilike(pattern),
                )
            )

        if conditions:
            combined = and_(*conditions)
            statement = statement.where(combined)
            count_statement = count_statement.where(combined)

        statement = (
            statement.order_by(Supplier.supplier_id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        total = int(self.session.scalar(count_statement) or 0)
        return list(self.session.scalars(statement)), total

    def list_supplier_ids(self) -> list[str]:
        statement = select(Supplier.supplier_id).order_by(Supplier.supplier_id)
        return list(self.session.scalars(statement))

    def get_by_id(self, supplier_id: str) -> Supplier | None:
        return self.session.get(Supplier, supplier_id)

    def has_history(self, supplier_id: str) -> bool:
        statement = (
            select(func.count()).select_from(Product).where(Product.supplier_id == supplier_id)
        )
        return bool(self.session.scalar(statement))

    def add(self, supplier: Supplier) -> Supplier:
        self.session.add(supplier)
        return supplier
