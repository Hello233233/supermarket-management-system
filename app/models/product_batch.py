"""Product batch domain model."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.order_detail import OrderDetail
    from app.models.product import Product


class ProductBatch(Base):
    __tablename__ = "ProductBatches"

    batch_id: Mapped[str] = mapped_column("BatchID", String(40), primary_key=True)
    product_id: Mapped[str] = mapped_column(
        "ProductID",
        ForeignKey("Products.ProductID"),
        nullable=False,
    )
    manufacture_date: Mapped[date] = mapped_column("ManufactureDate", Date(), nullable=False)
    expiry_date: Mapped[date] = mapped_column("ExpiryDate", Date(), nullable=False)
    purchase_price: Mapped[Decimal] = mapped_column("PurchasePrice", Numeric(18, 2), nullable=False)
    warehouse_stock: Mapped[Decimal] = mapped_column(
        "WarehouseStock",
        Numeric(18, 3),
        nullable=False,
        default=Decimal("0.000"),
    )
    shelf_stock: Mapped[Decimal] = mapped_column(
        "ShelfStock",
        Numeric(18, 3),
        nullable=False,
        default=Decimal("0.000"),
    )
    shelf_location: Mapped[str | None] = mapped_column("ShelfLocation", String(60), nullable=True)

    product: Mapped[Product] = relationship(back_populates="batches")
    order_details: Mapped[list[OrderDetail]] = relationship(back_populates="batch")

    def is_sellable(self, *, on_date: date | None = None) -> bool:
        reference_date = on_date or date.today()
        return self.shelf_stock > 0 and self.expiry_date >= reference_date
