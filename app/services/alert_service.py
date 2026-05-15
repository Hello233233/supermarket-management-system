"""Inventory alert query workflows."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date
from math import ceil

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.repositories.system_repository import SystemRepository
from app.services.common import format_quantity

CATEGORY_LABELS = {
    "expired": "已过期",
    "unsellable": "不可售",
    "held_unavailable": "暂存不可售",
    "low_stock": "低库存",
    "near_expiry": "临期",
}

SEVERITY_LABELS = {
    "high": "高",
    "medium": "中",
    "low": "低",
}

SELLABLE_STATE_LABELS = {
    "sellable": "可售",
    "alert": "预警",
    "not_sellable": "不可售",
}


class AlertService:
    LOW_STOCK_THRESHOLD = 2
    NEAR_EXPIRY_DAYS = 3
    PAGE_SIZE = 20

    def __init__(self, session: Session) -> None:
        self.session = session

    def list_alerts(self, payload: Mapping[str, object]) -> dict[str, object]:
        today = date.today()
        shelf_remove_statuses = self._latest_shelf_remove_statuses()
        alerts = []
        for batch in self._list_batches():
            alert = self._classify(
                batch,
                today=today,
                shelf_remove_status=shelf_remove_statuses.get(batch.batch_id),
            )
            if alert is not None:
                alerts.append(alert)

        severity_rank = {"high": 0, "medium": 1, "low": 2}
        alerts.sort(key=lambda item: (severity_rank[item["severity"]], item["batchId"]))

        page = self._parse_positive_int(payload.get("page"), default=1)
        total = len(alerts)
        total_pages = max(1, ceil(total / self.PAGE_SIZE)) if total else 1
        if total and page > total_pages:
            page = total_pages
        start_index = (page - 1) * self.PAGE_SIZE
        end_index = start_index + self.PAGE_SIZE

        return {
            "summary": {
                "total": total,
                "high": sum(1 for item in alerts if item["severity"] == "high"),
                "medium": sum(1 for item in alerts if item["severity"] == "medium"),
                "sellable": sum(1 for item in alerts if item["sellableState"] == "sellable"),
                "alert": sum(1 for item in alerts if item["sellableState"] == "alert"),
                "not_sellable": sum(
                    1 for item in alerts if item["sellableState"] == "not_sellable"
                ),
            },
            "filters": {"page": page, "pageSize": self.PAGE_SIZE},
            "total": total,
            "totalPages": total_pages,
            "hasPrevious": page > 1,
            "hasNext": page < total_pages,
            "alerts": alerts[start_index:end_index],
        }

    def _list_batches(self) -> list[ProductBatch]:
        statement = (
            select(ProductBatch)
            .options(joinedload(ProductBatch.product).joinedload(Product.supplier))
            .where(ProductBatch.batch_status == 1)
            .order_by(ProductBatch.batch_id)
        )
        return list(self.session.scalars(statement))

    def _classify(
        self,
        batch: ProductBatch,
        *,
        today: date,
        shelf_remove_status: str | None = None,
    ) -> dict[str, object] | None:
        product = batch.product
        if product is None:
            return None

        days_to_expiry = (batch.expiry_date - today).days
        if shelf_remove_status == "held_unavailable" and batch.shelf_stock <= 0:
            category = "held_unavailable"
            severity = "high"
            sellable_state = "not_sellable"
        elif batch.expiry_date < today:
            category = "expired"
            severity = "high"
            sellable_state = "not_sellable"
        elif batch.shelf_stock <= 0 or not product.is_active:
            category = "unsellable"
            severity = "high"
            sellable_state = "not_sellable"
        elif batch.shelf_stock <= self.LOW_STOCK_THRESHOLD:
            category = "low_stock"
            severity = "medium"
            sellable_state = "alert"
        elif days_to_expiry <= self.NEAR_EXPIRY_DAYS:
            category = "near_expiry"
            severity = "medium"
            sellable_state = "alert"
        else:
            return None

        return {
            "batchId": batch.batch_id,
            "productId": batch.product_id,
            "productName": product.product_name,
            "supplierId": product.supplier_id,
            "category": category,
            "categoryLabel": CATEGORY_LABELS[category],
            "severity": severity,
            "severityLabel": SEVERITY_LABELS[severity],
            "sellableState": sellable_state,
            "sellableStateLabel": SELLABLE_STATE_LABELS[sellable_state],
            "warehouseStock": format_quantity(batch.warehouse_stock),
            "shelfStock": format_quantity(batch.shelf_stock),
            "expiryDate": batch.expiry_date.isoformat(),
            "daysToExpiry": days_to_expiry,
            "shelfLocation": batch.shelf_location,
        }

    def _latest_shelf_remove_statuses(self) -> dict[str, str]:
        logs, _total = SystemRepository(self.session).list_logs(
            operation_type="stock.shelf_remove"
        )
        statuses: dict[str, str] = {}
        for log in logs:
            payload = self._parse_log_payload(log.operation_description)
            metadata = payload.get("metadata", {})
            if not isinstance(metadata, dict):
                continue
            batch_id = str(metadata.get("batch_id") or "")
            target_status = str(metadata.get("target_status") or "")
            if batch_id and target_status and batch_id not in statuses:
                statuses[batch_id] = target_status
        return statuses

    @staticmethod
    def _parse_positive_int(raw_value: object, *, default: int) -> int:
        if raw_value in (None, ""):
            return default
        try:
            parsed = int(raw_value)
        except (TypeError, ValueError):
            return default
        return parsed if parsed > 0 else default

    @staticmethod
    def _parse_log_payload(raw: str) -> dict[str, object]:
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {"metadata": {}}
        if not isinstance(parsed, dict):
            return {"metadata": {}}
        parsed.setdefault("metadata", {})
        return parsed
