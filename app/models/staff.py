"""Staff domain model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import EmploymentStatus, StaffRole

if TYPE_CHECKING:
    from app.models.order import Order
    from app.models.system_log import SystemLog


class Staff(Base):
    __tablename__ = "Staff"

    staff_id: Mapped[str] = mapped_column("StaffID", String(32), primary_key=True)
    staff_name: Mapped[str] = mapped_column("StaffName", String(100), nullable=False)
    staff_auth: Mapped[int] = mapped_column(
        "StaffAuth", nullable=False, default=int(StaffRole.CASHIER)
    )
    account: Mapped[str] = mapped_column("Account", String(50), nullable=False, unique=True)
    password: Mapped[str] = mapped_column("Password", String(255), nullable=False)
    employment_status: Mapped[int] = mapped_column(
        "EmploymentStatus",
        nullable=False,
        default=int(EmploymentStatus.ACTIVE),
    )
    staff_phone: Mapped[str | None] = mapped_column("StaffPhone", String(20), nullable=True)

    orders: Mapped[list[Order]] = relationship(back_populates="staff")
    system_logs: Mapped[list[SystemLog]] = relationship(back_populates="staff")

    @property
    def role(self) -> StaffRole:
        return StaffRole(self.staff_auth)

    @property
    def role_label(self) -> str:
        return self.role.label

    @property
    def is_active(self) -> bool:
        return self.employment_status == EmploymentStatus.ACTIVE

    @property
    def employment_label(self) -> str:
        return EmploymentStatus(self.employment_status).label
