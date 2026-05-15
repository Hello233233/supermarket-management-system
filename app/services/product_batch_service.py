"""Product batch master data service — independent from product master data."""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.product_batch import ProductBatch
from app.repositories.product_batch_repository import ProductBatchRepository
from app.repositories.system_repository import SystemRepository
from app.services.batch_label_service import BatchLabelService
from app.services.common import format_quantity
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class ProductBatchService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.batches = ProductBatchRepository(session)
        self.system = SystemRepository(session)
        self.batch_labels = BatchLabelService()

    def get_next_batch_id(self, *, today: date | None = None) -> str:
        current_day = today or date.today()
        prefix = f"BAT{current_day.strftime('%Y%m%d')}"
        max_sequence = 0

        for batch_id in self.batches.list_batch_ids():
            match = re.fullmatch(rf"{prefix}(\d{{4}})", batch_id)
            if not match:
                continue
            max_sequence = max(max_sequence, int(match.group(1)))

        return f"{prefix}{max_sequence + 1:04d}"

    def create_batch(
        self, product_id: str, payload: Mapping[str, object], *, actor_id: str
    ) -> tuple[ProductBatch, str]:
        batch_id = self.get_next_batch_id()
        if self.batches.get_by_id(batch_id):
            raise ConflictError(f"批次 {batch_id} 已存在。")

        batch = ProductBatch(
            batch_id=batch_id,
            product_id=product_id,
            manufacture_date=self._date(payload.get("manufacture_date"), field_name="生产日期"),
            expiry_date=self._date(payload.get("expiry_date"), field_name="到期日期"),
            purchase_price=self._decimal(payload.get("purchase_price"), field_name="采购价"),
            warehouse_stock=0,
            shelf_stock=0,
            batch_status=1,
            shelf_location=self._normalize_optional_shelf_location(payload),
        )
        self._validate_batch(batch)
        self.batches.add(batch)

        self.system.add_log(
            staff_id=actor_id,
            operation_type="batch.create",
            operation_description=f"已为商品 {product_id} 新增批次 {batch_id}",
        )
        self.session.commit()

        qr_label = self.batch_labels.build_data_uri(batch_id)
        return batch, qr_label

    def archive_batch(self, product_id: str, batch_id: str, *, actor_id: str) -> ProductBatch:
        with UnitOfWork.from_session(self.session) as uow:
            batch = uow.product_batches.get_by_id_for_update(batch_id)
            if batch is None:
                raise NotFoundError(f"未找到批次 {batch_id}。")
            if batch.product_id != product_id:
                raise ConflictError("批次不属于当前商品。")
            if batch.batch_status != 1:
                raise ConflictError("已归档批次不能重复归档。")
            total_stock = batch.warehouse_stock + batch.shelf_stock
            if total_stock != 0:
                raise ConflictError(
                    "批次仍有库存，无法归档。"
                    f"当前仓库 {format_quantity(batch.warehouse_stock)} + "
                    f"货架 {format_quantity(batch.shelf_stock)} = "
                    f"{format_quantity(total_stock)}"
                )
            batch.batch_status = 0
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="batch.archive",
                message=f"已归档批次 {batch_id}。",
                metadata={
                    "batch_id": batch_id,
                    "product_id": product_id,
                    "batch_status": 0,
                },
            )
            return batch

    def restore_batch(self, product_id: str, batch_id: str, *, actor_id: str) -> ProductBatch:
        with UnitOfWork.from_session(self.session) as uow:
            batch = uow.product_batches.get_by_id_for_update(batch_id)
            if batch is None:
                raise NotFoundError(f"未找到批次 {batch_id}。")
            if batch.product_id != product_id:
                raise ConflictError("批次不属于当前商品。")
            if batch.batch_status == 1:
                raise ConflictError("批次已是活跃状态，不能重复恢复。")
            batch.batch_status = 1
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="batch.restore",
                message=f"已恢复批次 {batch_id} 为活跃状态。",
                metadata={
                    "batch_id": batch_id,
                    "product_id": product_id,
                    "batch_status": 1,
                },
            )
            return batch

    def update_batch(
        self, product_id: str, batch_id: str, payload: Mapping[str, object], *, actor_id: str
    ) -> tuple[ProductBatch, str]:
        batch = self.batches.get_by_id(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        if batch.product_id != product_id:
            raise ConflictError("批次不属于当前商品。")

        if payload.get("batch_id") and str(payload["batch_id"]).strip() != batch_id:
            raise ValidationError("批次号不允许修改。")

        if "manufacture_date" in payload and payload.get("manufacture_date") not in (None, ""):
            batch.manufacture_date = self._date(
                payload.get("manufacture_date"),
                field_name="生产日期",
            )
        if "expiry_date" in payload and payload.get("expiry_date") not in (None, ""):
            batch.expiry_date = self._date(payload.get("expiry_date"), field_name="到期日期")
        if "purchase_price" in payload and payload.get("purchase_price") not in (None, ""):
            batch.purchase_price = self._decimal(payload.get("purchase_price"), field_name="采购价")
        if self._has_shelf_location_payload(payload):
            batch.shelf_location = self._normalize_optional_shelf_location(payload)

        self._validate_batch(batch)

        self.system.add_log(
            staff_id=actor_id,
            operation_type="batch.update",
            operation_description=f"已更新商品 {product_id} 批次 {batch_id} 的主数据",
        )
        self.session.commit()

        qr_label = self.batch_labels.build_data_uri(batch_id)
        return batch, qr_label

    def get_batch_context(self, product_id: str, batch_id: str) -> dict[str, object]:
        batch = self.batches.get_by_id(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        if batch.product_id != product_id:
            raise ConflictError("批次不属于当前商品。")
        product = batch.product
        return {
            "batchId": batch.batch_id,
            "productId": product_id,
            "productName": product.product_name if product else "",
            "category": product.category if product else "",
            "unit": product.unit if product else "",
            "supplierId": product.supplier_id if product else "",
            "manufactureDate": batch.manufacture_date.isoformat(),
            "expiryDate": batch.expiry_date.isoformat(),
            "purchasePrice": str(batch.purchase_price),
            "warehouseStock": format_quantity(batch.warehouse_stock),
            "shelfStock": format_quantity(batch.shelf_stock),
            "shelfLocation": batch.shelf_location or "",
        }

    def build_qr_label(self, batch_id: str) -> str:
        return self.batch_labels.build_data_uri(batch_id)

    def _validate_batch(self, batch: ProductBatch) -> None:
        if batch.purchase_price < 0:
            raise ValidationError("采购价不能为负数。")
        if batch.warehouse_stock < 0 or batch.shelf_stock < 0:
            raise ValidationError("批次库存不能为负数。")
        if batch.manufacture_date > batch.expiry_date:
            raise ValidationError("生产日期不能晚于到期日期。")

    @staticmethod
    def _has_shelf_location_payload(payload: Mapping[str, object]) -> bool:
        keys = {
            "shelf_location", "location", "shelf_area", "area",
            "shelf_number", "shelf", "shelf_level", "level",
        }
        return any(key in payload for key in keys)

    @classmethod
    def _normalize_optional_shelf_location(cls, payload: Mapping[str, object]) -> str | None:
        has_components = any(
            str(payload.get(key) or "").strip()
            for key in ("shelf_area", "area", "shelf_number", "shelf", "shelf_level", "level")
        )
        raw_location = str(payload.get("shelf_location") or payload.get("location") or "").strip()
        if not has_components and not raw_location:
            return None
        return StockService.normalize_shelf_location(payload if has_components else raw_location)

    @staticmethod
    def _decimal(raw: object, *, field_name: str) -> Decimal:
        if raw in (None, ""):
            raise ValidationError(f"{field_name}不能为空。")
        try:
            parsed = Decimal(str(raw))
        except Exception as exc:  # pragma: no cover
            raise ValidationError(f"{field_name}格式不正确。") from exc
        return parsed

    @staticmethod
    def _date(raw: object, *, field_name: str) -> date:
        if raw in (None, ""):
            raise ValidationError(f"{field_name}不能为空。")
        normalized = re.sub(r"\s+", "", str(raw))
        normalized = (
            normalized.replace("年", "-").replace("月", "-").replace("日", "")
            .replace("/", "-").replace(".", "-")
        )
        try:
            return date.fromisoformat(normalized)
        except ValueError as exc:
            raise ValidationError(f"{field_name}必须使用 YYYY-MM-DD 格式。") from exc
