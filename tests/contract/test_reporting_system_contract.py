from __future__ import annotations

from app.models.enums import StaffRole
from tests.conftest import seed_batch, seed_product_graph, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


def test_reporting_system_endpoints_enforce_roles_and_contracts(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-RPT",
        warehouse_stock="4.000",
        shelf_stock="2.000",
        expiry_offset_days=2,
        shelf_location="A-01",
    )

    _login(client, account="finance")

    page = client.get("/promotions")
    assert page.status_code == 200

    create_response = client.post(
        "/promotions",
        json={
            "strategy_id": "PROMO-001",
            "strategy_name": "Milk Discount",
            "discount_type": "discount",
            "discount_value": "0.15",
            "product_id": "PRD1",
            "start_time": "2026-04-01T09:00:00",
            "end_time": "2026-04-30T21:00:00",
            "status": 1,
        },
    )
    create_payload = create_response.get_json()
    assert create_response.status_code == 201
    assert create_payload["strategyId"] == "PROMO-001"
    assert create_payload["status"] == "created"

    update_response = client.patch(
        "/promotions/PROMO-001",
        json={
            "strategy_name": "Milk Discount Updated",
            "discount_value": "0.20",
        },
    )
    update_payload = update_response.get_json()
    assert update_response.status_code == 200
    assert update_payload["strategyId"] == "PROMO-001"
    assert update_payload["status"] == "updated"

    active_response = client.get("/promotions/active")
    active_payload = active_response.get_json()
    assert active_response.status_code == 200
    assert active_payload["promotions"][0]["strategyId"] == "PROMO-001"

    sales_report = client.get("/reports/sales", headers={"Accept": "application/json"})
    sales_payload = sales_report.get_json()
    assert sales_report.status_code == 200
    assert "summary" in sales_payload
    assert "orders" in sales_payload

    inventory_report = client.get("/reports/inventory", headers={"Accept": "application/json"})
    inventory_payload = inventory_report.get_json()
    assert inventory_report.status_code == 200
    assert inventory_payload["batches"][0]["batchId"] == "B-RPT"

    logs_response = client.get("/system/logs", headers={"Accept": "application/json"})
    logs_payload = logs_response.get_json()
    assert logs_response.status_code == 200
    assert "logs" in logs_payload

    help_response = client.get("/api/help/reports")
    help_payload = help_response.get_json()
    assert help_response.status_code == 200
    assert help_payload["moduleName"] == "reports"
    assert "roleGuidance" in help_payload
    assert "panelHtml" in help_payload

    client.post("/logout")
    _login(client, account="cashier")

    active_as_cashier = client.get("/promotions/active")
    assert active_as_cashier.status_code == 200
    assert client.get("/promotions").status_code == 403
    assert client.get("/reports/sales", headers={"Accept": "application/json"}).status_code == 403
    assert client.get("/system/logs", headers={"Accept": "application/json"}).status_code == 403
    assert client.get("/api/help/reports").status_code == 200

    client.post("/logout")
    _login(client, account="warehouse")

    alerts_response = client.get("/alerts", headers={"Accept": "application/json"})
    alerts_payload = alerts_response.get_json()
    assert alerts_response.status_code == 200
    assert alerts_payload["alerts"][0]["batchId"] == "B-RPT"

    traceability_response = client.get(
        "/traceability/B-RPT",
        headers={"Accept": "application/json"},
    )
    traceability_payload = traceability_response.get_json()
    assert traceability_response.status_code == 200
    assert traceability_payload["batchId"] == "B-RPT"
    assert "activities" in traceability_payload

    inventory_as_warehouse = client.get(
        "/reports/inventory",
        headers={"Accept": "application/json"},
    )
    assert inventory_as_warehouse.status_code == 200
    assert client.get("/reports/sales", headers={"Accept": "application/json"}).status_code == 403
    assert client.get("/promotions/active").status_code == 403
    assert client.post("/system/backup", json={}).status_code == 403

    client.post("/logout")
    _login(client, account="admin")

    backup_response = client.post("/system/backup", json={"reason": "Nightly backup"})
    backup_payload = backup_response.get_json()
    assert backup_response.status_code == 201
    assert backup_payload["status"] == "created"
    assert backup_payload["backupPath"].endswith(".json")

    restore_response = client.post(
        "/system/restore",
        json={"backup_path": backup_payload["backupPath"], "reason": "Recovery drill"},
    )
    restore_payload = restore_response.get_json()
    assert restore_response.status_code == 200
    assert restore_payload["status"] == "restored"
    assert restore_payload["backupPath"] == backup_payload["backupPath"]
