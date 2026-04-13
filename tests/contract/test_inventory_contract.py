from __future__ import annotations

from decimal import Decimal

from app.models.enums import StaffRole
from app.models.product_batch import ProductBatch
from tests.conftest import seed_batch, seed_product_graph, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post(
        "/login",
        json={"account": account, "password": password},
    )
    assert response.status_code == 200


def test_suppliers_endpoint_enforces_roles_and_returns_shape(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)

    _login(client, account="finance")
    response = client.get("/suppliers", headers={"Accept": "application/json"})
    assert response.status_code == 200
    assert isinstance(response.get_json()["suppliers"], list)

    client.post("/logout")
    _login(client, account="cashier")
    forbidden = client.get("/suppliers", headers={"Accept": "application/json"})
    assert forbidden.status_code == 403

    client.post("/logout")
    _login(client, account="admin")
    created = client.post(
        "/suppliers",
        json={
            "supplier_id": "SUP2",
            "company_name": "North Farm",
            "contact_person": "Qin",
            "contact_phone": "021-55550000",
            "address": "Pudong",
        },
    )
    payload = created.get_json()
    assert created.status_code == 201
    assert payload["supplierId"] == "SUP2"
    assert payload["status"] == "created"


def test_products_endpoint_enforces_roles_and_returns_qr_label(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)

    _login(client, account="warehouse")
    created = client.post(
        "/products",
        json={
            "product_id": "PRD2",
            "supplier_id": "SUP1",
            "product_name": "Yogurt",
            "unit": "cup",
            "retail_price": "6.50",
            "category": "Dairy",
            "batch_id": "B-PROD2",
            "manufacture_date": "2026-04-01",
            "expiry_date": "2026-05-01",
            "purchase_price": "4.20",
        },
    )
    payload = created.get_json()
    assert created.status_code == 201
    assert payload["productId"] == "PRD2"
    assert payload["batchId"] == "B-PROD2"
    assert payload["qrLabel"].startswith("data:image/png;base64,")

    client.post("/logout")
    _login(client, account="cashier")
    forbidden = client.post(
        "/products",
        json={
            "product_id": "PRD3",
            "supplier_id": "SUP1",
            "product_name": "Juice",
            "unit": "bottle",
            "retail_price": "8.50",
            "category": "Drinks",
        },
    )
    assert forbidden.status_code == 403


def test_inventory_endpoints_enforce_roles_and_validate_payloads(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B001")

    _login(client, account="warehouse")

    inbound = client.post(
        "/inventory/inbound",
        json={"batch_id": "B001", "quantity": "10.000", "remark": "first inbound"},
    )
    inbound_payload = inbound.get_json()
    assert inbound.status_code == 201
    assert inbound_payload["recordId"].startswith("INB-")
    assert inbound_payload["batchId"] == "B001"
    assert Decimal(inbound_payload["warehouseStock"]) == Decimal("10.000")

    revert = client.post(f"/inventory/inbound/{inbound_payload['recordId']}/revert", json={})
    revert_payload = revert.get_json()
    assert revert.status_code == 200
    assert revert_payload["status"] == "reverted"
    assert Decimal(revert_payload["warehouseStock"]) == Decimal("0.000")

    reinbound = client.post(
        "/inventory/inbound",
        json={"batch_id": "B001", "quantity": "4.000"},
    )
    assert reinbound.status_code == 201

    putaway = client.post(
        "/shelf/putaway",
        json={"batch_id": "B001", "quantity": "4.000", "location": "A-01"},
    )
    assert putaway.status_code == 200
    assert putaway.get_json()["location"] == "A-01"

    transfer = client.post(
        "/shelf/transfer",
        json={"batch_id": "B001", "location": "A-02"},
    )
    assert transfer.status_code == 200
    assert transfer.get_json()["location"] == "A-02"

    scrap = client.post(
        "/inventory/scrap",
        json={
            "batch_id": "B001",
            "quantity": "1.000",
            "location": "shelf",
            "reason": "damaged",
        },
    )
    assert scrap.status_code == 200
    assert scrap.get_json()["status"] == "scrapped"

    remove = client.post(
        "/shelf/remove",
        json={
            "batch_id": "B001",
            "quantity": "3.000",
            "reason": "temporary off-shelf",
        },
    )
    assert remove.status_code == 200
    assert remove.get_json()["status"] == "removed"

    bad_scrap = client.post(
        "/inventory/scrap",
        json={"batch_id": "B001", "quantity": "1.000", "location": "truck"},
    )
    assert bad_scrap.status_code == 400

    client.post("/logout")
    _login(client, account="cashier")
    forbidden = client.post(
        "/inventory/inbound",
        json={"batch_id": "B001", "quantity": "1.000"},
    )
    assert forbidden.status_code == 403


def test_inbound_revert_rejects_repeated_reversal(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B010")

    _login(client, account="warehouse")
    inbound = client.post(
        "/inventory/inbound",
        json={"batch_id": "B010", "quantity": "5.000"},
    )
    record_id = inbound.get_json()["recordId"]

    first = client.post(f"/inventory/inbound/{record_id}/revert", json={})
    assert first.status_code == 200

    second = client.post(f"/inventory/inbound/{record_id}/revert", json={})
    assert second.status_code == 409

    db_session.expire_all()
    batch = db_session.get(ProductBatch, "B010")
    assert batch is not None
    assert batch.warehouse_stock == Decimal("0.000")
