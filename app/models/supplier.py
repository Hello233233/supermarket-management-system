"""Supplier domain model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import BusinessStatus

if TYPE_CHECKING:
    from app.models.product import Product


class Supplier(Base):
    __tablename__ = "Suppliers"

    supplier_id: Mapped[str] = mapped_column("SupplierID", String(32), primary_key=True)
    company_name: Mapped[str] = mapped_column("CompanyName", String(120), nullable=False)
    contact_person: Mapped[str] = mapped_column("ContactPerson", String(80), nullable=False)
    contact_phone: Mapped[str] = mapped_column("ContactPhone", String(20), nullable=False)
    business_status: Mapped[int] = mapped_column(
        "BusinessStatus",
        nullable=False,
        default=int(BusinessStatus.ACTIVE),
    )
    address: Mapped[str | None] = mapped_column("Address", String(255), nullable=True)

    products: Mapped[list[Product]] = relationship(back_populates="supplier")

    @property
    def is_active(self) -> bool:
        return self.business_status == BusinessStatus.ACTIVE

    @property
    def business_status_label(self) -> str:
        return BusinessStatus(self.business_status).label
