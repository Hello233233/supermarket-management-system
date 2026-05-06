from __future__ import annotations

import json
from decimal import Decimal

from app.models.product_batch import ProductBatch
from app.models.system_log import SystemLog
from tests.conftest import seed_batch, seed_product_graph, seed_staff


def _login(client) -> None:
    response = client.post(
        "/login",
        json={"account": "warehouse", "password": "password123"},
    )
    assert response.status_code == 200


def test_inventory_flow_updates_stocks_and_logs(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-FLOW")

    _login(client)

    inbound = client.post(
        "/inventory/inbound",
        json={"batch_id": "B-FLOW", "quantity": "10"},
    )
    assert inbound.status_code == 201

    putaway = client.post(
        "/shelf/putaway",
        json={
            "batch_id": "B-FLOW",
            "quantity": "6",
            "shelf_area": "A",
            "shelf_number": "01",
            "shelf_level": "01",
        },
    )
    assert putaway.status_code == 200

    transfer = client.post(
        "/shelf/transfer",
        json={
            "batch_id": "B-FLOW",
            "shelf_area": "A",
            "shelf_number": "02",
            "shelf_level": "01",
        },
    )
    assert transfer.status_code == 200

    scrap = client.post(
        "/inventory/scrap",
        json={
            "batch_id": "B-FLOW",
            "quantity": "1",
            "location": "shelf",
            "reason": "damaged package",
        },
    )
    assert scrap.status_code == 200

    remove = client.post(
        "/shelf/remove",
        json={
            "batch_id": "B-FLOW",
            "quantity": "5",
            "target_status": "warehouse",
            "reason": "pause sales",
        },
    )
    assert remove.status_code == 200

    db_session.expire_all()
    batch = db_session.get(ProductBatch, "B-FLOW")
    assert batch is not None
    assert batch.warehouse_stock == Decimal("9.000")
    assert batch.shelf_stock == Decimal("0.000")
    assert batch.shelf_location is None

    logs = list(db_session.query(SystemLog).order_by(SystemLog.log_id).all())
    operation_types = [log.operation_type for log in logs]
    assert operation_types == [
        "auth.login",
        "stock.inbound",
        "stock.putaway",
        "stock.transfer",
        "stock.scrap",
        "stock.shelf_remove",
    ]

    inbound_log = next(log for log in logs if log.operation_type == "stock.inbound")
    inbound_payload = json.loads(inbound_log.operation_description)
    assert inbound_payload["metadata"]["batch_id"] == "B-FLOW"
    assert inbound_payload["metadata"]["quantity"] == "10.000"

    scrap_log = next(log for log in logs if log.operation_type == "stock.scrap")
    scrap_payload = json.loads(scrap_log.operation_description)
    assert scrap_payload["metadata"]["reason"] == "damaged package"
    assert scrap_payload["metadata"]["operation_result"] == "scrapped"

    remove_log = next(log for log in logs if log.operation_type == "stock.shelf_remove")
    remove_payload = json.loads(remove_log.operation_description)
    assert remove_payload["metadata"]["target_status"] == "returned_to_warehouse"
    assert remove_payload["metadata"]["reason"] == "pause sales"


def test_putaway_then_transfer_preserves_single_active_shelf_location(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-LOC", warehouse_stock="8.000")

    _login(client)
    client.post(
        "/shelf/putaway",
        json={
            "batch_id": "B-LOC",
            "quantity": "8",
            "shelf_area": "S",
            "shelf_number": "01",
            "shelf_level": "01",
        },
    )
    client.post(
        "/shelf/transfer",
        json={
            "batch_id": "B-LOC",
            "shelf_area": "S",
            "shelf_number": "02",
            "shelf_level": "01",
        },
    )

    db_session.expire_all()
    batch = db_session.get(ProductBatch, "B-LOC")
    assert batch is not None
    assert batch.shelf_location == "S-02-01"
    assert batch.shelf_stock == Decimal("8.000")


def test_shelf_workbench_tracks_selected_batch_after_inventory_actions(
    client, db_session
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-WORKBENCH", warehouse_stock="5.000")

    _login(client)

    initial_page = client.get("/shelf", query_string={"selected_batch_id": "B-WORKBENCH"})
    assert initial_page.status_code == 200
    initial_html = initial_page.get_data(as_text=True)
    assert "B-WORKBENCH" in initial_html
    assert "未上架" in initial_html
    assert "不可售" in initial_html

    putaway = client.post(
        "/shelf/putaway",
        json={
            "batch_id": "B-WORKBENCH",
            "quantity": "4",
            "shelf_area": "A",
            "shelf_number": "01",
            "shelf_level": "01",
        },
    )
    assert putaway.status_code == 200

    after_putaway = client.get(
        "/shelf",
        query_string={"state": "sellable", "selected_batch_id": "B-WORKBENCH"},
    )
    assert after_putaway.status_code == 200
    after_putaway_html = after_putaway.get_data(as_text=True)
    assert "A-01-01" in after_putaway_html
    assert "1.000" in after_putaway_html
    assert "4.000" in after_putaway_html
    assert "可售" in after_putaway_html

    transfer = client.post(
        "/shelf/transfer",
        json={
            "batch_id": "B-WORKBENCH",
            "shelf_area": "B",
            "shelf_number": "02",
            "shelf_level": "01",
        },
    )
    assert transfer.status_code == 200

    after_transfer = client.get(
        "/shelf",
        query_string={
            "shelf_area": "B",
            "shelf_number": "02",
            "shelf_level": "01",
            "selected_batch_id": "B-WORKBENCH",
        },
    )
    assert after_transfer.status_code == 200
    assert "B-02-01" in after_transfer.get_data(as_text=True)

    unavailable = client.post(
        "/shelf/remove",
        json={
            "batch_id": "B-WORKBENCH",
            "quantity": "4",
            "target_status": "unavailable",
            "reason": "quality hold",
        },
    )
    assert unavailable.status_code == 200

    after_unavailable = client.get(
        "/shelf",
        query_string={"state": "unsellable", "selected_batch_id": "B-WORKBENCH"},
    )
    assert after_unavailable.status_code == 200
    after_unavailable_html = after_unavailable.get_data(as_text=True)
    assert "5.000" in after_unavailable_html
    assert "0.000" in after_unavailable_html
    assert "未上架" in after_unavailable_html
    assert "不可售" in after_unavailable_html
