"""Product repository."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.repositories.base import BaseRepository


class ProductRepository(BaseRepository):
    def list_all(self) -> list[Product]:
        statement = (
            select(Product).options(selectinload(Product.supplier)).order_by(Product.product_id)
        )
        return list(self.session.scalars(statement))

    def get_by_id(self, product_id: str) -> Product | None:
        statement = (
            select(Product)
            .options(selectinload(Product.batches))
            .where(Product.product_id == product_id)
        )
        return self.session.scalar(statement)

    def has_batches(self, product_id: str) -> bool:
        statement = (
            select(func.count())
            .select_from(ProductBatch)
            .where(ProductBatch.product_id == product_id)
        )
        return bool(self.session.scalar(statement))

    def add(self, product: Product) -> Product:
        self.session.add(product)
        return product
