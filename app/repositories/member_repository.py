"""Member repository."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import and_, func, or_, select

from app.models.member import Member
from app.models.order import Order
from app.repositories.base import BaseRepository


class MemberRepository(BaseRepository):
    def list_filtered(
        self,
        *,
        keywords: Sequence[str],
        page: int,
        page_size: int,
        level: str | None = None,
    ) -> tuple[list[Member], int]:
        statement = select(Member)
        count_statement = select(func.count()).select_from(Member)

        conditions = []
        for keyword in keywords:
            pattern = f"%{keyword}%"
            conditions.append(
                or_(
                    Member.member_id.ilike(pattern),
                    Member.member_name.ilike(pattern),
                    Member.member_phone.ilike(pattern),
                )
            )

        if level is not None:
            conditions.append(Member.member_level == level)

        if conditions:
            combined = and_(*conditions)
            statement = statement.where(combined)
            count_statement = count_statement.where(combined)

        statement = (
            statement.order_by(Member.member_id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        total = int(self.session.scalar(count_statement) or 0)
        return list(self.session.scalars(statement)), total

    def list_member_ids(self) -> list[str]:
        return list(self.session.scalars(select(Member.member_id).order_by(Member.member_id)))

    def get_by_id(self, member_id: str) -> Member | None:
        return self.session.get(Member, member_id)

    def get_by_phone(self, member_phone: str) -> Member | None:
        statement = select(Member).where(Member.member_phone == member_phone)
        return self.session.scalar(statement)

    def phone_exists(self, member_phone: str, *, exclude_member_id: str | None = None) -> bool:
        statement = (
            select(func.count()).select_from(Member).where(Member.member_phone == member_phone)
        )
        if exclude_member_id:
            statement = statement.where(Member.member_id != exclude_member_id)
        return bool(self.session.scalar(statement))

    def has_order_history(self, member_id: str) -> bool:
        statement = select(func.count()).select_from(Order).where(Order.member_id == member_id)
        return bool(self.session.scalar(statement))

    def add(self, member: Member) -> Member:
        self.session.add(member)
        return member
