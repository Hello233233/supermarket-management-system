"""Product batch repository."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.models.enums import ProductStatus
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.repositories.base import BaseRepository


class ProductBatchRepository(BaseRepository):
    def get_by_id(self, batch_id: str) -> ProductBatch | None:
        statement = (
            select(ProductBatch)
            .options(joinedload(ProductBatch.product))
            .where(ProductBatch.batch_id == batch_id)
        )
        return self.session.scalar(statement)

    def get_by_id_for_update(self, batch_id: str) -> ProductBatch | None:
        statement = (
            select(ProductBatch)
            .options(joinedload(ProductBatch.product))
            .where(ProductBatch.batch_id == batch_id)
            .with_for_update()
        )
        return self.session.scalar(statement)

    def list_by_product(self, product_id: str) -> list[ProductBatch]:
        statement = (
            select(ProductBatch)
            .options(joinedload(ProductBatch.product))
            .where(ProductBatch.product_id == product_id)
            .order_by(ProductBatch.expiry_date, ProductBatch.batch_id)
        )
        return list(self.session.scalars(statement))

    def list_sellable_batches(
        self, product_id: str, *, on_date: date | None = None
    ) -> list[ProductBatch]:
        reference_date = on_date or date.today()
        statement = (
            select(ProductBatch)
            .join(Product, Product.product_id == ProductBatch.product_id)
            .options(joinedload(ProductBatch.product))
            .where(ProductBatch.product_id == product_id)
            .where(Product.product_status == int(ProductStatus.ACTIVE))
            .where(ProductBatch.shelf_stock > 0)
            .where(ProductBatch.expiry_date >= reference_date)
            .order_by(ProductBatch.expiry_date, ProductBatch.batch_id)
        )
        return list(self.session.scalars(statement))

    def add(self, batch: ProductBatch) -> ProductBatch:
        self.session.add(batch)
        return batch
