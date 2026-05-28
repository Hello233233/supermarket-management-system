"""Member domain model."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.order import Order


class Member(Base):
    __tablename__ = "Members"

    member_id: Mapped[str] = mapped_column("MemberID", String(32), primary_key=True)
    member_name: Mapped[str] = mapped_column("MemberName", String(100), nullable=False)
    birthday: Mapped[date | None] = mapped_column("Birthday", Date(), nullable=True)
    member_phone: Mapped[str] = mapped_column(
        "MemberPhone", String(20), nullable=False, unique=True
    )
    points: Mapped[Decimal] = mapped_column(
        "Points", Numeric(18, 2), nullable=False, default=Decimal("0.00")
    )
    member_level: Mapped[str] = mapped_column(
        "MemberLevel", String(30), nullable=False, default="standard"
    )

    orders: Mapped[list[Order]] = relationship(back_populates="member")
