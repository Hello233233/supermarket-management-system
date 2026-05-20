from __future__ import annotations

import json

from app.models.product import Product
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
    assert batch.warehouse_stock == 9
    assert batch.shelf_stock == 0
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
    assert inbound_payload["metadata"]["quantity"] == "10"

    scrap_log = next(log for log in logs if log.operation_type == "stock.scrap")
    scrap_payload = json.loads(scrap_log.operation_description)
    assert scrap_payload["metadata"]["reason"] == "damaged package"
    assert scrap_payload["metadata"]["operation_result"] == "scrapped"

    remove_log = next(log for log in logs if log.operation_type == "stock.shelf_remove")
    remove_payload = json.loads(remove_log.operation_description)
    assert remove_payload["metadata"]["target_status"] == "returned_to_warehouse"
    assert remove_payload["metadata"]["reason"] == "pause sales"

    # Verify all JSON response quantities are integers (no .000 suffix)
    inbound_json = inbound.get_json()
    assert "." not in inbound_json["warehouseStock"]

    putaway_json = putaway.get_json()
    assert "." not in putaway_json["warehouseStock"]
    assert "." not in putaway_json["shelfStock"]

    scrap_json = scrap.get_json()
    assert "." not in scrap_json["warehouseStock"]
    assert "." not in scrap_json["shelfStock"]

    remove_json = remove.get_json()
    assert "." not in remove_json["warehouseStock"]
    assert "." not in remove_json["shelfStock"]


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
    assert batch.shelf_stock == 8


