"""Shelf putaway, transfer, and remove workflows."""

from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy.orm import Session

from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ValidationError


class ShelfService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def putaway(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        batch_id = str(payload.get("batch_id", "")).strip()
        quantity = payload.get("quantity")
        location = str(payload.get("location", "")).strip()
        if not batch_id:
            raise ValidationError("Batch ID is required.")
        if quantity in (None, ""):
            raise ValidationError("Quantity is required.")
        if not location:
            raise ValidationError("Shelf location is required.")

        with UnitOfWork.from_session(self.session) as uow:
            stock = StockService(uow)
            stock.putaway(
                batch_id,
                quantity,
                location=location,
                actor_id=actor_id,
                source="putaway",
            )
            batch = uow.product_batches.get_by_id(batch_id)
            return {
                "batchId": batch_id,
                "location": batch.shelf_location or "",
                "warehouseStock": f"{batch.warehouse_stock:.3f}",
                "shelfStock": f"{batch.shelf_stock:.3f}",
            }

    def transfer(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        batch_id = str(payload.get("batch_id", "")).strip()
        location = str(payload.get("location", "")).strip()
        if not batch_id:
            raise ValidationError("Batch ID is required.")
        if not location:
            raise ValidationError("Shelf location is required.")

        with UnitOfWork.from_session(self.session) as uow:
            stock = StockService(uow)
            stock.transfer(batch_id, location=location, actor_id=actor_id, source="transfer")
            batch = uow.product_batches.get_by_id(batch_id)
            return {
                "batchId": batch_id,
                "location": batch.shelf_location or "",
                "shelfStock": f"{batch.shelf_stock:.3f}",
            }

    def remove(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        batch_id = str(payload.get("batch_id", "")).strip()
        quantity = payload.get("quantity")
        reason = str(payload.get("reason", "")).strip()
        if not batch_id:
            raise ValidationError("Batch ID is required.")
        if quantity in (None, ""):
            raise ValidationError("Quantity is required.")

        with UnitOfWork.from_session(self.session) as uow:
            stock = StockService(uow)
            stock.remove_shelf_stock(
                batch_id,
                quantity,
                actor_id=actor_id,
                source="shelf-remove",
            )
            if reason:
                uow.audit_logs.record(
                    actor_id=actor_id,
                    operation_type="inventory.shelf_remove_reason",
                    message=f"Shelf remove reason for {batch_id}",
                    metadata={"batch_id": batch_id, "reason": reason},
                )
            batch = uow.product_batches.get_by_id(batch_id)
            return {
                "batchId": batch_id,
                "status": "removed",
                "location": batch.shelf_location or "",
                "shelfStock": f"{batch.shelf_stock:.3f}",
            }
