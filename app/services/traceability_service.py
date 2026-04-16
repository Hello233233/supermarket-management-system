"""Batch traceability aggregation."""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.order_detail import OrderDetail
from app.models.product_batch import ProductBatch
from app.repositories.system_repository import SystemRepository
from app.utils.errors import NotFoundError


class TraceabilityService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.system = SystemRepository(session)

    def get_traceability(self, batch_id: str) -> dict[str, object]:
        batch = self.session.scalar(
            select(ProductBatch)
            .options(joinedload(ProductBatch.product))
            .where(ProductBatch.batch_id == batch_id)
        )
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")

        return {
            "batchId": batch.batch_id,
            "productId": batch.product_id,
            "productName": batch.product.product_name if batch.product else None,
            "currentStock": {
                "warehouseStock": f"{batch.warehouse_stock:.3f}",
                "shelfStock": f"{batch.shelf_stock:.3f}",
                "shelfLocation": batch.shelf_location,
                "expiryDate": batch.expiry_date.isoformat(),
            },
            "orders": self._collect_order_details(batch_id),
            "activities": self._collect_log_activities(batch_id),
        }

    def _collect_log_activities(self, batch_id: str) -> list[dict[str, object]]:
        activities: list[dict[str, object]] = []
        logs, _total = self.system.list_logs()
        for log in sorted(logs, key=lambda item: item.operation_time):
            payload = self._parse_log_payload(log.operation_description)
            metadata = payload.get("metadata", {})
            restored_batches = metadata.get("restored_batches", [])
            restored_entry = next(
                (
                    item
                    for item in restored_batches
                    if str(item.get("batchId") or item.get("batch_id") or "") == batch_id
                ),
                None,
            )
            matches_batch = (
                str(metadata.get("batch_id") or "") == batch_id or restored_entry is not None
            )
            if not matches_batch:
                continue

            quantity = metadata.get("quantity")
            if restored_entry is not None:
                quantity = restored_entry.get("quantity")

            activities.append(
                {
                    "timestamp": log.operation_time.isoformat(),
                    "operationType": log.operation_type,
                    "message": payload.get("message") or log.operation_description,
                    "source": metadata.get("source")
                    or metadata.get("record_id")
                    or metadata.get("order_id"),
                    "quantity": quantity,
                    "actorId": log.staff_id,
                    "metadata": metadata,
                }
            )
        return activities

    def _collect_order_details(self, batch_id: str) -> list[dict[str, object]]:
        statement = (
            select(OrderDetail)
            .options(joinedload(OrderDetail.order))
            .where(OrderDetail.batch_id == batch_id)
            .order_by(OrderDetail.order_detail_id)
        )
        details = list(self.session.scalars(statement))
        return [
            {
                "orderId": detail.order_id,
                "orderDetailId": detail.order_detail_id,
                "quantity": f"{detail.quantity:.3f}",
                "salesPrice": f"{detail.sales_price:.2f}",
                "transactionTime": detail.order.transaction_time.isoformat()
                if detail.order
                else None,
                "orderStatus": detail.order.order_status if detail.order else None,
            }
            for detail in details
        ]

    @staticmethod
    def _parse_log_payload(raw: str) -> dict[str, object]:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {"message": raw, "metadata": {}}
        if not isinstance(parsed, dict):
            return {"message": raw, "metadata": {}}
        parsed.setdefault("message", raw)
        parsed.setdefault("metadata", {})
        return parsed
