from __future__ import annotations

from dataclasses import dataclass

import pytest

from app.services.stock_service import StockService
from app.utils.errors import ConflictError, ValidationError


@dataclass
class FakeBatch:
    batch_id: str
    warehouse_stock: int
    shelf_stock: int
    shelf_location: str | None
    batch_status: int = 1


class FakeBatchRepository:
    def __init__(self, batches: dict[str, FakeBatch]) -> None:
        self._batches = batches

    def get_by_id_for_update(self, batch_id: str) -> FakeBatch | None:
        return self._batches.get(batch_id)


class FakeAuditLogs:
    def __init__(self) -> None:
        self.records: list[dict[str, object]] = []

    def record(self, **payload) -> None:
        self.records.append(payload)


class FakeUnitOfWork:
    def __init__(self, batches: dict[str, FakeBatch]) -> None:
        self.product_batches = FakeBatchRepository(batches)
        self.audit_logs = FakeAuditLogs()


def test_sell_clears_shelf_location_when_stock_reaches_zero() -> None:
    batch = FakeBatch(
        batch_id="B001",
        warehouse_stock=0,
        shelf_stock=2,
        shelf_location="A-01-01",
    )
    service = StockService(FakeUnitOfWork({"B001": batch}))

    service.sell("B001", "2.000", actor_id="A001", source="ORD-001")

    assert batch.shelf_stock == 0
    assert batch.shelf_location is None


def test_rollback_sale_restores_only_the_original_batch() -> None:
    target_batch = FakeBatch(
        batch_id="B-ORIGINAL",
        warehouse_stock=0,
        shelf_stock=1,
        shelf_location="S-01-01",
    )
    other_batch = FakeBatch(
        batch_id="B-OTHER",
        warehouse_stock=0,
        shelf_stock=4,
        shelf_location="S-02-01",
    )
    uow = FakeUnitOfWork({"B-ORIGINAL": target_batch, "B-OTHER": other_batch})
    service = StockService(uow)

    service.rollback_sale("B-ORIGINAL", "2.000", actor_id="A001", source="ORD-VOID")

    assert target_batch.shelf_stock == 3
    assert other_batch.shelf_stock == 4
    assert uow.audit_logs.records[-1]["metadata"] == {
        "batch_id": "B-ORIGINAL",
        "quantity": "2",
        "source": "ORD-VOID",
    }


def test_putaway_rejects_when_warehouse_stock_is_insufficient() -> None:
    batch = FakeBatch(
        batch_id="B001",
        warehouse_stock=1,
        shelf_stock=0,
        shelf_location=None,
    )
    service = StockService(FakeUnitOfWork({"B001": batch}))

    with pytest.raises(ConflictError):
        service.putaway("B001", "2.000", location="A-01-01", actor_id="A001", source="PUT-001")


def test_remove_shelf_stock_returns_quantity_to_warehouse_and_records_target() -> None:
    batch = FakeBatch(
        batch_id="B001",
        warehouse_stock=2,
        shelf_stock=3,
        shelf_location="A-01-01",
    )
    uow = FakeUnitOfWork({"B001": batch})
    service = StockService(uow)

    status = service.remove_shelf_stock(
        "B001",
        "1",
        actor_id="A001",
        source="shelf-remove",
        target="unavailable",
        reason="quality check",
    )

    assert status == "held_unavailable"
    assert batch.warehouse_stock == 3
    assert batch.shelf_stock == 2
    assert batch.shelf_location == "A-01-01"
    assert uow.audit_logs.records[-1]["metadata"] == {
        "batch_id": "B001",
        "quantity": "1",
        "source": "shelf-remove",
        "target_status": "held_unavailable",
        "target_label": "暂存不可售",
        "from_location": "A-01-01",
        "actor_id": "A001",
        "stock_bucket": "WarehouseStock",
        "availability_effect": "not_sellable_until_putaway",
        "reason": "quality check",
    }


def test_stock_actions_reject_fractional_quantities() -> None:
    batch = FakeBatch(
        batch_id="B001",
        warehouse_stock=0,
        shelf_stock=3,
        shelf_location="A-01-01",
    )
    service = StockService(FakeUnitOfWork({"B001": batch}))

    with pytest.raises(ValidationError):
        service.sell("B001", "1.500", actor_id="A001", source="ORD-001")


def test_archived_batches_reject_all_stock_mutations() -> None:
    methods = (
        lambda service: service.add_warehouse_stock(
            "B-ARCH", "1", actor_id="A001", source="INB-1"
        ),
        lambda service: service.putaway(
            "B-ARCH", "1", location="A-01-01", actor_id="A001", source="PUT-1"
        ),
        lambda service: service.transfer(
            "B-ARCH", location="A-02-01", actor_id="A001", source="TRN-1"
        ),
        lambda service: service.remove_shelf_stock(
            "B-ARCH", "1", actor_id="A001", source="REM-1"
        ),
        lambda service: service.scrap(
            "B-ARCH",
            "1",
            location="warehouse",
            actor_id="A001",
            source="SCR-1",
            reason="damaged",
        ),
        lambda service: service.rollback_sale(
            "B-ARCH", "1", actor_id="A001", source="VOID-1"
        ),
        lambda service: service.sell("B-ARCH", "1", actor_id="A001", source="ORD-1"),
    )

    for call in methods:
        batch = FakeBatch(
            batch_id="B-ARCH",
            warehouse_stock=5,
            shelf_stock=5,
            shelf_location="A-01-01",
            batch_status=0,
        )
        service = StockService(FakeUnitOfWork({"B-ARCH": batch}))

        with pytest.raises(ConflictError, match="已归档"):
            call(service)
