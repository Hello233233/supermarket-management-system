from __future__ import annotations

import json

import pytest

from app.models.product_batch import ProductBatch
from app.models.system_log import SystemLog
from app.services.product_batch_service import ProductBatchService
from app.utils.errors import ConflictError, NotFoundError
from tests.conftest import seed_batch, seed_product_graph, seed_staff


def test_archive_batch_with_zero_stock_marks_archived_and_logs(db_session) -> None:
    seed_staff(db_session)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(db_session, batch_id="B-ARCHIVE-ZERO", warehouse_stock="0", shelf_stock="0")

    archived = ProductBatchService(db_session).archive_batch(
        product.product_id,
        batch.batch_id,
        actor_id="A001",
    )

    assert archived.batch_status == 0
    db_session.expire_all()
    stored = db_session.get(ProductBatch, "B-ARCHIVE-ZERO")
    assert stored is not None
    assert stored.is_archived is True
    log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "batch.archive")
        .one()
    )
    payload = json.loads(log.operation_description)
    assert payload["metadata"]["batch_id"] == "B-ARCHIVE-ZERO"


@pytest.mark.parametrize(
    ("warehouse_stock", "shelf_stock", "message_part"),
    [
        ("2", "0", "当前仓库 2 + 货架 0 = 2"),
        ("0", "3", "当前仓库 0 + 货架 3 = 3"),
    ],
)
def test_archive_batch_rejects_non_zero_stock(
    db_session,
    warehouse_stock: str,
    shelf_stock: str,
    message_part: str,
) -> None:
    seed_staff(db_session)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(
        db_session,
        batch_id=f"B-ARCHIVE-BLOCK-{warehouse_stock}-{shelf_stock}",
        warehouse_stock=warehouse_stock,
        shelf_stock=shelf_stock,
    )

    with pytest.raises(ConflictError) as exc_info:
        ProductBatchService(db_session).archive_batch(
            product.product_id,
            batch.batch_id,
            actor_id="A001",
        )

    assert "批次仍有库存，无法归档" in str(exc_info.value)
    assert message_part in str(exc_info.value)


def test_archive_batch_rejects_already_archived(db_session) -> None:
    seed_staff(db_session)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(db_session, batch_id="B-ARCHIVE-AGAIN")
    batch.batch_status = 0
    db_session.commit()

    with pytest.raises(ConflictError, match="已归档"):
        ProductBatchService(db_session).archive_batch(
            product.product_id,
            batch.batch_id,
            actor_id="A001",
        )


def test_archive_batch_missing_batch_returns_not_found(db_session) -> None:
    seed_staff(db_session)
    _supplier, product = seed_product_graph(db_session)

    with pytest.raises(NotFoundError):
        ProductBatchService(db_session).archive_batch(
            product.product_id,
            "B-MISSING",
            actor_id="A001",
        )


def test_restore_batch_marks_archived_batch_active_and_logs(db_session) -> None:
    seed_staff(db_session)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(db_session, batch_id="B-RESTORE")
    batch.batch_status = 0
    db_session.commit()

    restored = ProductBatchService(db_session).restore_batch(
        product.product_id,
        batch.batch_id,
        actor_id="A001",
    )

    assert restored.batch_status == 1
    db_session.expire_all()
    stored = db_session.get(ProductBatch, "B-RESTORE")
    assert stored is not None
    assert stored.is_archived is False
    assert (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "batch.restore")
        .count()
        == 1
    )


def test_restore_batch_rejects_active_batch(db_session) -> None:
    seed_staff(db_session)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(db_session, batch_id="B-RESTORE-ACTIVE")

    with pytest.raises(ConflictError, match="活跃"):
        ProductBatchService(db_session).restore_batch(
            product.product_id,
            batch.batch_id,
            actor_id="A001",
        )
