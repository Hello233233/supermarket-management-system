"""Product batch repository."""

from __future__ import annotations

from datetime import date

from sqlalchemy import case, func, or_, select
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

    def list_by_product(
        self,
        product_id: str,
        *,
        include_archived: bool = False,
    ) -> list[ProductBatch]:
        statement = (
            select(ProductBatch)
            .options(joinedload(ProductBatch.product))
            .where(ProductBatch.product_id == product_id)
        )
        if not include_archived:
            statement = statement.where(ProductBatch.batch_status == 1)
        statement = statement.order_by(ProductBatch.expiry_date, ProductBatch.batch_id)
        return list(self.session.scalars(statement))

    def list_batch_ids(self) -> list[str]:
        statement = select(ProductBatch.batch_id).order_by(ProductBatch.batch_id)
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
            .where(ProductBatch.batch_status == 1)
            .where(ProductBatch.shelf_stock > 0)
            .where(ProductBatch.expiry_date >= reference_date)
            .order_by(ProductBatch.expiry_date, ProductBatch.batch_id)
        )
        return list(self.session.scalars(statement))

    def list_shelf_occupancy(self) -> list[ProductBatch]:
        statement = (
            select(ProductBatch)
            .options(joinedload(ProductBatch.product))
            .where(ProductBatch.batch_status == 1)
            .where(ProductBatch.shelf_stock > 0)
            .where(ProductBatch.shelf_location.isnot(None))
            .order_by(
                ProductBatch.shelf_location,
                ProductBatch.expiry_date,
                ProductBatch.batch_id,
            )
        )
        return list(self.session.scalars(statement))

    def list_for_shelf_workbench(
        self,
        *,
        batch_id: str | None = None,
        product_id: str | None = None,
        shelf_location: str | None = None,
        shelf_area: str | None = None,
        shelf_number: str | None = None,
        shelf_level: str | None = None,
        state: str = "all",
        on_date: date | None = None,
        include_archived: bool = False,
        only_shelved: bool = True,
        sort_by: str = "location",
        page: int | None = None,
        page_size: int | None = None,
    ) -> list[ProductBatch]:
        statement = self._shelf_workbench_statement(
            batch_id=batch_id,
            product_id=product_id,
            shelf_location=shelf_location,
            shelf_area=shelf_area,
            shelf_number=shelf_number,
            shelf_level=shelf_level,
            state=state,
            on_date=on_date,
            include_archived=include_archived,
            only_shelved=only_shelved,
            sort_by=sort_by,
        ).options(joinedload(ProductBatch.product))
        if page is not None and page_size is not None:
            statement = statement.offset((page - 1) * page_size).limit(page_size)
        return list(self.session.scalars(statement))

    def count_for_shelf_workbench(
        self,
        *,
        batch_id: str | None = None,
        product_id: str | None = None,
        shelf_location: str | None = None,
        shelf_area: str | None = None,
        shelf_number: str | None = None,
        shelf_level: str | None = None,
        state: str = "all",
        on_date: date | None = None,
        include_archived: bool = False,
        only_shelved: bool = True,
    ) -> int:
        filtered = self._shelf_workbench_statement(
            batch_id=batch_id,
            product_id=product_id,
            shelf_location=shelf_location,
            shelf_area=shelf_area,
            shelf_number=shelf_number,
            shelf_level=shelf_level,
            state=state,
            on_date=on_date,
            include_archived=include_archived,
            only_shelved=only_shelved,
            sort_by="location",
        )
        count_statement = select(func.count()).select_from(filtered.order_by(None).subquery())
        return int(self.session.scalar(count_statement) or 0)

    @staticmethod
    def _shelf_workbench_statement(
        *,
        batch_id: str | None,
        product_id: str | None,
        shelf_location: str | None,
        shelf_area: str | None,
        shelf_number: str | None,
        shelf_level: str | None,
        state: str,
        on_date: date | None,
        include_archived: bool,
        only_shelved: bool = True,
        sort_by: str = "location",
    ):
        reference_date = on_date or date.today()
        statement = select(ProductBatch)
        if not include_archived:
            statement = statement.where(ProductBatch.batch_status == 1)
        if only_shelved:
            statement = statement.where(ProductBatch.shelf_location.isnot(None))
        if batch_id:
            statement = statement.where(ProductBatch.batch_id.ilike(f"%{batch_id}%"))
        if product_id:
            statement = statement.where(ProductBatch.product_id == product_id)
        if shelf_location:
            statement = statement.where(ProductBatch.shelf_location == shelf_location)
        elif shelf_area or shelf_number or shelf_level:
            area_pattern = shelf_area or "_"
            shelf_pattern = shelf_number or "__"
            level_pattern = shelf_level or "__"
            statement = statement.where(
                ProductBatch.shelf_location.like(
                    f"{area_pattern}-{shelf_pattern}-{level_pattern}"
                )
            )
        if state == "sellable":
            statement = statement.where(ProductBatch.shelf_stock > 0).where(
                ProductBatch.expiry_date >= reference_date
            )
        elif state == "unsellable":
            statement = statement.where(
                or_(
                    ProductBatch.shelf_stock <= 0,
                    ProductBatch.expiry_date < reference_date,
                )
            )
        if sort_by == "product":
            statement = statement.join(
                Product, Product.product_id == ProductBatch.product_id
            )
            return statement.order_by(
                Product.product_name,
                ProductBatch.expiry_date,
                ProductBatch.batch_id,
            )
        if sort_by == "expiry":
            return statement.order_by(
                ProductBatch.expiry_date,
                ProductBatch.batch_id,
            )
        return statement.order_by(
            case((ProductBatch.shelf_location.is_(None), 1), else_=0),
            ProductBatch.shelf_location,
            ProductBatch.expiry_date,
            ProductBatch.batch_id,
        )

    def add(self, batch: ProductBatch) -> ProductBatch:
        self.session.add(batch)
        return batch
