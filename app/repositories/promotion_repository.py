"""Promotion repository."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, false, func, or_, select, true
from sqlalchemy.orm import selectinload

from app.models.enums import RecordStatus
from app.models.promotion import PromotionRelation, PromotionStrategy
from app.repositories.base import BaseRepository


def _is_permanent_condition():
    return PromotionStrategy.is_permanent_flag == true()


def _is_not_permanent_condition():
    return PromotionStrategy.is_permanent_flag == false()


class PromotionRepository(BaseRepository):
    def list_all(self) -> list[PromotionStrategy]:
        statement = (
            select(PromotionStrategy)
            .options(selectinload(PromotionStrategy.product))
            .order_by(
                PromotionStrategy.start_time.desc(),
                PromotionStrategy.strategy_id,
            )
        )
        return list(self.session.scalars(statement))

    def list_filtered(
        self,
        *,
        keywords: Sequence[str],
        status: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        permanent: str | None = None,
        now: datetime | None = None,
    ) -> list[PromotionStrategy]:
        statement = self._filtered_statement(
            keywords=keywords,
            status=status,
            start_date=start_date,
            end_date=end_date,
            permanent=permanent,
            now=now,
        )
        return list(self.session.scalars(statement))

    def list_filtered_paginated(
        self,
        *,
        keywords: Sequence[str],
        status: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        permanent: str | None = None,
        now: datetime | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[PromotionStrategy], int]:
        statement = self._filtered_statement(
            keywords=keywords,
            status=status,
            start_date=start_date,
            end_date=end_date,
            permanent=permanent,
            now=now,
        )
        count_statement = select(func.count()).select_from(statement.order_by(None).subquery())
        total = int(self.session.scalar(count_statement) or 0)
        items = list(
            self.session.scalars(
                statement.offset((page - 1) * page_size).limit(page_size)
            )
        )
        return items, total

    def _filtered_statement(
        self,
        *,
        keywords: Sequence[str],
        status: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        permanent: str | None = None,
        now: datetime | None = None,
    ):
        statement = select(PromotionStrategy).options(selectinload(PromotionStrategy.product))
        current_time = now or datetime.utcnow()

        conditions = []
        if status == "active":
            conditions.append(PromotionStrategy.status == int(RecordStatus.ACTIVE))
            conditions.append(PromotionStrategy.start_time <= current_time)
            conditions.append(
                or_(
                    _is_permanent_condition(),
                    PromotionStrategy.end_time >= current_time,
                )
            )
        elif status == "inactive":
            conditions.append(PromotionStrategy.status == int(RecordStatus.INACTIVE))
        elif status == "expired":
            conditions.append(PromotionStrategy.status == int(RecordStatus.ACTIVE))
            conditions.append(_is_not_permanent_condition())
            conditions.append(PromotionStrategy.end_time < current_time)
        elif status == "not_started":
            conditions.append(PromotionStrategy.status == int(RecordStatus.ACTIVE))
            conditions.append(PromotionStrategy.start_time > current_time)

        if start_date is not None:
            conditions.append(
                PromotionStrategy.start_time >= datetime.combine(start_date, time.min)
            )
        if end_date is not None:
            conditions.append(
                or_(
                    PromotionStrategy.end_time.is_(None),
                    PromotionStrategy.end_time
                    < datetime.combine(end_date + timedelta(days=1), time.min),
                )
            )
        if permanent == "1":
            conditions.append(_is_permanent_condition())

        for keyword in keywords:
            pattern = f"%{keyword}%"
            conditions.append(
                PromotionStrategy.strategy_id.ilike(pattern)
                | PromotionStrategy.strategy_name.ilike(pattern)
                | PromotionStrategy.discount_type.ilike(pattern)
                | PromotionStrategy.product_id.ilike(pattern)
                | PromotionStrategy.member_level_req.ilike(pattern)
                | PromotionStrategy.remarks.ilike(pattern)
            )

        if conditions:
            statement = statement.where(and_(*conditions))

        statement = statement.order_by(
            PromotionStrategy.start_time.desc(),
            PromotionStrategy.strategy_id,
        )
        return statement

    def get_by_id(self, strategy_id: str) -> PromotionStrategy | None:
        statement = (
            select(PromotionStrategy)
            .options(selectinload(PromotionStrategy.product))
            .where(PromotionStrategy.strategy_id == strategy_id)
        )
        return self.session.scalar(statement)

    def list_active(self, *, when: datetime | None = None) -> list[PromotionStrategy]:
        current_time = when or datetime.utcnow()
        statement = (
            select(PromotionStrategy)
            .where(PromotionStrategy.status == int(RecordStatus.ACTIVE))
            .where(PromotionStrategy.start_time <= current_time)
            .where(
                or_(
                    _is_permanent_condition(),
                    PromotionStrategy.end_time >= current_time,
                )
            )
            .order_by(PromotionStrategy.strategy_id)
        )
        return list(self.session.scalars(statement))

    def add_strategy(self, strategy: PromotionStrategy) -> PromotionStrategy:
        self.session.add(strategy)
        return strategy

    def add_relation(self, relation: PromotionRelation) -> PromotionRelation:
        self.session.add(relation)
        return relation
