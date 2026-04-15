"""Scrap workflow service."""

from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy.orm import Session

from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ValidationError


class ScrapService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def scrap(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        batch_id = str(payload.get("batch_id", "")).strip()
        quantity = payload.get("quantity")
        location = str(payload.get("location", "")).strip().lower()
        reason = str(payload.get("reason", "")).strip()

        if not batch_id:
            raise ValidationError("批次号不能为空。")
        if quantity in (None, ""):
            raise ValidationError("数量不能为空。")

        with UnitOfWork.from_session(self.session) as uow:
            stock = StockService(uow)
            stock.scrap(batch_id, quantity, location=location, actor_id=actor_id, source="scrap")
            if reason:
                uow.audit_logs.record(
                    actor_id=actor_id,
                    operation_type="inventory.scrap_reason",
                    message=f"批次 {batch_id} 的报废原因",
                    metadata={"batch_id": batch_id, "reason": reason},
                )
            batch = uow.product_batches.get_by_id(batch_id)
            return {
                "batchId": batch_id,
                "status": "scrapped",
                "warehouseStock": f"{batch.warehouse_stock:.3f}",
                "shelfStock": f"{batch.shelf_stock:.3f}",
            }
