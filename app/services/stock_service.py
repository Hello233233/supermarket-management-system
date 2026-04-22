"""Shared stock domain service."""

from __future__ import annotations

from decimal import Decimal

from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError

SHELF_REMOVE_TARGETS = {
    "warehouse": ("returned_to_warehouse", "转回仓库"),
    "return_to_warehouse": ("returned_to_warehouse", "转回仓库"),
    "unavailable": ("held_unavailable", "暂存不可售"),
    "hold": ("held_unavailable", "暂存不可售"),
}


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
        self,
        batch_id: str,
        quantity: Decimal | int | float | str,
        *,
        actor_id: str,
        source: str,
        remark: str | None = None,
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        batch.warehouse_stock += amount
        metadata = {"batch_id": batch_id, "quantity": str(amount), "source": source}
        if remark:
            metadata["remark"] = remark
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.inbound",
            message=f"已增加批次 {batch_id} 的仓库库存。",
            metadata=metadata,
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
        self,
        batch_id: str,
        quantity: Decimal | int | float | str,
        *,
        actor_id: str,
        source: str,
        target: str = "warehouse",
        reason: str | None = None,
    ) -> str:
        amount = self._normalize(quantity)
        target_key = str(target or "warehouse").strip().lower()
        if target_key not in SHELF_REMOVE_TARGETS:
            raise ValidationError("下架目标只能是转回仓库或暂存不可售。")
        target_status, target_label = SHELF_REMOVE_TARGETS[target_key]

        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        if batch.shelf_stock < amount:
            raise ConflictError("货架库存不足，无法执行该操作。")
        previous_location = batch.shelf_location
        batch.shelf_stock -= amount
        batch.warehouse_stock += amount
        if batch.shelf_stock == 0:
            batch.shelf_location = None

        metadata = {
            "batch_id": batch_id,
            "quantity": str(amount),
            "source": source,
            "target_status": target_status,
            "target_label": target_label,
            "from_location": previous_location,
            "actor_id": actor_id,
        }
        if reason:
            metadata["reason"] = reason
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.shelf_remove",
            message=f"已将批次 {batch_id} 下架至{target_label}。",
            metadata=metadata,
        )
        return target_status

    def scrap(
        self,
        batch_id: str,
        quantity: Decimal | int | float | str,
        *,
        location: str,
        actor_id: str,
        source: str,
        reason: str,
    ) -> None:
        amount = self._normalize(quantity)
        reason = str(reason or "").strip()
        if not reason:
            raise ValidationError("报废原因不能为空。")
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
                "reason": reason,
                "operation_result": "scrapped",
                "actor_id": actor_id,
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
