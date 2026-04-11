"""Order domain model."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.member import Member
    from app.models.order_detail import OrderDetail
    from app.models.promotion import PromotionRelation
    from app.models.staff import Staff


class Order(Base):
    __tablename__ = "Orders"

    order_id: Mapped[str] = mapped_column("OrderID", String(40), primary_key=True)
    staff_id: Mapped[str] = mapped_column(
        "StaffID",
        ForeignKey("Staff.StaffID"),
        nullable=False,
    )
    member_id: Mapped[str | None] = mapped_column(
        "MemberID",
        ForeignKey("Members.MemberID"),
        nullable=True,
    )
    total_amount: Mapped[Decimal] = mapped_column(
        "TotalAmount",
        Numeric(18, 2),
        nullable=False,
    )
    actual_amount: Mapped[Decimal] = mapped_column(
        "ActualAmount",
        Numeric(18, 2),
        nullable=False,
    )
    transaction_time: Mapped[datetime] = mapped_column(
        "TransactionTime",
        DateTime(),
        nullable=False,
    )
    order_status: Mapped[int] = mapped_column("OrderStatus", nullable=False, default=0)

    staff: Mapped[Staff] = relationship(back_populates="orders")
    member: Mapped[Member | None] = relationship(back_populates="orders")
    order_details: Mapped[list[OrderDetail]] = relationship(back_populates="order")
    promotion_relations: Mapped[list[PromotionRelation]] = relationship(
        back_populates="order"
    )
