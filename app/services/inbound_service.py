"""Inbound and inbound-revert workflows."""

from __future__ import annotations

import json
from collections.abc import Mapping
from uuid import uuid4

from sqlalchemy.orm import Session

from app.repositories.product_batch_repository import ProductBatchRepository
from app.repositories.system_repository import SystemRepository
from app.services.common import format_quantity
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class InboundService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.system = SystemRepository(session)
        self.batches = ProductBatchRepository(session)

    def create_inbound(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        forbidden = {
            "manufacture_date", "expiry_date", "purchase_price",
            "shelf_location", "location", "shelf_area", "area",
            "shelf_number", "shelf", "shelf_level", "level",
            "warehouse_stock", "shelf_stock",
            "manufactureDate", "expiryDate", "purchasePrice",
            "shelfLocation", "warehouseStock", "shelfStock",
            "shelfArea", "shelfNumber", "shelfLevel",
        }
        if any(key in payload for key in forbidden):
            raise ValidationError(
                "入库登记不能修改批次主数据，只能输入数量和备注。"
                "如需新增或修改批次，请在商品与批次页面操作。"
            )

        batch_id = str(payload.get("batch_id", "")).strip()
        product_id = str(payload.get("product_id", "")).strip()
        if not batch_id and product_id:
            candidates = self.batches.list_by_product(product_id)
            if len(candidates) == 1:
                batch_id = candidates[0].batch_id
            elif not candidates:
                raise NotFoundError(f"商品 {product_id} 暂无可入库批次。")
            else:
                raise ValidationError("该商品存在多个批次，请选择批次号。")
        if not batch_id:
            raise ValidationError("批次号不能为空。")
        quantity = payload.get("quantity")
        if quantity in (None, ""):
            raise ValidationError("数量不能为空。")

        record_id = f"INB-{uuid4().hex[:10].upper()}"
        remark = str(payload.get("remark", "")).strip() or None

        with UnitOfWork.from_session(self.session) as uow:
            batch = uow.product_batches.get_by_id(batch_id)
            if batch is None:
                raise NotFoundError(f"未找到批次 {batch_id}。")
            if batch.product is None or batch.product.supplier is None:
                raise ConflictError("入库记录必须关联商品和供应商。")
            if not batch.product.supplier.is_active:
                raise ConflictError("已停用供应商不能参与新的入库记录。")
            stock = StockService(uow)
            stock.add_warehouse_stock(
                batch_id,
                quantity,
                actor_id=actor_id,
                source=record_id,
                remark=remark,
            )
            return {
                "recordId": record_id,
                "batchId": batch.batch_id,
                "warehouseStock": format_quantity(batch.warehouse_stock),
            }

    def revert_inbound(self, record_id: str, *, actor_id: str) -> dict[str, str]:
        inbound_log = self.system.find_log_by_metadata(
            operation_type="stock.inbound",
            metadata_key="source",
            metadata_value=record_id,
        )
        if inbound_log is None:
            raise NotFoundError(f"未找到入库记录 {record_id}。")

        reverted_log = self.system.find_log_by_metadata(
            operation_type="stock.inbound_revert",
            metadata_key="record_id",
            metadata_value=record_id,
        )
        if reverted_log is not None:
            raise ConflictError("该入库记录已回退，不能重复回退。")

        payload = json.loads(inbound_log.operation_description)
        metadata = payload.get("metadata", {})
        batch_id = str(metadata.get("batch_id", "")).strip()
        try:
            quantity = StockService._normalize(metadata.get("quantity", "0"))
        except ValidationError as exc:
            raise ConflictError("入库日志元数据无效，无法回退。") from exc
        if not batch_id:
            raise ConflictError("入库日志元数据无效，无法回退。")

        with UnitOfWork.from_session(self.session) as uow:
            batch = uow.product_batches.get_by_id_for_update(batch_id)
            if batch is None:
                raise NotFoundError(f"未找到批次 {batch_id}。")
            if batch.batch_status != 1:
                raise ConflictError("已归档批次不能执行入库回退。")
            if batch.warehouse_stock < quantity:
                raise ConflictError(
                    "该入库记录关联的仓库库存已被消耗，无法回退。"
                )
            batch.warehouse_stock -= quantity
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="stock.inbound_revert",
                message=f"已回退入库记录 {record_id}",
                metadata={
                    "record_id": record_id,
                    "batch_id": batch_id,
                    "quantity": str(quantity),
                },
            )
            return {
                "recordId": record_id,
                "status": "reverted",
                "warehouseStock": format_quantity(batch.warehouse_stock),
            }