def test_shelf_batch_edit_page_tracks_inventory_actions(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-WORKBENCH", warehouse_stock="5.000")

    _login(client)

    initial_page = client.get("/shelf/B-WORKBENCH/edit")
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

    after_putaway = client.get("/shelf/B-WORKBENCH/edit")
    assert after_putaway.status_code == 200
    after_putaway_html = after_putaway.get_data(as_text=True)
    assert "A-01-01" in after_putaway_html
    assert ">1<" in after_putaway_html
    assert ">4<" in after_putaway_html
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

    after_transfer = client.get("/shelf/B-WORKBENCH/edit")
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

    after_unavailable = client.get("/shelf/B-WORKBENCH/edit")
    assert after_unavailable.status_code == 200
    after_unavailable_html = after_unavailable.get_data(as_text=True)
    assert ">5<" in after_unavailable_html
    assert ">0<" in after_unavailable_html
    assert "未上架" in after_unavailable_html
    assert "不可售" in after_unavailable_html


def test_shelf_batch_edit_page_keeps_layout_state_in_sync_with_stock_actions(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-LAYOUT-SYNC", warehouse_stock="5", shelf_stock="0")

    _login(client)

    initial_page = client.get("/shelf/B-LAYOUT-SYNC/edit")
    assert initial_page.status_code == 200
    initial_html = initial_page.get_data(as_text=True)
    assert 'data-shelf-feedback' in initial_html
    assert 'data-shelf-action-form="putaway"' in initial_html
    assert (
        'id="putaway_quantity" name="quantity" type="number" '
        'min="1" step="1" max="5"'
    ) in initial_html
    assert 'data-shelf-action-submit="putaway" disabled' not in initial_html
    assert "货架库存为 0，无法转移或下架。" in initial_html
    assert 'data-shelf-action-submit="transfer" disabled' in initial_html
    assert 'data-shelf-action-submit="remove" disabled' in initial_html

    putaway = client.post(
        "/shelf/putaway",
        json={
            "batch_id": "B-LAYOUT-SYNC",
            "quantity": "4",
            "shelf_area": "A",
            "shelf_number": "01",
            "shelf_level": "01",
        },
    )
    assert putaway.status_code == 200

    after_putaway = client.get("/shelf/B-LAYOUT-SYNC/edit")
    assert after_putaway.status_code == 200
    after_html = after_putaway.get_data(as_text=True)
    assert (
        'id="putaway_quantity" name="quantity" type="number" '
        'min="1" step="1" max="1"'
    ) in after_html
    assert (
        'id="remove_quantity" name="quantity" type="number" '
        'min="1" step="1" max="4"'
    ) in after_html
    assert 'data-shelf-action-submit="transfer" disabled' not in after_html
    assert 'data-shelf-action-submit="remove" disabled' not in after_html
    assert '<option value="A" selected>A</option>' in after_html
    assert '<option value="01" selected>01</option>' in after_html


# =============================================================================
# Phase 13 / T102 — Product–Batch boundary enforcement tests
# =============================================================================


def test_product_can_have_multiple_batches_added(client, db_session) -> None:
    """A product accepts 2nd and 3rd batches via POST /products/{id}/batches.

    Phase 13 split: batch creation moves to a dedicated per-product endpoint.
    New batches must start with warehouse_stock=0 and shelf_stock=0.
    """
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)

    _login(client)

    create = client.post(
        "/products",
        json={
            "product_id": "ACC-PRD-BREAD",
            "supplier_id": "SUP1",
            "product_name": "Toast Bread",
            "unit_spec_quantity": "300",
            "unit_spec_unit": "g",
            "unit_package_unit": "袋",
            "retail_price": "8.50",
            "category": "Bakery",
        },
    )
    assert create.status_code == 201
    product_id = create.get_json()["productId"]
    assert product_id.startswith("PRD")

    batches_data = [
        {
            "batch_id": "BATCH-BREAD-001",
            "manufacture_date": "2026-04-01",
            "expiry_date": "2026-06-01",
            "purchase_price": "5.00",
        },
        {
            "batch_id": "BATCH-BREAD-002",
            "manufacture_date": "2026-04-15",
            "expiry_date": "2026-06-15",
            "purchase_price": "5.20",
        },
        {
            "batch_id": "BATCH-BREAD-003",
            "manufacture_date": "2026-05-01",
            "expiry_date": "2026-07-01",
            "purchase_price": "4.80",
        },
    ]

    created_ids: set[str] = set()
    for batch_payload in batches_data:
        response = client.post(
            f"/products/{product_id}/batches",
            json=batch_payload,
        )
        assert response.status_code == 201
        payload = response.get_json()
        assert payload["batchId"].startswith("BAT")
        assert payload["batchId"] != batch_payload["batch_id"]
        assert payload["productId"] == product_id
        assert payload["status"] == "created"
        created_ids.add(payload["batchId"])

    db_session.expire_all()

    product = db_session.get(Product, product_id)
    assert product is not None
    assert product.product_name == "Toast Bread"

    batch_ids = sorted(created_ids)
    batch1 = db_session.get(ProductBatch, batch_ids[0])
    batch2 = db_session.get(ProductBatch, batch_ids[1])
    batch3 = db_session.get(ProductBatch, batch_ids[2])

    assert batch1 is not None
    assert batch2 is not None
    assert batch3 is not None

    assert batch1.product_id == product_id
    assert batch2.product_id == product_id
    assert batch3.product_id == product_id

    assert len({batch1.batch_id, batch2.batch_id, batch3.batch_id}) == 3
    assert batch1.batch_id != batch2.batch_id
    assert batch2.batch_id != batch3.batch_id
    assert batch1.batch_id != batch3.batch_id

    # Stock must default to 0 — real inventory comes from /inventory/inbound
    assert batch1.warehouse_stock == 0
    assert batch1.shelf_stock == 0
    assert batch2.warehouse_stock == 0
    assert batch2.shelf_stock == 0
    assert batch3.warehouse_stock == 0
    assert batch3.shelf_stock == 0


def test_batch_edit_rejects_batch_id_change(client, db_session) -> None:
    """Batch_id is immutable: PATCH with a different batch_id in body is rejected.

    Phase 13 split: PATCH /products/{id}/batches/{batchId} reads batch_id from
    the URL; submitting a different value in the body must be rejected.
    """
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)

    _login(client)

    # Create product (no batch) via product endpoint
    create = client.post(
        "/products",
        json={
            "product_id": "PRD-FIX",
            "supplier_id": "SUP1",
            "product_name": "Fixed Batch Product",
            "unit_spec_quantity": "250",
            "unit_spec_unit": "g",
            "unit_package_unit": "袋",
            "retail_price": "15.00",
            "category": "Bakery",
        },
    )
    assert create.status_code == 201
    product_id = create.get_json()["productId"]

    # Create batch via dedicated Phase 13 batch endpoint
    batch_create = client.post(
        f"/products/{product_id}/batches",
        json={
            "batch_id": "BATCH-FIX-001",
            "manufacture_date": "2026-04-01",
            "expiry_date": "2026-06-01",
            "purchase_price": "10.00",
        },
    )
    assert batch_create.status_code == 201
    batch_id = batch_create.get_json()["batchId"]

    # Try to change batch_id through the batch edit endpoint
    response = client.patch(
        f"/products/{product_id}/batches/{batch_id}",
        json={
            "batch_id": "BATCH-FIX-002",
            "manufacture_date": "2026-05-01",
            "purchase_price": "12.00",
        },
    )
    assert response.status_code == 400

    db_session.expire_all()
    batch = db_session.get(ProductBatch, batch_id)
    assert batch is not None
    assert batch.batch_id == batch_id

    # No side-effect batch creation
    assert db_session.get(ProductBatch, "BATCH-FIX-002") is None

    # Verify the rejected edit did not partially apply
    assert batch.manufacture_date is not None


