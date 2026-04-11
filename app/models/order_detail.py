"""Order detail domain model."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.order import Order
    from app.models.product_batch import ProductBatch


class OrderDetail(Base):
    __tablename__ = "OrderDetails"

    order_detail_id: Mapped[int] = mapped_column(
        "OrderDetailID",
        primary_key=True,
        autoincrement=True,
    )
    order_id: Mapped[str] = mapped_column("OrderID", ForeignKey("Orders.OrderID"), nullable=False)
    batch_id: Mapped[str] = mapped_column(
        "BatchID",
        ForeignKey("ProductBatches.BatchID"),
        nullable=False,
    )
    quantity: Mapped[Decimal] = mapped_column("Quantity", Numeric(18, 3), nullable=False)
    sales_price: Mapped[Decimal] = mapped_column("SalesPrice", Numeric(18, 2), nullable=False)

    order: Mapped[Order] = relationship(back_populates="order_details")
    batch: Mapped[ProductBatch] = relationship(back_populates="order_details")
