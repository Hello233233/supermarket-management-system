"""Inbound and inbound-revert workflows."""

from __future__ import annotations

import json
from collections.abc import Mapping
from decimal import Decimal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.repositories.system_repository import SystemRepository
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class InboundService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.system = SystemRepository(session)

    def create_inbound(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        batch_id = str(payload.get("batch_id", "")).strip()
        if not batch_id:
            raise ValidationError("Batch ID is required.")
        quantity = payload.get("quantity")
        if quantity in (None, ""):
            raise ValidationError("Quantity is required.")

        record_id = f"INB-{uuid4().hex[:10].upper()}"
        remark = str(payload.get("remark", "")).strip() or None

        with UnitOfWork.from_session(self.session) as uow:
            stock = StockService(uow)
            stock.add_warehouse_stock(batch_id, quantity, actor_id=actor_id, source=record_id)
            batch = uow.product_batches.get_by_id(batch_id)
            if batch is None:
                raise NotFoundError(f"Batch '{batch_id}' was not found.")
            if batch.product is None or batch.product.supplier is None:
                raise ConflictError("Inbound requires a linked product and supplier.")
            if not batch.product.supplier.is_active:
                raise ConflictError("Disabled suppliers cannot participate in new inbound records.")
            if remark:
                uow.audit_logs.record(
                    actor_id=actor_id,
                    operation_type="inventory.inbound_note",
                    message=f"Remark for inbound {record_id}",
                    metadata={"record_id": record_id, "remark": remark},
                )
            return {
                "recordId": record_id,
                "batchId": batch.batch_id,
                "warehouseStock": f"{batch.warehouse_stock:.3f}",
            }

    def revert_inbound(self, record_id: str, *, actor_id: str) -> dict[str, str]:
        inbound_log = self.system.find_log_by_metadata(
            operation_type="stock.inbound",
            metadata_key="source",
            metadata_value=record_id,
        )
        if inbound_log is None:
            raise NotFoundError(f"Inbound record '{record_id}' was not found.")

        reverted_log = self.system.find_log_by_metadata(
            operation_type="stock.inbound_revert",
            metadata_key="record_id",
            metadata_value=record_id,
        )
        if reverted_log is not None:
            raise ConflictError("This inbound record has already been reverted.")

        payload = json.loads(inbound_log.operation_description)
        metadata = payload.get("metadata", {})
        batch_id = str(metadata.get("batch_id", "")).strip()
        quantity = Decimal(str(metadata.get("quantity", "0")))
        if not batch_id or quantity <= 0:
            raise ConflictError("Inbound log metadata is invalid and cannot be reverted.")

        with UnitOfWork.from_session(self.session) as uow:
            batch = uow.product_batches.get_by_id_for_update(batch_id)
            if batch is None:
                raise NotFoundError(f"Batch '{batch_id}' was not found.")
            if batch.warehouse_stock < quantity:
                raise ConflictError(
                    "Inbound cannot be reverted after the warehouse stock has been consumed."
                )
            batch.warehouse_stock -= quantity
            uow.audit_logs.record(
                actor_id=actor_id,
                operation_type="stock.inbound_revert",
                message=f"Reverted inbound {record_id}",
                metadata={
                    "record_id": record_id,
                    "batch_id": batch_id,
                    "quantity": str(quantity),
                },
            )
            return {
                "recordId": record_id,
                "status": "reverted",
                "warehouseStock": f"{batch.warehouse_stock:.3f}",
            }