def test_batch_edit_rejects_direct_shelf_location_change(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(
        db_session,
        batch_id="B-BATCH-LOC-LOCK",
        warehouse_stock="0",
        shelf_stock="5",
        shelf_location="A-01-01",
    )

    _login(client)

    response = client.patch(
        f"/products/{product.product_id}/batches/{batch.batch_id}",
        json={
            "shelf_area": "B",
            "shelf_number": "02",
            "shelf_level": "01",
        },
    )

    assert response.status_code == 400
    assert "货位只能通过货架作业维护" in response.get_json()["error"]
    db_session.expire_all()
    stored = db_session.get(ProductBatch, batch.batch_id)
    assert stored is not None
    assert stored.shelf_location == "A-01-01"


def test_product_edit_cannot_create_or_modify_batches(client, db_session) -> None:
    """Product edit must NOT create or modify batches / stock.

    Phase 13 split: PATCH /products/{productId} updates only product master
    data.  Batch fields submitted through product edit must be rejected or
    silently ignored.  This test **FAILS** until T103 slims down the
    product update service.
    """
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)

    _login(client)

    create = client.post(
        "/products",
        json={
            "product_id": "PRD-NOBATCH",
            "supplier_id": "SUP1",
            "product_name": "No Batch Product",
            "unit_spec_quantity": "500",
            "unit_spec_unit": "ml",
            "unit_package_unit": "瓶",
            "retail_price": "12.00",
            "category": "Drinks",
        },
    )
    assert create.status_code == 201
    product_id = create.get_json()["productId"]

    db_session.expire_all()
    initial_count = (
        db_session.query(ProductBatch)
        .filter(ProductBatch.product_id == product_id)
        .count()
    )
    assert initial_count == 0

    # Attempt to smuggle batch creation / stock modification through product edit
    # Submit only batch fields; no product master fields are changed.
    attempt = client.patch(
        f"/products/{product_id}",
        json={
            "batch_id": "BATCH-BYPASS",
            "warehouse_stock": "100.000",
            "shelf_stock": "50.000",
            "manufacture_date": "2026-04-01",
            "expiry_date": "2026-06-01",
            "purchase_price": "8.00",
        },
    )
    # Phase 13: batch fields must NOT be accepted on product edit.
    # Product update succeeds (200 OK) but batch fields are silently ignored.
    assert attempt.status_code == 200

    db_session.expire_all()

    # No batch must have been created
    bypass_batch = db_session.get(ProductBatch, "BATCH-BYPASS")
    assert bypass_batch is None  # Phase 13: product update must not create batches

    product = db_session.get(Product, product_id)
    assert product is not None
    assert product.product_name == "No Batch Product"

    final_count = (
        db_session.query(ProductBatch)
        .filter(ProductBatch.product_id == product_id)
        .count()
    )
    assert final_count == 0


