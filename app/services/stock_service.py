"""Shared stock domain service."""

from __future__ import annotations

from decimal import Decimal

from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class StockService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    @staticmethod
    def _normalize(quantity: Decimal | int | float | str) -> Decimal:
        amount = Decimal(str(quantity))
        if amount <= 0:
            raise ValidationError("数量必须大于 0。")
        return amount

    def add_warehouse_stock(
        self, batch_id: str, quantity: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        batch.warehouse_stock += amount
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.inbound",
            message=f"已增加批次 {batch_id} 的仓库库存。",
            metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        )

    def putaway(
        self,
        batch_id: str,
        quantity: Decimal | int | float | str,
        *,
        location: str,
        actor_id: str,
        source: str,
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        if batch.warehouse_stock < amount:
            raise ConflictError("仓库库存不足，无法上架。")
        batch.warehouse_stock -= amount
        batch.shelf_stock += amount
        batch.shelf_location = location
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.putaway",
            message=f"已将批次 {batch_id} 从仓库转移到货架。",
            metadata={
                "batch_id": batch_id,
                "quantity": str(amount),
                "location": location,
                "source": source,
            },
        )

    def transfer(self, batch_id: str, *, location: str, actor_id: str, source: str) -> None:
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        if batch.shelf_stock <= 0:
            raise ConflictError("只有已在货架上的库存才能移位。")
        batch.shelf_location = location
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.transfer",
            message=f"已将批次 {batch_id} 移动到新的货架位置。",
            metadata={"batch_id": batch_id, "location": location, "source": source},
        )

    def remove_shelf_stock(
        self, batch_id: str, quantity: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        if batch.shelf_stock < amount:
            raise ConflictError("货架库存不足，无法执行该操作。")
        batch.shelf_stock -= amount
        if batch.shelf_stock == 0:
            batch.shelf_location = None
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.shelf_remove",
            message=f"已执行批次 {batch_id} 的下架操作。",
            metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        )

    def scrap(
        self,
        batch_id: str,
        quantity: Decimal | int | float | str,
        *,
        location: str,
        actor_id: str,
        source: str,
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")

        if location == "warehouse":
            if batch.warehouse_stock < amount:
                raise ConflictError("仓库库存不足，无法报废。")
            batch.warehouse_stock -= amount
        elif location == "shelf":
            if batch.shelf_stock < amount:
                raise ConflictError("货架库存不足，无法报废。")
            batch.shelf_stock -= amount
            if batch.shelf_stock == 0:
                batch.shelf_location = None
        else:
            raise ValidationError("报废位置只能是仓库（warehouse）或货架（shelf）。")

        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.scrap",
            message=f"已报废批次 {batch_id}。",
            metadata={
                "batch_id": batch_id,
                "quantity": str(amount),
                "location": location,
                "source": source,
            },
        )

    def rollback_sale(
        self, batch_id: str, quantity: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        batch.shelf_stock += amount
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.rollback_sale",
            message=f"已回滚批次 {batch_id} 的销售库存。",
            metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        )

    def sell(
        self, batch_id: str, quantity: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        if batch.shelf_stock < amount:
            raise ConflictError("货架库存不足，无法结账。")
        batch.shelf_stock -= amount
        if batch.shelf_stock == 0:
            batch.shelf_location = None
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.sale",
            message=f"已销售批次 {batch_id} 的货架库存。",
            metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        )
