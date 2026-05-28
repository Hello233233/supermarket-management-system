"""Promotion domain models."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import PromotionType, RecordStatus

if TYPE_CHECKING:
    from app.models.order import Order
    from app.models.product import Product


class PromotionStrategy(Base):
    __tablename__ = "PromotionStrategies"

    strategy_id: Mapped[str] = mapped_column("StrategyID", String(32), primary_key=True)
    strategy_name: Mapped[str] = mapped_column("StrategyName", String(120), nullable=False)
    discount_type: Mapped[str] = mapped_column(
        "DiscountType",
        String(32),
        nullable=False,
        default=PromotionType.DISCOUNT.value,
    )
    discount_value: Mapped[Decimal | None] = mapped_column(
        "DiscountValue",
        Numeric(18, 2),
        nullable=True,
    )
    threshold_amount: Mapped[Decimal | None] = mapped_column(
        "ThresholdAmount",
        Numeric(18, 2),
        nullable=True,
    )
    member_level_req: Mapped[str | None] = mapped_column(
        "MemberLevelReq",
        String(30),
        nullable=True,
    )
    start_time: Mapped[datetime] = mapped_column("StartTime", DateTime(), nullable=False)
    end_time: Mapped[datetime | None] = mapped_column("EndTime", DateTime(), nullable=True)
    is_permanent_flag: Mapped[bool] = mapped_column(
        "IsPermanent",
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
    )
    status: Mapped[int] = mapped_column("Status", nullable=False, default=int(RecordStatus.ACTIVE))
    remarks: Mapped[str | None] = mapped_column("Remarks", String(255), nullable=True)
    product_id: Mapped[str | None] = mapped_column(
        "ProductID",
        ForeignKey("Products.ProductID"),
        nullable=True,
    )

    product: Mapped[Product | None] = relationship(back_populates="promotion_strategies")
    promotion_relations: Mapped[list[PromotionRelation]] = relationship(back_populates="strategy")

    def is_active(self, when: datetime | None = None) -> bool:
        current_time = when or datetime.utcnow()
        if self.status != RecordStatus.ACTIVE:
            return False
        if self.start_time > current_time:
            return False
        if self.is_permanent_flag:
            return True
        return self.end_time is not None and current_time <= self.end_time

    @property
    def is_permanent(self) -> bool:
        return self.is_permanent_flag


class PromotionRelation(Base):
    __tablename__ = "PromotionRelations"

    relation_id: Mapped[int] = mapped_column(
        "RelationID",
        primary_key=True,
        autoincrement=True,
    )
    order_id: Mapped[str] = mapped_column("OrderID", ForeignKey("Orders.OrderID"), nullable=False)
    strategy_id: Mapped[str] = mapped_column(
        "StrategyID",
        ForeignKey("PromotionStrategies.StrategyID"),
        nullable=False,
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        "DiscountAmount",
        Numeric(18, 2),
        nullable=False,
    )

    order: Mapped[Order] = relationship(back_populates="promotion_relations")
    strategy: Mapped[PromotionStrategy] = relationship(back_populates="promotion_relations")
