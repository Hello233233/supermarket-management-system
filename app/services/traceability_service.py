"""Batch traceability aggregation."""

from __future__ import annotations

import json
from math import ceil

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.order_detail import OrderDetail
from app.models.product_batch import ProductBatch
from app.repositories.system_repository import SystemRepository
from app.services.common import format_quantity
from app.utils.errors import NotFoundError
from app.utils.formatting import format_audit_display, format_display

LIFECYCLE_LABELS = {
    "inbound": "入库",
    "inbound_revert": "入库回退",
    "putaway": "上架",
    "transfer": "货架转移",
    "shelf_remove_to_warehouse": "下架转回仓库",
    "shelf_remove_hold_unavailable": "下架暂存不可售",
    "scrap": "报废",
    "sale": "销售",
    "void_rollback": "作废回滚",
    "void_approval": "作废审批",
    "other": "其他",
}


class TraceabilityService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.system = SystemRepository(session)

    def get_traceability(self, batch_id: str, page: int = 1) -> dict[str, object]:
        batch = self.session.scalar(
            select(ProductBatch)
            .options(joinedload(ProductBatch.product))
            .where(ProductBatch.batch_id == batch_id)
        )
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")

        activities, total, total_pages, clamped_page = self._collect_log_activities(
            batch_id, page
        )

        return {
            "batchId": batch.batch_id,
            "productId": batch.product_id,
            "productName": batch.product.product_name if batch.product else None,
            "currentStock": {
                "warehouseStock": format_quantity(batch.warehouse_stock),
                "shelfStock": format_quantity(batch.shelf_stock),
                "shelfLocation": batch.shelf_location,
                "expiryDate": batch.expiry_date.isoformat(),
                "statusLabel": "已完结" if batch.is_archived else "活跃",
                "isArchived": batch.is_archived,
            },
            "activities": activities,
            "total": total,
            "totalPages": total_pages,
            "hasPrevious": clamped_page > 1,
            "hasNext": clamped_page < total_pages,
            "filters": {"page": clamped_page, "pageSize": 20},
        }

    def _collect_log_activities(
        self, batch_id: str, page: int, page_size: int = 20
    ) -> tuple[list[dict[str, object]], int, int, int]:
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
            lifecycle_action = self._classify_lifecycle_action(
                log.operation_type,
                metadata=metadata,
                restored_entry=restored_entry,
            )

            activities.append(
                {
                    "timestamp": format_audit_display(log.operation_time),
                    "operationType": log.operation_type,
                    "lifecycleAction": lifecycle_action,
                    "lifecycleLabel": LIFECYCLE_LABELS[lifecycle_action],
                    "message": payload.get("message") or log.operation_description,
                    "source": metadata.get("source")
                    or metadata.get("record_id")
                    or metadata.get("order_id"),
                    "quantity": quantity,
                    "targetStatus": metadata.get("target_status"),
                    "actorId": log.staff_id,
                    "metadata": metadata,
                }
            )
        total = len(activities)
        total_pages = max(1, ceil(total / page_size)) if total else 1

        if total and page > total_pages:
            page = total_pages

        start = (page - 1) * page_size
        end = start + page_size
        paged = activities[start:end]

        return paged, total, total_pages, page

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
                "quantity": format_quantity(detail.quantity),
                "salesPrice": f"{detail.sales_price:.2f}",
                "transactionTime": format_display(detail.order.transaction_time)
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

    @staticmethod
    def _classify_lifecycle_action(
        operation_type: str,
        *,
        metadata: dict[str, object],
        restored_entry: dict[str, object] | None,
    ) -> str:
        if restored_entry is not None:
            return "void_rollback"
        if operation_type == "stock.inbound":
            return "inbound"
        if operation_type == "stock.inbound_revert":
            return "inbound_revert"
        if operation_type == "stock.putaway":
            return "putaway"
        if operation_type == "stock.transfer":
            return "transfer"
        if operation_type == "stock.shelf_remove":
            if metadata.get("target_status") == "held_unavailable":
                return "shelf_remove_hold_unavailable"
            return "shelf_remove_to_warehouse"
        if operation_type == "stock.scrap":
            return "scrap"
        if operation_type == "stock.sale":
            return "sale"
        if operation_type == "stock.rollback_sale":
            return "void_rollback"
        if operation_type == "void.approve":
            return "void_approval"
        return "other"
