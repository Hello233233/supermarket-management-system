"""Supplier repository."""

from __future__ import annotations

from sqlalchemy import func, select

from app.models.product import Product
from app.models.supplier import Supplier
from app.repositories.base import BaseRepository


class SupplierRepository(BaseRepository):
    def list_all(self) -> list[Supplier]:
        return list(self.session.scalars(select(Supplier).order_by(Supplier.supplier_id)))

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
