"""Inventory alert query workflows."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from math import ceil

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.product import Product
from app.models.product_batch import ProductBatch

CATEGORY_LABELS = {
    "expired": "已过期",
    "unsellable": "不可售",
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
    LOW_STOCK_THRESHOLD = Decimal("2.000")
    NEAR_EXPIRY_DAYS = 3
    PAGE_SIZE = 20

    def __init__(self, session: Session) -> None:
        self.session = session

    def list_alerts(self, payload: Mapping[str, object]) -> dict[str, object]:
        today = date.today()
        alerts = []
        for batch in self._list_batches():
            alert = self._classify(batch, today=today)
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
            .order_by(ProductBatch.batch_id)
        )
        return list(self.session.scalars(statement))

    def _classify(self, batch: ProductBatch, *, today: date) -> dict[str, object] | None:
        product = batch.product
        if product is None:
            return None

        days_to_expiry = (batch.expiry_date - today).days
        if batch.expiry_date < today:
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
            "warehouseStock": f"{batch.warehouse_stock:.3f}",
            "shelfStock": f"{batch.shelf_stock:.3f}",
            "expiryDate": batch.expiry_date.isoformat(),
            "daysToExpiry": days_to_expiry,
            "shelfLocation": batch.shelf_location,
        }

    @staticmethod
    def _parse_positive_int(raw_value: object, *, default: int) -> int:
        if raw_value in (None, ""):
            return default
        try:
            parsed = int(raw_value)
        except (TypeError, ValueError):
            return default
        return parsed if parsed > 0 else default
