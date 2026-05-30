"""Product domain model."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import ProductStatus

if TYPE_CHECKING:
    from app.models.product_batch import ProductBatch
    from app.models.promotion import PromotionStrategy
    from app.models.supplier import Supplier


class Product(Base):
    __tablename__ = "Products"

    product_id: Mapped[str] = mapped_column("ProductID", String(32), primary_key=True)
    supplier_id: Mapped[str] = mapped_column(
        "SupplierID",
        ForeignKey("Suppliers.SupplierID"),
        nullable=False,
    )
    product_name: Mapped[str] = mapped_column("ProductName", String(120), nullable=False)
    unit: Mapped[str] = mapped_column("Unit", String(20), nullable=False)
    retail_price: Mapped[Decimal] = mapped_column("RetailPrice", Numeric(18, 2), nullable=False)
    product_status: Mapped[int] = mapped_column(
        "ProductStatus",
        nullable=False,
        default=int(ProductStatus.ACTIVE),
    )
    category: Mapped[str] = mapped_column("Category", String(80), nullable=False)

    supplier: Mapped[Supplier] = relationship(back_populates="products")
    batches: Mapped[list[ProductBatch]] = relationship(back_populates="product")
    promotion_strategies: Mapped[list[PromotionStrategy]] = relationship(back_populates="product")

    @property
    def is_active(self) -> bool:
        return self.product_status == ProductStatus.ACTIVE

    @property
    def product_status_label(self) -> str:
        return ProductStatus(self.product_status).label

