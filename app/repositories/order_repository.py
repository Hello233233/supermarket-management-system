"""Order repository."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from app.models.order import Order
from app.repositories.base import BaseRepository


class OrderRepository(BaseRepository):
    def get_by_id(self, order_id: str) -> Order | None:
        statement = (
            select(Order)
            .options(
                joinedload(Order.member),
                joinedload(Order.staff),
                selectinload(Order.order_details),
                selectinload(Order.promotion_relations),
            )
            .where(Order.order_id == order_id)
        )
        return self.session.scalar(statement)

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

    def add(self, order: Order) -> Order:
        self.session.add(order)
        return order
