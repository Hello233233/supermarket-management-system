"""Staff repository."""

from __future__ import annotations

from sqlalchemy import func, select

from app.models.order import Order
from app.models.staff import Staff
from app.repositories.base import BaseRepository


class StaffRepository(BaseRepository):
    def list_all(self) -> list[Staff]:
        return list(self.session.scalars(select(Staff).order_by(Staff.staff_id)))

    def get_by_id(self, staff_id: str) -> Staff | None:
        return self.session.get(Staff, staff_id)

    def get_by_account(self, account: str) -> Staff | None:
        statement = select(Staff).where(func.lower(Staff.account) == account.lower())
        return self.session.scalar(statement)

    def account_exists(self, account: str, *, exclude_staff_id: str | None = None) -> bool:
        statement = (
            select(func.count())
            .select_from(Staff)
            .where(func.lower(Staff.account) == account.lower())
        )
        if exclude_staff_id:
            statement = statement.where(Staff.staff_id != exclude_staff_id)
        return bool(self.session.scalar(statement))

    def phone_exists(self, phone: str, *, exclude_staff_id: str | None = None) -> bool:
        statement = select(func.count()).select_from(Staff).where(Staff.staff_phone == phone)
        if exclude_staff_id:
            statement = statement.where(Staff.staff_id != exclude_staff_id)
        return bool(self.session.scalar(statement))

    def has_order_history(self, staff_id: str) -> bool:
        statement = select(func.count()).select_from(Order).where(Order.staff_id == staff_id)
        return bool(self.session.scalar(statement))

    def add(self, staff: Staff) -> Staff:
        self.session.add(staff)
        return staff
