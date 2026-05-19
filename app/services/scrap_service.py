"""Scrap workflow service."""

from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy.orm import Session

from app.repositories.product_batch_repository import ProductBatchRepository
from app.services.common import format_quantity
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class ScrapService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.batches = ProductBatchRepository(session)

    def preview_batch(self, batch_id: str) -> dict[str, str]:
        normalized_batch_id = str(batch_id or "").strip()
        if not normalized_batch_id:
            raise ValidationError("批次号不能为空。")
        batch = self.batches.get_by_id(normalized_batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {normalized_batch_id}。")
        if batch.batch_status != 1:
            raise ConflictError("已归档批次不能执行此操作。")
        return {
            "batchId": batch.batch_id,
            "productId": batch.product_id,
            "productName": batch.product.product_name if batch.product else "",
            "warehouseStock": format_quantity(batch.warehouse_stock),
            "shelfStock": format_quantity(batch.shelf_stock),
            "shelfLocation": batch.shelf_location or "",
            "expiryDate": batch.expiry_date.isoformat(),
        }

    def scrap(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        batch_id = str(payload.get("batch_id", "")).strip()
        quantity = payload.get("quantity")
        location = str(payload.get("location", "")).strip().lower()
        reason = str(payload.get("reason", "")).strip()

        if not batch_id:
            raise ValidationError("批次号不能为空。")
        if quantity in (None, ""):
            raise ValidationError("数量不能为空。")
        if not reason:
            raise ValidationError("报废原因不能为空。")

        with UnitOfWork.from_session(self.session) as uow:
            stock = StockService(uow)
            stock.scrap(
                batch_id,
                quantity,
                location=location,
                actor_id=actor_id,
                source="scrap",
                reason=reason,
            )
            batch = uow.product_batches.get_by_id(batch_id)
            return {
                "batchId": batch_id,
                "status": "scrapped",
                "warehouseStock": format_quantity(batch.warehouse_stock),
                "shelfStock": format_quantity(batch.shelf_stock),
            }
