"""Shared loyalty-points domain service."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from app.services.member_level_service import MemberLevelService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import NotFoundError, ValidationError


class PointsService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    @staticmethod
    def _normalize(points: Decimal | int | float | str) -> Decimal:
        amount = Decimal(str(points))
        if amount < 0:
            raise ValidationError("积分不能为负数。")
        return amount

    def accrue(
        self,
        member_id: str,
        points: Decimal | int | float | str,
        *,
        actor_id: str,
        source: str,
        occurred_at: datetime | None = None,
    ) -> None:
        amount = self._normalize(points)
        member = self.uow.members.get_by_id(member_id)
        if member is None:
            raise NotFoundError(f"未找到会员 {member_id}。")
        previous_level = member.member_level
        member.points += amount
        current_level = MemberLevelService.apply_to_member(member)
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="points.accrue",
            message=f"已为会员 {member_id} 增加积分。",
            metadata={
                "member_id": member_id,
                "points": str(amount),
                "source": source,
                "previous_level": previous_level,
                "current_level": current_level,
            },
            occurred_at=occurred_at,
        )

    def rollback(
        self,
        member_id: str,
        points: Decimal | int | float | str,
        *,
        actor_id: str,
        source: str,
        occurred_at: datetime | None = None,
    ) -> None:
        amount = self._normalize(points)
        member = self.uow.members.get_by_id(member_id)
        if member is None:
            raise NotFoundError(f"未找到会员 {member_id}。")
        previous_level = member.member_level
        member.points = max(Decimal("0.00"), member.points - amount)
        current_level = MemberLevelService.apply_to_member(member)
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="points.rollback",
            message=f"已回退会员 {member_id} 的积分。",
            metadata={
                "member_id": member_id,
                "points": str(amount),
                "source": source,
                "previous_level": previous_level,
                "current_level": current_level,
            },
            occurred_at=occurred_at,
        )
