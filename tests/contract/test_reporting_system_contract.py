from __future__ import annotations

import json
from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from app.models import OrderDetail, SystemLog
from app.models.enums import StaffRole
from tests.conftest import seed_batch, seed_order, seed_product_graph, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


def test_inventory_report_page_exposes_filters_pagination_and_export(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    for index in range(1, 23):
        seed_batch(
            db_session,
            batch_id=f"B-PAGE-{index:02d}",
            warehouse_stock="1.000",
            shelf_stock="1.000",
            expiry_offset_days=30,
            shelf_location="R-01",
        )

    _login(client, account="finance")
    response = client.get(
        "/reports/inventory",
        query_string={
            "product_id": "PRD1",
            "supplier_id": "SUP1",
            "expiring_before": "2099-01-01",
            "page": "2",
        },
    )
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'id="product_id" name="product_id"' in html
    assert 'id="supplier_id" name="supplier_id"' in html
    assert 'id="batch_id" name="batch_id"' in html
    assert 'id="expiring_before"' in html
    assert "PRD1 - Milk" in html
    assert "SUP1 - Fresh Foods" in html
    assert "第 2 / 2 页" in html
    assert "B-PAGE-21" in html
    assert "B-PAGE-01" not in html
    assert "导出 Excel" in html
    assert "/reports/export" in html
    assert "report=inventory" in html
    assert "product_id=PRD1" in html
    assert "supplier_id=SUP1" in html
    assert "expiring_before=2099-01-01" in html

    json_response = client.get(
        "/reports/inventory",
        query_string={
            "product_id": "PRD1",
            "supplier_id": "SUP1",
            "expiring_before": "2099-01-01",
            "page": "2",
        },
        headers={"Accept": "application/json"},
    )
    json_payload = json_response.get_json()
    assert json_response.status_code == 200
    assert json_payload["filters"]["page"] == 2
    assert json_payload["total"] == 22
    assert json_payload["totalPages"] == 2
    assert json_payload["hasPrevious"] is True
    assert json_payload["hasNext"] is False
    assert json_payload["batches"][0]["batchId"] == "B-PAGE-21"

    export_response = client.get(
        "/reports/export",
        query_string={
            "report": "inventory",
            "product_id": "PRD1",
            "supplier_id": "SUP1",
            "expiring_before": "2099-01-01",
        },
    )
    assert export_response.status_code == 200
    assert (
        export_response.headers["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "attachment" in export_response.headers["Content-Disposition"]
    assert "inventory-report-" in export_response.headers["Content-Disposition"]

    client.post("/logout")
    _login(client, account="warehouse")
    warehouse_page = client.get(
        "/reports/inventory",
        query_string={
            "product_id": "PRD1",
            "supplier_id": "SUP1",
            "expiring_before": "2099-01-01",
        },
    )
    warehouse_html = warehouse_page.get_data(as_text=True)
    assert warehouse_page.status_code == 200
    assert 'id="product_id" name="product_id"' in warehouse_html
    assert "B-PAGE-01" in warehouse_html
    assert "导出 Excel" not in warehouse_html
    assert "/reports/export" not in warehouse_html


def test_sales_report_page_exposes_query_and_downloads_without_server_export_dir(
    app,
    client,
    db_session,
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.chdir(tmp_path)
    app.config["EXPORT_DIR"] = "relative-exports"
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-SALES",
        warehouse_stock="0.000",
        shelf_stock="2.000",
        expiry_offset_days=30,
        shelf_location="S-01",
    )
    order = seed_order(
        db_session,
        order_id="ORD-SALES",
        staff_id="F001",
        member_id=None,
    )
    db_session.add(
        OrderDetail(
            order_id=order.order_id,
            batch_id="B-SALES",
            quantity=Decimal("1.000"),
            sales_price=Decimal("12.50"),
        )
    )
    db_session.commit()

    _login(client, account="finance")
    query = {
        "status": "0",
        "staff_id": "F001",
        "product_id": "PRD1",
        "supplier_id": "SUP1",
        "batch_id": "B-SALES",
        "start": order.transaction_time.date().isoformat(),
        "end": order.transaction_time.date().isoformat(),
    }
    response = client.get("/reports/sales", query_string=query)
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'id="start" name="start"' in html
    assert 'id="end" name="end"' in html
    assert 'id="status" name="status"' in html
    assert 'id="staff_id" name="staff_id"' in html
    assert 'id="product_id" name="product_id"' in html
    assert 'id="supplier_id" name="supplier_id"' in html
    assert 'id="batch_id" name="batch_id"' in html
    assert "ORD-SALES" in html
    assert "导出 Excel" in html
    assert "/reports/export" in html
    assert "report=sales" in html
    assert "staff_id=F001" in html
    assert "product_id=PRD1" in html
    assert "supplier_id=SUP1" in html
    assert "batch_id=B-SALES" in html

    export_response = client.get("/reports/export", query_string={"report": "sales", **query})
    assert export_response.status_code == 200
    assert (
        export_response.headers["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "attachment" in export_response.headers["Content-Disposition"]
    assert "sales-report-" in export_response.headers["Content-Disposition"]
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    rows = list(workbook["明细"].iter_rows(values_only=True))
    assert rows[0] == ("订单号", "交易时间", "员工", "状态", "原始金额", "实收金额", "是否计入销售")
    assert rows[1][0] == "ORD-SALES"
    assert not (tmp_path / "relative-exports").exists()


def test_system_log_page_filters_and_export_contract(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    operation_time = datetime(2026, 4, 23, 10, 30, 0)
    db_session.add_all(
        [
            SystemLog(
                staff_id="F001",
                operation_type="system.restore",
                operation_description=json.dumps(
                    {
                        "message": "已登记恢复演练。",
                        "metadata": {"backup_path": "C:/backups/demo.bak", "stage": "done"},
                    },
                    ensure_ascii=False,
                ),
                operation_time=operation_time,
            ),
            SystemLog(
                staff_id="A001",
                operation_type="stock.inbound",
                operation_description=json.dumps(
                    {"message": "登记入库。", "metadata": {"batch_id": "B-OTHER"}},
                    ensure_ascii=False,
                ),
                operation_time=operation_time - timedelta(days=2),
            ),
        ]
    )
    db_session.commit()

    _login(client, account="finance")
    query = {
        "start": "2026-04-23",
        "end": "2026-04-23",
        "staff_id": "F001",
        "operation_type": "system.restore",
    }
    response = client.get("/system/logs", query_string=query)
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'id="start" name="start"' in html
    assert 'id="end" name="end"' in html
    assert 'id="staff_id" name="staff_id"' in html
    assert 'id="operation_type" name="operation_type"' in html
    assert 'value="2026-04-23"' in html
    assert 'value="F001"' in html
    assert 'value="system.restore" selected' in html
    assert "导出日志" in html
    assert "/system/logs/export" in html
    assert "start=2026-04-23" in html
    assert "end=2026-04-23" in html
    assert "staff_id=F001" in html
    assert "operation_type=system.restore" in html
    assert "已登记恢复演练。" in html
    assert "登记入库。" not in html

    export_response = client.get("/system/logs/export", query_string=query)
    assert export_response.status_code == 200
    assert (
        export_response.headers["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "attachment" in export_response.headers["Content-Disposition"]
    assert "system-logs-" in export_response.headers["Content-Disposition"]
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    rows = list(workbook.active.iter_rows(values_only=True))
    assert rows[0] == ("操作时间", "操作人", "操作类型", "操作类型名称", "内容", "结构化元数据")
    assert rows[1][1] == "F001"
    assert rows[1][2] == "system.restore"
    assert rows[1][4] == "已登记恢复演练。"
    assert "backup_path" in rows[1][5]
    assert all(row[1] != "A001" for row in rows[1:])

    client.post("/logout")
    _login(client, account="cashier")
    assert client.get("/system/logs/export", query_string=query).status_code == 403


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
