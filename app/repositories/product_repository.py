"""Product repository."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload, with_loader_criteria

from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.repositories.base import BaseRepository


class ProductRepository(BaseRepository):
    def list_all(self) -> list[Product]:
        statement = (
            select(Product)
            .options(selectinload(Product.supplier), selectinload(Product.batches))
            .order_by(Product.product_id)
        )
        return list(self.session.scalars(statement))

    def list_with_active_batches(self) -> list[Product]:
        statement = (
            select(Product)
            .options(
                selectinload(Product.supplier),
                selectinload(Product.batches),
                with_loader_criteria(
                    ProductBatch,
                    ProductBatch.batch_status == 1,
                    include_aliases=True,
                ),
            )
            .order_by(Product.product_id)
        )
        return list(self.session.scalars(statement))

    def list_filtered(
        self,
        *,
        keywords: Sequence[str],
        page: int,
        page_size: int,
        product_status: int | None = None,
    ) -> tuple[list[Product], int]:
        statement = select(Product).options(
            selectinload(Product.supplier),
            selectinload(Product.batches),
        )
        count_statement = select(func.count()).select_from(Product)

        conditions = []
        for keyword in keywords:
            pattern = f"%{keyword}%"
            conditions.append(
                Product.product_id.ilike(pattern)
                | Product.product_name.ilike(pattern)
                | Product.category.ilike(pattern)
            )

        if product_status is not None:
            conditions.append(Product.product_status == product_status)

        for condition in conditions:
            statement = statement.where(condition)
            count_statement = count_statement.where(condition)

        if product_status is None:
            statement = statement.order_by(Product.product_status, Product.product_id)
        else:
            statement = statement.order_by(Product.product_id)
        statement = statement.offset((page - 1) * page_size).limit(page_size)
        total = int(self.session.scalar(count_statement) or 0)
        return list(self.session.scalars(statement)), total

    def get_by_id(self, product_id: str) -> Product | None:
        statement = (
            select(Product)
            .options(selectinload(Product.batches))
            .where(Product.product_id == product_id)
        )
        return self.session.scalar(statement)

    def list_product_ids(self) -> list[str]:
        statement = select(Product.product_id).order_by(Product.product_id)
        return list(self.session.scalars(statement))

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
