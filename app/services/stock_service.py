"""Shared stock domain service."""

from __future__ import annotations

from decimal import Decimal

from app.services.unit_of_work import UnitOfWork
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class StockService:
    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    @staticmethod
    def _normalize(quantity: Decimal | int | float | str) -> Decimal:
        amount = Decimal(str(quantity))
        if amount <= 0:
            raise ValidationError("Quantity must be greater than zero.")
        return amount

    def add_warehouse_stock(
        self, batch_id: str, quantity: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"Batch '{batch_id}' was not found.")
        batch.warehouse_stock += amount
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.inbound",
            message=f"Increased warehouse stock for {batch_id}",
            metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        )

    def putaway(
        self,
        batch_id: str,
        quantity: Decimal | int | float | str,
        *,
        location: str,
        actor_id: str,
        source: str,
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"Batch '{batch_id}' was not found.")
        if batch.warehouse_stock < amount:
            raise ConflictError("Warehouse stock is insufficient for putaway.")
        batch.warehouse_stock -= amount
        batch.shelf_stock += amount
        batch.shelf_location = location
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.putaway",
            message=f"Moved warehouse stock to shelf for {batch_id}",
            metadata={
                "batch_id": batch_id,
                "quantity": str(amount),
                "location": location,
                "source": source,
            },
        )

    def transfer(self, batch_id: str, *, location: str, actor_id: str, source: str) -> None:
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"Batch '{batch_id}' was not found.")
        if batch.shelf_stock <= 0:
            raise ConflictError("Only shelved stock can be transferred.")
        batch.shelf_location = location
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.transfer",
            message=f"Transferred batch {batch_id} to a new shelf location",
            metadata={"batch_id": batch_id, "location": location, "source": source},
        )

    def remove_shelf_stock(
        self, batch_id: str, quantity: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"Batch '{batch_id}' was not found.")
        if batch.shelf_stock < amount:
            raise ConflictError("Shelf stock is insufficient for this operation.")
        batch.shelf_stock -= amount
        if batch.shelf_stock == 0:
            batch.shelf_location = None
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.shelf_remove",
            message=f"Removed shelf stock for {batch_id}",
            metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        )

    def scrap(
        self,
        batch_id: str,
        quantity: Decimal | int | float | str,
        *,
        location: str,
        actor_id: str,
        source: str,
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"Batch '{batch_id}' was not found.")

        if location == "warehouse":
            if batch.warehouse_stock < amount:
                raise ConflictError("Warehouse stock is insufficient for scrapping.")
            batch.warehouse_stock -= amount
        elif location == "shelf":
            if batch.shelf_stock < amount:
                raise ConflictError("Shelf stock is insufficient for scrapping.")
            batch.shelf_stock -= amount
            if batch.shelf_stock == 0:
                batch.shelf_location = None
        else:
            raise ValidationError("Scrap location must be either 'warehouse' or 'shelf'.")

        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.scrap",
            message=f"Scrapped batch {batch_id}",
            metadata={
                "batch_id": batch_id,
                "quantity": str(amount),
                "location": location,
                "source": source,
            },
        )

    def rollback_sale(
        self, batch_id: str, quantity: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"Batch '{batch_id}' was not found.")
        batch.shelf_stock += amount
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.rollback_sale",
            message=f"Rolled back sold shelf stock for {batch_id}",
            metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        )

    def sell(
        self, batch_id: str, quantity: Decimal | int | float | str, *, actor_id: str, source: str
    ) -> None:
        amount = self._normalize(quantity)
        batch = self.uow.product_batches.get_by_id_for_update(batch_id)
        if batch is None:
            raise NotFoundError(f"Batch '{batch_id}' was not found.")
        if batch.shelf_stock < amount:
            raise ConflictError("Shelf stock is insufficient for checkout.")
        batch.shelf_stock -= amount
        if batch.shelf_stock == 0:
            batch.shelf_location = None
        self.uow.audit_logs.record(
            actor_id=actor_id,
            operation_type="stock.sale",
            message=f"Sold shelf stock for {batch_id}",
            metadata={"batch_id": batch_id, "quantity": str(amount), "source": source},
        )
