"""Shared loyalty-points domain service."""

from __future__ import annotations

from decimal import Decimal

from app.services.unit_of_work import UnitOfWork
from app.utils.errors import NotFoundError, ValidationError


class PointsService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    @staticmethod
    def _normalize(points: Decimal | int | float | str) -> Decimal:
        amount = Decimal(str(points))
        if amount < 0:
            raise ValidationError("Points must not be negative.")
        return amount

    def accrue(
        self, member_id: str, points: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(points)
        member = self.uow.members.get_by_id(member_id)
        if member is None:
            raise NotFoundError(f"Member '{member_id}' was not found.")
        member.points += amount
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="points.accrue",
            message=f"Accrued points for {member_id}",
            metadata={"member_id": member_id, "points": str(amount), "source": source},
        )

    def rollback(
        self, member_id: str, points: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(points)
        member = self.uow.members.get_by_id(member_id)
        if member is None:
            raise NotFoundError(f"Member '{member_id}' was not found.")
        member.points = max(Decimal("0.00"), member.points - amount)
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="points.rollback",
            message=f"Rolled back points for {member_id}",
            metadata={"member_id": member_id, "points": str(amount), "source": source},
        )
