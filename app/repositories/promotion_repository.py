"""Promotion repository."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from app.models.enums import RecordStatus
from app.models.promotion import PromotionRelation, PromotionStrategy
from app.repositories.base import BaseRepository


class PromotionRepository(BaseRepository):
    def list_all(self) -> list[PromotionStrategy]:
        statement = select(PromotionStrategy).order_by(
            PromotionStrategy.start_time.desc(),
            PromotionStrategy.strategy_id,
        )
        return list(self.session.scalars(statement))

    def get_by_id(self, strategy_id: str) -> PromotionStrategy | None:
        statement = select(PromotionStrategy).where(PromotionStrategy.strategy_id == strategy_id)
        return self.session.scalar(statement)

    def list_active(self, *, when: datetime | None = None) -> list[PromotionStrategy]:
        current_time = when or datetime.utcnow()
        statement = (
            select(PromotionStrategy)
            .where(PromotionStrategy.status == int(RecordStatus.ACTIVE))
            .where(PromotionStrategy.start_time <= current_time)
            .where(PromotionStrategy.end_time >= current_time)
            .order_by(PromotionStrategy.strategy_id)
        )
        return list(self.session.scalars(statement))

    def add_strategy(self, strategy: PromotionStrategy) -> PromotionStrategy:
        self.session.add(strategy)
        return strategy

    def add_relation(self, relation: PromotionRelation) -> PromotionRelation:
        self.session.add(relation)
        return relation
