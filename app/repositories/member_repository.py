"""Member repository."""

from __future__ import annotations

from sqlalchemy import func, select

from app.models.member import Member
from app.models.order import Order
from app.repositories.base import BaseRepository


class MemberRepository(BaseRepository):
    def list_all(self) -> list[Member]:
        return list(self.session.scalars(select(Member).order_by(Member.member_id)))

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