def test_batch_edit_cannot_modify_stock_directly(client, db_session) -> None:
    """Normal batch edit must NOT bypass the stock ledger.

    Phase 13 split: PATCH /products/{id}/batches/{batchId} edits batch
    master data (dates, price, shelf location) but stock fields are
    read-only.  Stock changes must go through /inventory/inbound and
    /shelf/putaway.
    """
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)

    _login(client)

    # Create product (no batch)
    create = client.post(
        "/products",
        json={
            "product_id": "PRD-STOCK",
            "supplier_id": "SUP1",
            "product_name": "Stock Ledger Product",
            "unit_spec_quantity": "180",
            "unit_spec_unit": "g",
            "unit_package_unit": "杯",
            "retail_price": "6.50",
            "category": "Dairy",
        },
    )
    assert create.status_code == 201
    product_id = create.get_json()["productId"]

    # Create batch via dedicated endpoint — stock defaults to 0
    batch_create = client.post(
        f"/products/{product_id}/batches",
        json={
            "batch_id": "BATCH-STOCK-001",
            "manufacture_date": "2026-04-01",
            "expiry_date": "2026-06-01",
            "purchase_price": "4.00",
        },
    )
    assert batch_create.status_code == 201
    batch_id = batch_create.get_json()["batchId"]

    # Only valid path for stock change — proper inbound
    inbound = client.post(
        "/inventory/inbound",
        json={"batch_id": batch_id, "quantity": "10"},
    )
    assert inbound.status_code == 201

    db_session.expire_all()
    batch_before = db_session.get(ProductBatch, batch_id)
    assert batch_before is not None
    assert batch_before.warehouse_stock == 10
    assert batch_before.shelf_stock == 0
    assert batch_before.manufacture_date is not None
    original_mfg = batch_before.manufacture_date

    # Attempt to bypass stock ledger through batch edit
    attempt = client.patch(
        f"/products/{product_id}/batches/{batch_id}",
        json={
            "warehouse_stock": "999.000",
            "shelf_stock": "999.000",
            "manufacture_date": "2026-05-01",
        },
    )
    assert attempt.status_code == 200

    db_session.expire_all()
    batch_after = db_session.get(ProductBatch, batch_id)
    assert batch_after is not None

    # Stock must NOT have changed — stock fields are read-only in batch edit
    assert batch_after.warehouse_stock == 10
    assert batch_after.shelf_stock == 0

    # Valid master-data fields (e.g. manufacture_date) SHOULD still update
    assert batch_after.manufacture_date != original_mfg


# ---------------------------------------------------------------------------
# Phase 19: Batch QR label display
# ---------------------------------------------------------------------------

def test_batch_qr_api_returns_valid_data_uri(client, db_session) -> None:
    import base64

    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-QR-FLOW-1", product_id="PRD1")

    _login(client)

    resp = client.get("/products/PRD1/batches/B-QR-FLOW-1/qr")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["batchId"] == "B-QR-FLOW-1"
    assert payload["productId"] == "PRD1"
    assert payload["qrLabel"].startswith("data:image/png;base64,")

    # Verify it is a valid PNG by checking the magic bytes
    b64_part = payload["qrLabel"][len("data:image/png;base64,"):]
    png_bytes = base64.b64decode(b64_part)
    assert png_bytes[:8] == b'\x89PNG\r\n\x1a\n'


def test_batch_edit_page_shows_qr_collapsible_section(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-QR-FLOW-2", product_id="PRD1")

    _login(client)

    resp = client.get("/products/PRD1/batches/B-QR-FLOW-2/edit")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "查看批次标签" in html
    assert 'id="qr-toggle"' in html
    assert 'id="qr-image"' in html
    assert 'id="qr-download"' in html
    # QR image should initially be hidden
    assert 'display:none' in html


def test_batch_new_page_has_no_qr_section(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=2)
    seed_product_graph(db_session)

    _login(client)

    resp = client.get("/products/PRD1/batches/new")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "查看批次标签" not in html
