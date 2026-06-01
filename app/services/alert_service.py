"""Inventory alert query workflows."""

from __future__ import annotations

import json
from collections import defaultdict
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
    "inactive_product": "商品停用",
    "held_unavailable": "暂存不可售",
    "low_stock": "低库存",
    "near_expiry": "临期",
}

RECOMMENDATION_TEXTS = {
    "expired": "存在已过期批次，请逐批下架并报废。",
    "near_expiry": "存在临期批次，请优先销售或下架检查。",
    "low_stock": "货架库存低于阈值，请补货或调整陈列。",
    "held_unavailable": "存在暂存不可售批次，请复核后下架或报废。",
    "inactive_product": "商品被停用，请重新启用商品或下架处理货架库存。",
    "unsellable": "货架无可售库存，请补货或调整商品状态。",
}

RECOMMENDATION_ORDER = [
    "expired",
    "near_expiry",
    "low_stock",
    "inactive_product",
    "held_unavailable",
    "unsellable",
]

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
    SHELF_REMOVE_LOG_SCAN_LIMIT = 500

    def __init__(self, session: Session) -> None:
        self.session = session

    def list_alerts(
        self,
        payload: Mapping[str, object],
        *,
        paginate: bool = True,
    ) -> dict[str, object]:
        today = date.today()
        shelf_remove_statuses = self._latest_shelf_remove_statuses()
        alerts = self._build_product_alerts(
            self._list_batches(),
            today=today,
            shelf_remove_statuses=shelf_remove_statuses,
        )

        severity_rank = {"high": 0, "medium": 1, "low": 2}
        alerts.sort(
            key=lambda item: (
                severity_rank[item["severity"]],
                item["nearestExpiryDate"] or "9999-12-31",
                item["productId"],
            )
        )

        total = len(alerts)
        if paginate:
            page = self._parse_positive_int(payload.get("page"), default=1)
            total_pages = max(1, ceil(total / self.PAGE_SIZE)) if total else 1
            if total and page > total_pages:
                page = total_pages
            start_index = (page - 1) * self.PAGE_SIZE
            end_index = start_index + self.PAGE_SIZE
            page_alerts = alerts[start_index:end_index]
        else:
            page = 1
            total_pages = 1
            page_alerts = alerts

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
            "hasPrevious": paginate and page > 1,
            "hasNext": paginate and page < total_pages,
            "alerts": page_alerts,
        }

    def _list_batches(self) -> list[ProductBatch]:
        statement = (
            select(ProductBatch)
            .options(joinedload(ProductBatch.product).joinedload(Product.supplier))
            .where(ProductBatch.batch_status == 1)
            .order_by(ProductBatch.product_id, ProductBatch.expiry_date, ProductBatch.batch_id)
        )
        return list(self.session.scalars(statement))

    def _build_product_alerts(
        self,
        batches: list[ProductBatch],
        *,
        today: date,
        shelf_remove_statuses: Mapping[str, str],
    ) -> list[dict[str, object]]:
        batches_by_product: dict[str, list[ProductBatch]] = defaultdict(list)
        for batch in batches:
            if batch.product is not None:
                batches_by_product[batch.product_id].append(batch)

        alerts: list[dict[str, object]] = []
        for product_batches in batches_by_product.values():
            alert = self._summarize_product_alert(
                product_batches,
                today=today,
                shelf_remove_statuses=shelf_remove_statuses,
            )
            if alert is not None:
                alerts.append(alert)
        return alerts

    def _summarize_product_alert(
        self,
        batches: list[ProductBatch],
        *,
        today: date,
        shelf_remove_statuses: Mapping[str, str],
    ) -> dict[str, object] | None:
        product = batches[0].product
        if product is None:
            return None

        warehouse_stock_total = sum(batch.warehouse_stock for batch in batches)
        shelf_stock_total = sum(batch.shelf_stock for batch in batches)
        total_stock = warehouse_stock_total + shelf_stock_total
        expiry_risk_batches = [
            risk
            for batch in batches
            if (risk := self._expiry_risk_batch(batch, today=today)) is not None
        ]

        categories: list[str] = []
        if any(
            shelf_remove_statuses.get(batch.batch_id) == "held_unavailable"
            and batch.shelf_stock <= 0
            for batch in batches
        ):
            categories.append("held_unavailable")
        if any(item["category"] == "expired" for item in expiry_risk_batches):
            categories.append("expired")
        if shelf_stock_total <= 0:
            categories.append("unsellable")
        if not product.is_active:
            categories.append("inactive_product")
        if shelf_stock_total <= self.LOW_STOCK_THRESHOLD:
            categories.append("low_stock")
        if any(item["category"] == "near_expiry" for item in expiry_risk_batches):
            categories.append("near_expiry")

        if not categories:
            return None

        category = categories[0]
        high_severity_categories = {"held_unavailable", "expired", "unsellable"}
        severity = (
            "high"
            if any(item in high_severity_categories for item in categories)
            else "medium"
        )
        sellable_state = "not_sellable" if severity == "high" else "alert"
        nearest_risk = expiry_risk_batches[0] if expiry_risk_batches else None

        recommendations = self._recommendations(categories)

        return {
            "productId": product.product_id,
            "productName": product.product_name,
            "supplierId": product.supplier_id,
            "supplierName": product.supplier.company_name if product.supplier else "",
            "category": category,
            "categoryLabel": "、".join(CATEGORY_LABELS[item] for item in categories),
            "categories": categories,
            "severity": severity,
            "severityLabel": SEVERITY_LABELS[severity],
            "sellableState": sellable_state,
            "sellableStateLabel": SELLABLE_STATE_LABELS[sellable_state],
            "warehouseStockTotal": format_quantity(warehouse_stock_total),
            "shelfStockTotal": format_quantity(shelf_stock_total),
            "totalStock": format_quantity(total_stock),
            "threshold": format_quantity(self.LOW_STOCK_THRESHOLD),
            "expiryRiskCount": len(expiry_risk_batches),
            "nearestExpiryDate": nearest_risk["expiryDate"] if nearest_risk else "",
            "nearestExpiryBatchId": nearest_risk["batchId"] if nearest_risk else "",
            "recommendation": self._recommendation(recommendations),
            "recommendations": recommendations,
            "expiryRiskSummary": self._expiry_risk_summary(expiry_risk_batches),
            "expiryRiskBatches": expiry_risk_batches,
        }

    def _expiry_risk_batch(
        self,
        batch: ProductBatch,
        *,
        today: date,
    ) -> dict[str, object] | None:
        product = batch.product
        if product is None:
            return None
        days_to_expiry = (batch.expiry_date - today).days
        if batch.expiry_date < today:
            category = "expired"
            severity = "high"
            recommended_action = "报废或下架"
        elif days_to_expiry <= self.NEAR_EXPIRY_DAYS:
            category = "near_expiry"
            severity = "medium"
            recommended_action = "优先销售或下架检查"
        else:
            return None

        return {
            "batchId": batch.batch_id,
            "productId": batch.product_id,
            "productName": product.product_name,
            "warehouseStock": format_quantity(batch.warehouse_stock),
            "shelfStock": format_quantity(batch.shelf_stock),
            "shelfLocation": batch.shelf_location or "",
            "expiryDate": batch.expiry_date.isoformat(),
            "daysToExpiry": days_to_expiry,
            "category": category,
            "categoryLabel": CATEGORY_LABELS[category],
            "severity": severity,
            "severityLabel": SEVERITY_LABELS[severity],
            "recommendedAction": recommended_action,
        }

    @classmethod
    def _recommendations(cls, categories: list[str]) -> list[dict[str, str]]:
        recommendations: list[dict[str, str]] = []
        category_set = set(categories)
        for category in RECOMMENDATION_ORDER:
            if category not in category_set:
                continue
            severity = (
                "high"
                if category in {"expired", "held_unavailable", "unsellable"}
                else "medium"
            )
            recommendations.append(
                {
                    "type": category,
                    "severity": severity,
                    "severityLabel": SEVERITY_LABELS[severity],
                    "text": RECOMMENDATION_TEXTS[category],
                }
            )
        if not recommendations:
            recommendations.append(
                {
                    "type": "general",
                    "severity": "low",
                    "severityLabel": SEVERITY_LABELS["low"],
                    "text": "请按库存预警规则处理。",
                }
            )
        return recommendations

    @staticmethod
    def _recommendation(recommendations: list[dict[str, str]]) -> str:
        return " ".join(item["text"] for item in recommendations)

    @classmethod
    def _expiry_risk_summary(
        cls,
        expiry_risk_batches: list[dict[str, object]],
    ) -> dict[str, object]:
        near_warehouse = cls._sum_risk_stock(
            expiry_risk_batches,
            category="near_expiry",
            field="warehouseStock",
        )
        near_shelf = cls._sum_risk_stock(
            expiry_risk_batches,
            category="near_expiry",
            field="shelfStock",
        )
        expired_warehouse = cls._sum_risk_stock(
            expiry_risk_batches,
            category="expired",
            field="warehouseStock",
        )
        expired_shelf = cls._sum_risk_stock(
            expiry_risk_batches,
            category="expired",
            field="shelfStock",
        )
        near_total = near_warehouse + near_shelf
        expired_total = expired_warehouse + expired_shelf
        return {
            "nearExpiryWarehouseStock": format_quantity(near_warehouse),
            "nearExpiryShelfStock": format_quantity(near_shelf),
            "nearExpiryTotal": format_quantity(near_total),
            "hasNearExpiryStock": near_total > 0,
            "expiredWarehouseStock": format_quantity(expired_warehouse),
            "expiredShelfStock": format_quantity(expired_shelf),
            "expiredTotal": format_quantity(expired_total),
            "hasExpiredStock": expired_total > 0,
        }

    @staticmethod
    def _sum_risk_stock(
        expiry_risk_batches: list[dict[str, object]],
        *,
        category: str,
        field: str,
    ) -> int:
        total = 0
        for batch in expiry_risk_batches:
            if batch.get("category") != category:
                continue
            total += int(str(batch[field]))
        return total

    def _latest_shelf_remove_statuses(self) -> dict[str, str]:
        logs, _total = SystemRepository(self.session).list_logs(
            operation_type="stock.shelf_remove",
            page_size=self.SHELF_REMOVE_LOG_SCAN_LIMIT,
        )
        active_batch_ids = set(
            self.session.scalars(
                select(ProductBatch.batch_id).where(ProductBatch.batch_status == 1)
            )
        )
        statuses: dict[str, str] = {}
        for log in logs:
            payload = self._parse_log_payload(log.operation_description)
            metadata = payload.get("metadata", {})
            if not isinstance(metadata, dict):
                continue
            batch_id = str(metadata.get("batch_id") or "")
            target_status = str(metadata.get("target_status") or "")
            if batch_id not in active_batch_ids:
                continue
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
