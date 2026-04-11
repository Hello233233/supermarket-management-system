"""System log model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.staff import Staff


class SystemLog(Base):
    __tablename__ = "SystemLogs"

    log_id: Mapped[int] = mapped_column("LogID", primary_key=True, autoincrement=True)
    staff_id: Mapped[str] = mapped_column("StaffID", ForeignKey("Staff.StaffID"), nullable=False)
    operation_type: Mapped[str] = mapped_column("OperationType", String(50), nullable=False)
    operation_description: Mapped[str] = mapped_column(
        "OperationDescription", Text(), nullable=False
    )
    operation_time: Mapped[datetime] = mapped_column("OperationTime", DateTime(), nullable=False)

    staff: Mapped[Staff] = relationship(back_populates="system_logs")
