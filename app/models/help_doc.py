"""Help document model."""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class HelpDoc(Base):
    __tablename__ = "HelpDoc"

    module_file_name: Mapped[str] = mapped_column("ModuleFileName", String(255), primary_key=True)
    help_title: Mapped[str] = mapped_column("HelpTitle", String(120), nullable=False)
    help_content: Mapped[str] = mapped_column("HelpContent", Text(), nullable=False)
