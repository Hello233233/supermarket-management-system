"""Order repository."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload, selectinload

from app.models.member import Member
from app.models.order import Order
from app.models.order_detail import OrderDetail
from app.models.product_batch import ProductBatch
from app.models.promotion import PromotionRelation
from app.models.staff import Staff
from app.repositories.base import BaseRepository


class OrderRepository(BaseRepository):
    def get_by_id(self, order_id: str) -> Order | None:
        statement = self._by_id_statement(order_id)
        return self.session.scalar(statement)

    def get_by_id_for_update(self, order_id: str) -> Order | None:
        statement = (
            self._by_id_statement(order_id)
            .with_for_update()
            .with_hint(Order, "WITH (UPDLOCK, HOLDLOCK, ROWLOCK)", dialect_name="mssql")
            .execution_options(populate_existing=True)
        )
        return self.session.scalar(statement)

    @staticmethod
    def _by_id_statement(order_id: str):
        statement = (
            select(Order)
            .options(
                joinedload(Order.member),
                joinedload(Order.staff),
                selectinload(Order.order_details)
                .joinedload(OrderDetail.batch)
                .joinedload(ProductBatch.product),
                selectinload(Order.promotion_relations).joinedload(PromotionRelation.strategy),
            )
            .where(Order.order_id == order_id)
        )
        return statement

    def list_by_status(self, *, status: int | None = None) -> list[Order]:
        statement = select(Order).options(joinedload(Order.member), joinedload(Order.staff))
        if status is not None:
            statement = statement.where(Order.order_status == status)
        statement = statement.order_by(Order.transaction_time.desc())
        return list(self.session.scalars(statement))

    def list_by_period(self, start: datetime, end: datetime) -> list[Order]:
        statement = (
            select(Order)
            .where(Order.transaction_time >= start, Order.transaction_time <= end)
            .order_by(Order.transaction_time.desc())
        )
        return list(self.session.scalars(statement))

    def list_filtered(
        self,
        *,
        status: int | None = None,
        staff_id: str | None = None,
        name: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        page: int = 1,
        page_size: int | None = None,
    ) -> tuple[list[Order], int]:
        statement = select(Order).options(joinedload(Order.member), joinedload(Order.staff))
        count_statement = select(func.count()).select_from(Order)
        if status is not None:
            statement = statement.where(Order.order_status == status)
            count_statement = count_statement.where(Order.order_status == status)
        if staff_id:
            statement = statement.where(Order.staff_id == staff_id)
            count_statement = count_statement.where(Order.staff_id == staff_id)
        if name:
            name_pattern = f"%{name}%"
            name_filter = or_(
                Order.staff.has(Staff.staff_name.ilike(name_pattern)),
                Order.member.has(Member.member_name.ilike(name_pattern)),
            )
            statement = statement.where(name_filter)
            count_statement = count_statement.where(name_filter)
        if start is not None:
            statement = statement.where(Order.transaction_time >= start)
            count_statement = count_statement.where(Order.transaction_time >= start)
        if end is not None:
            statement = statement.where(Order.transaction_time <= end)
            count_statement = count_statement.where(Order.transaction_time <= end)
        statement = statement.order_by(Order.transaction_time.desc(), Order.order_id.desc())
        if page_size is not None:
            statement = statement.offset((page - 1) * page_size).limit(page_size)
        total = int(self.session.scalar(count_statement) or 0)
        return list(self.session.scalars(statement)), total

    def add(self, order: Order) -> Order:
        self.session.add(order)
        return order
