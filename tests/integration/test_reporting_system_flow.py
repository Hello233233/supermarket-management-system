from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from app.models import Order, OrderDetail, Product
from app.models.enums import StaffRole
from app.utils.maintenance import enter_maintenance_mode, exit_maintenance_mode
from tests.conftest import seed_batch, seed_member, seed_product_graph, seed_staff


def _login(client, account: str) -> None:
    response = client.post("/login", json={"account": account, "password": "password123"})
    assert response.status_code == 200


def test_alert_phase23_product_aggregation_export_and_help(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    supplier, _product = seed_product_graph(db_session)
    db_session.add(
        Product(
            product_id="PRD2",
            supplier_id=supplier.supplier_id,
            product_name="Cheese",
            unit="块",
            retail_price=Decimal("18.00"),
            product_status=0,
            category="Dairy",
        )
    )
    db_session.commit()
    seed_batch(
        db_session,
        batch_id="B-PH23-EXPIRED",
        product_id="PRD1",
        warehouse_stock="2",
        shelf_stock="3",
        expiry_offset_days=-1,
        shelf_location="A-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-PH23-NEAR",
        product_id="PRD1",
        warehouse_stock="1",
        shelf_stock="2",
        expiry_offset_days=2,
        shelf_location="A-01-02",
    )
    seed_batch(
        db_session,
        batch_id="B-PH23-OK",
        product_id="PRD1",
        warehouse_stock="4",
        shelf_stock="5",
        expiry_offset_days=30,
        shelf_location="A-01-03",
    )
    seed_batch(
        db_session,
        batch_id="B-PH23-LOW-A",
        product_id="PRD2",
        warehouse_stock="3",
        shelf_stock="1",
        expiry_offset_days=30,
        shelf_location="D-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-PH23-LOW-B",
        product_id="PRD2",
        warehouse_stock="4",
        shelf_stock="1",
        expiry_offset_days=35,
        shelf_location="D-01-02",
    )

    _login(client, "warehouse")

    alerts_response = client.get("/alerts", headers={"Accept": "application/json"})
    alerts_payload = alerts_response.get_json()
    assert alerts_response.status_code == 200
    alerts_by_product = {item["productId"]: item for item in alerts_payload["alerts"]}
    risk_alert = alerts_by_product["PRD1"]
    low_alert = alerts_by_product["PRD2"]
    assert risk_alert["warehouseStockTotal"] == "7"
    assert risk_alert["shelfStockTotal"] == "10"
    assert risk_alert["totalStock"] == "17"
    assert risk_alert["expiryRiskCount"] == 2
    assert [item["batchId"] for item in risk_alert["expiryRiskBatches"]] == [
        "B-PH23-EXPIRED",
        "B-PH23-NEAR",
    ]
    assert low_alert["category"] == "low_stock"
    assert low_alert["expiryRiskBatches"] == []

    alerts_page = client.get("/alerts")
    alerts_html = alerts_page.get_data(as_text=True)
    assert alerts_page.status_code == 200
    assert "B-PH23-LOW-A" not in alerts_html
    assert "/inventory/scrap?batch_id=B-PH23-LOW-A" not in alerts_html
    assert "/shelf/B-PH23-LOW-A/edit" not in alerts_html
    assert "/inventory/scrap?batch_id=B-PH23-EXPIRED" in alerts_html
    assert "/shelf/B-PH23-NEAR/edit" in alerts_html
    assert 'action="/inventory/scrap"' not in alerts_html

    export_response = client.get("/alerts/export")
    assert export_response.status_code == 200
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    summary_rows = list(workbook["商品预警汇总"].iter_rows(values_only=True))
    exported_product_ids = {row[0] for row in summary_rows[1:]}
    assert exported_product_ids == {"PRD1", "PRD2"}
    detail_rows = list(workbook["到期批次明细"].iter_rows(values_only=True))
    assert [row[2] for row in detail_rows[1:]] == ["B-PH23-EXPIRED", "B-PH23-NEAR"]

    help_response = client.get("/api/help/reports.alerts")
    help_payload = help_response.get_json()
    assert help_response.status_code == 200
    assert "导出" in help_payload["content"]
    assert "不提供预警导出按钮" not in help_payload["content"]

    traceability_response = client.get(
        "/traceability/B-PH23-EXPIRED",
        headers={"Accept": "application/json"},
    )
    assert traceability_response.status_code == 200
    assert traceability_response.get_json()["batchId"] == "B-PH23-EXPIRED"


def test_alert_phase23_5_combined_recommendations_stay_compact(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-PH235-EXPIRED",
        warehouse_stock="6",
        shelf_stock="1",
        expiry_offset_days=-1,
        shelf_location="E-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-PH235-NEAR",
        warehouse_stock="2",
        shelf_stock="1",
        expiry_offset_days=2,
        shelf_location="E-01-02",
    )

    _login(client, "warehouse")

    alerts_response = client.get("/alerts", headers={"Accept": "application/json"})
    alerts_payload = alerts_response.get_json()
    assert alerts_response.status_code == 200
    alert = alerts_payload["alerts"][0]
    assert {"expired", "near_expiry", "low_stock"} <= set(alert["categories"])
    assert {item["type"] for item in alert["recommendations"]} >= {
        "expired",
        "near_expiry",
        "low_stock",
    }
    assert alert["expiryRiskSummary"]["expiredWarehouseStock"] == "6"
    assert alert["expiryRiskSummary"]["expiredShelfStock"] == "1"
    assert alert["expiryRiskSummary"]["nearExpiryWarehouseStock"] == "2"
    assert alert["expiryRiskSummary"]["nearExpiryShelfStock"] == "1"

    alerts_page = client.get("/alerts")
    alerts_html = alerts_page.get_data(as_text=True)
    assert alerts_page.status_code == 200
    assert alerts_html.count("<th>") == 11
    assert 'data-alert-recommendation="expired"' in alerts_html
    assert 'data-alert-recommendation="near_expiry"' in alerts_html
    assert 'data-alert-recommendation="low_stock"' in alerts_html
    assert 'data-expiry-risk-row="expired"' in alerts_html
    assert 'data-expiry-risk-row="near_expiry"' in alerts_html
    assert "导出包含商品预警汇总和到期批次明细两个工作表" in alerts_html
    assert 'data-alert-export-help-wrapper' in alerts_html
    assert 'data-alert-export-help' in alerts_html
    assert 'aria-describedby="alert-export-help-text"' in alerts_html
    assert 'aria-expanded="false"' in alerts_html
    assert 'aria-label="说明预警页面和 Excel 导出的字段边界"' in alerts_html
    assert 'id="alert-export-help-text"' in alerts_html
    assert 'role="tooltip"' in alerts_html
    assert "alert-export-help-tooltip" in alerts_html
    assert "alert-export-help-wrapper--open" in alerts_html

    export_response = client.get("/alerts/export")
    assert export_response.status_code == 200
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    summary_rows = list(workbook["商品预警汇总"].iter_rows(values_only=True))
    assert summary_rows[0][12:16] == (
        "临期仓库数量",
        "临期货架数量",
        "过期仓库数量",
        "过期货架数量",
    )
    assert summary_rows[1][12:16] == ("2", "1", "6", "1")


def test_reporting_system_flow_covers_alerts_traceability_exports_and_help(
    app,
    client,
    db_session,
    monkeypatch,
    tmp_path,
) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_member(db_session, member_id="M200", member_phone="13988887777", points="5.00")
    seed_batch(db_session, batch_id="B-TRACE", expiry_offset_days=15)
    seed_batch(
        db_session,
        batch_id="B-HOLD",
        warehouse_stock="1.000",
        expiry_offset_days=1,
    )
    seed_batch(
        db_session,
        batch_id="B-LOW",
        shelf_stock="1.000",
        expiry_offset_days=2,
        shelf_location="B-02-01",
    )
    seed_batch(
        db_session,
        batch_id="B-OLD",
        shelf_stock="3.000",
        expiry_offset_days=-1,
        shelf_location="C-03-01",
    )

    _login(client, "finance")
    now = datetime.now(UTC).replace(tzinfo=None)
    active_start = (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")
    active_end = (now + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    promotion_response = client.post(
        "/promotions",
        json={
            "strategy_id": "PROMO-TRACE",
            "strategy_name": "Traceable Discount",
            "discount_type": "discount",
            "discount_value": "10",
            "product_id": "PRD1",
            "start_time": active_start,
            "end_time": active_end,
            "status": 1,
        },
    )
    assert promotion_response.status_code == 201
    created_strategy_id = promotion_response.get_json()["strategyId"]
    active_promotions = client.get("/promotions/active")
    assert active_promotions.status_code == 200
    active_list = active_promotions.get_json()["promotions"]
    assert created_strategy_id in {
        promotion["strategyId"] for promotion in active_list
    }
    # Verify promotion JSON datetime has seconds precision (no microseconds)
    promo = next(p for p in active_list if p["strategyId"] == created_strategy_id)
    assert ".000" not in promo["startTime"], "promotion startTime must not leak microseconds"
    assert ".000" not in promo["endTime"], "promotion endTime must not leak microseconds"

    client.post("/logout")
    _login(client, "warehouse")

    inbound_response = client.post(
        "/inventory/inbound",
        json={"batch_id": "B-TRACE", "quantity": "12", "remark": "Morning receipt"},
    )
    inbound_payload = inbound_response.get_json()
    assert inbound_response.status_code == 201

    putaway_response = client.post(
        "/shelf/putaway",
        json={
            "batch_id": "B-TRACE",
            "quantity": "8",
            "shelf_area": "A",
            "shelf_number": "01",
            "shelf_level": "01",
        },
    )
    assert putaway_response.status_code == 200

    transfer_response = client.post(
        "/shelf/transfer",
        json={
            "batch_id": "B-TRACE",
            "shelf_area": "A",
            "shelf_number": "02",
            "shelf_level": "01",
        },
    )
    assert transfer_response.status_code == 200

    client.post("/logout")
    _login(client, "cashier")

    checkout_response = client.post(
        "/api/pos/checkout",
        json={
            "member_id": "M200",
            "items": [{"batch_id": "B-TRACE", "quantity": "2"}],
        },
    )
    checkout_payload = checkout_response.get_json()
    assert checkout_response.status_code == 201
    assert checkout_payload["appliedPromotions"][0]["strategyId"] == created_strategy_id
    order_id = checkout_payload["orderId"]

    void_request = client.post(
        f"/sales/{order_id}/void-request",
        json={"reason": "Customer cancelled"},
    )
    assert void_request.status_code == 200

    client.post("/logout")
    _login(client, "admin")

    approve_void = client.post(
        f"/sales/{order_id}/void-approve",
        json={"reason": "Approved after reconciliation"},
    )
    assert approve_void.status_code == 200

    remove_to_warehouse = client.post(
        "/shelf/remove",
        json={
            "batch_id": "B-TRACE",
            "quantity": "3",
            "target_status": "warehouse",
            "reason": "Pause front-shelf sales",
        },
    )
    assert remove_to_warehouse.status_code == 200
    assert remove_to_warehouse.get_json()["targetStatus"] == "returned_to_warehouse"

    hold_unavailable = client.post(
        "/shelf/remove",
        json={
            "batch_id": "B-TRACE",
            "quantity": "2",
            "target_status": "unavailable",
            "reason": "Quality inspection",
        },
    )
    assert hold_unavailable.status_code == 200
    assert hold_unavailable.get_json()["targetStatus"] == "held_unavailable"

    scrap_response = client.post(
        "/inventory/scrap",
        json={
            "batch_id": "B-TRACE",
            "quantity": "1",
            "location": "shelf",
            "reason": "Damaged after inspection",
        },
    )
    assert scrap_response.status_code == 200

    second_inbound = client.post(
        "/inventory/inbound",
        json={"batch_id": "B-TRACE", "quantity": "1", "remark": "Adjustment receipt"},
    )
    assert second_inbound.status_code == 201
    second_inbound_payload = second_inbound.get_json()
    inbound_revert = client.post(
        f"/inventory/inbound/{second_inbound_payload['recordId']}/revert",
        json={"reason": "Duplicate adjustment"},
    )
    assert inbound_revert.status_code == 200

    hold_putaway = client.post(
        "/shelf/putaway",
        json={
            "batch_id": "B-HOLD",
            "quantity": "1",
            "shelf_area": "H",
            "shelf_number": "01",
            "shelf_level": "01",
        },
    )
    assert hold_putaway.status_code == 200
    held_batch_remove = client.post(
        "/shelf/remove",
        json={
            "batch_id": "B-HOLD",
            "quantity": "1",
            "target_status": "unavailable",
            "reason": "Quality hold",
        },
    )
    assert held_batch_remove.status_code == 200

    alerts_response = client.get("/alerts", headers={"Accept": "application/json"})
    alerts_payload = alerts_response.get_json()
    assert alerts_response.status_code == 200
    alert = alerts_payload["alerts"][0]
    assert alert["productId"] == "PRD1"
    assert alert["category"] == "held_unavailable"
    assert {"held_unavailable", "expired", "near_expiry"} <= set(alert["categories"])
    assert "low_stock" not in alert["categories"]
    assert [item["batchId"] for item in alert["expiryRiskBatches"]] == [
        "B-OLD",
        "B-HOLD",
        "B-LOW",
    ]

    traceability_response = client.get(
        "/traceability/B-TRACE",
        headers={"Accept": "application/json"},
    )
    traceability_payload = traceability_response.get_json()
    assert traceability_response.status_code == 200
    lifecycle_actions = {
        item["lifecycleAction"] for item in traceability_payload["activities"]
    }
    assert {
        "inbound",
        "inbound_revert",
        "putaway",
        "transfer",
        "shelf_remove_to_warehouse",
        "shelf_remove_hold_unavailable",
        "scrap",
        "sale",
        "void_rollback",
    } <= lifecycle_actions
    held_activity = next(
        item
        for item in traceability_payload["activities"]
        if item["lifecycleAction"] == "shelf_remove_hold_unavailable"
    )
    assert held_activity["targetStatus"] == "held_unavailable"

    # Verify traceability timestamps use audit display (2dp) or display (seconds) precision
    for item in traceability_payload["activities"]:
        assert item["timestamp"] is not None, "each activity must have a timestamp"
        # timestamp uses format_audit_display (2dp) — must not contain 6dp
        assert ".000000" not in item["timestamp"], (
            "activity timestamp must not leak full microsecond precision"
        )
    assert "orders" not in traceability_payload, (
        "orders key must be removed from traceability response"
    )
    assert traceability_payload["totalPages"] >= 1
    assert traceability_payload["hasPrevious"] is False  # page 1
    assert traceability_payload["hasNext"] is False  # B-TRACE fits on a single page
    assert traceability_payload["filters"]["page"] == 1
    assert traceability_payload["filters"]["pageSize"] == 20

    traceability_page = client.get("/traceability/B-TRACE")
    traceability_html = traceability_page.get_data(as_text=True)
    assert traceability_page.status_code == 200
    for label in (
        "入库",
        "入库回退",
        "上架",
        "货架转移",
        "下架转回仓库",
        "下架暂存不可售",
        "报废",
        "销售",
        "作废回滚",
    ):
        assert label in traceability_html
    assert "held_unavailable" in traceability_html
    assert "元数据" in traceability_html

    client.post("/logout")
    _login(client, "finance")

    sales_report = client.get("/reports/sales", headers={"Accept": "application/json"})
    sales_payload = sales_report.get_json()
    assert sales_report.status_code == 200
    assert sales_payload["summary"]["voidedOrders"] == 1
    assert sales_payload["summary"]["netSales"] == "0.00"
    assert sales_payload["orders"][0]["orderId"] == order_id
    assert sales_payload["orders"][0]["countedInSales"] is False

    inventory_report = client.get("/reports/inventory", headers={"Accept": "application/json"})
    inventory_payload = inventory_report.get_json()
    assert inventory_report.status_code == 200
    reported_batch_ids = {item["batchId"] for item in inventory_payload["batches"]}
    assert {"B-TRACE", "B-HOLD", "B-LOW", "B-OLD"} <= reported_batch_ids

    filtered_inventory = client.get(
        "/reports/inventory",
        query_string={"batch_id": "B-TRACE", "page": "1"},
        headers={"Accept": "application/json"},
    )
    filtered_payload = filtered_inventory.get_json()
    assert filtered_inventory.status_code == 200
    assert filtered_payload["filters"]["batchId"] == "B-TRACE"
    assert filtered_payload["filters"]["page"] == 1
    assert filtered_payload["total"] == 1
    assert filtered_payload["totalPages"] == 1
    assert filtered_payload["batches"][0]["batchId"] == "B-TRACE"

    export_response = client.get("/reports/export", query_string={"report": "sales"})
    assert export_response.status_code == 200
    assert (
        export_response.headers["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert len(export_response.data) > 100

    inventory_export = client.get(
        "/reports/export",
        query_string={"report": "inventory", "batch_id": "B-TRACE"},
    )
    assert inventory_export.status_code == 200
    assert (
        inventory_export.headers["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert len(inventory_export.data) > 100

    help_as_finance = client.get("/api/help/reports")
    assert help_as_finance.status_code == 200
    finance_payload = help_as_finance.get_json()
    assert finance_payload["role"] == "finance"

    client.post("/logout")
    _login(client, "warehouse")
    warehouse_inventory_page = client.get(
        "/reports/inventory",
        query_string={"batch_id": "B-TRACE"},
    )
    warehouse_inventory_html = warehouse_inventory_page.get_data(as_text=True)
    assert warehouse_inventory_page.status_code == 200
    assert 'id="batch_id" name="batch_id"' in warehouse_inventory_html
    assert "B-TRACE" in warehouse_inventory_html
    assert "导出 Excel" not in warehouse_inventory_html

    help_as_warehouse = client.get("/api/help/reports")
    warehouse_payload = help_as_warehouse.get_json()
    assert help_as_warehouse.status_code == 200
    assert warehouse_payload["role"] == "warehouse"

    client.post("/logout")
    _login(client, "admin")
    app.config["EXPORT_DIR"] = str(tmp_path / "sql-backups")

    def fake_execute_backup(self, *, backup_path, expected_database):
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_bytes(b"mock-sql-server-backup")
        return "supermarket"

    def fake_verify_backup(self, *, backup_path, expected_database):
        assert backup_path.exists()

    def fake_execute_restore(self, *, backup_path, expected_database):
        assert str(backup_path).endswith(".bak")
        return {
            "database": expected_database,
            "backupDatabase": expected_database,
            "fileCount": 2,
            "moveCount": 2,
            "verificationMethod": "mocked restore",
        }

    monkeypatch.setattr(
        "app.services.system_service.SystemService._execute_sql_server_backup",
        fake_execute_backup,
    )
    monkeypatch.setattr(
        "app.services.system_service.SystemService._verify_sql_server_backup",
        fake_verify_backup,
    )
    monkeypatch.setattr(
        "app.services.system_service.SystemService._execute_sql_server_restore",
        fake_execute_restore,
    )
    monkeypatch.setattr(
        "app.services.system_service.SystemService._close_application_database_connections",
        lambda self: None,
    )

    backup_response = client.post("/system/backup", json={"reason": "US4 verification"})
    backup_payload = backup_response.get_json()
    assert backup_response.status_code == 201

    restore_response = client.post(
        "/system/restore",
        json={
            "backup_path": backup_payload["backupPath"],
            "reason": "Recovery rehearsal",
            "acknowledge_restore": True,
            "confirmation": "supermarket",
        },
    )
    assert restore_response.status_code == 200

    logs_response = client.get(
        "/system/logs",
        query_string={"operation_type": "system.restore"},
        headers={"Accept": "application/json"},
    )
    logs_payload = logs_response.get_json()
    assert logs_response.status_code == 200
    assert logs_payload["logs"][0]["operationType"] == "system.restore"
    assert logs_payload["logs"][0]["metadata"]["backup_path"] == backup_payload["backupPath"]
    assert inbound_payload["recordId"].startswith("INB-")


def test_database_restore_maintenance_mode_blocks_business_requests(
    app,
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)

    _login(client, "admin")
    with app.app_context():
        enter_maintenance_mode(
            reason="Recovery rehearsal",
            actor_id="A001",
            stage="restore",
            message="正在执行 SQL Server .bak 恢复。",
        )

    try:
        checkout = client.post("/api/pos/checkout", json={"items": []})
        assert checkout.status_code == 503
        assert checkout.get_json()["maintenance"]["enabled"] is True

        inbound = client.post(
            "/inventory/inbound",
            json={"batch_id": "B001", "quantity": "1"},
        )
        assert inbound.status_code == 503

        approve_void = client.post(
            "/sales/ORD-MISSING/void-approve",
            json={"reason": "Maintenance should block this first"},
        )
        assert approve_void.status_code == 503

        export_response = client.get(
            "/reports/export",
            query_string={"report": "sales"},
            headers={"Accept": "application/json"},
        )
        assert export_response.status_code == 503

        logs_response = client.get("/system/logs", headers={"Accept": "application/json"})
        assert logs_response.status_code == 200

        maintenance_page = client.get("/system/database-maintenance")
        maintenance_html = maintenance_page.get_data(as_text=True)
        assert maintenance_page.status_code == 200
        assert "维护模式状态" in maintenance_html
        assert "正在执行 SQL Server .bak 恢复。" in maintenance_html
        assert 'data-restore-form' in maintenance_html

        client.post("/logout")
        login_response = client.post(
            "/login",
            json={"account": "cashier", "password": "password123"},
        )
        assert login_response.status_code == 503
    finally:
        with app.app_context():
            exit_maintenance_mode(stage="idle", message="测试结束。")


def test_sales_report_and_export_apply_half_open_end_date_boundary(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="F240", account="finance240", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-T240", shelf_stock="5", expiry_offset_days=30)

    report_day = (datetime.now(UTC).date() - timedelta(days=1))
    included_time = datetime.combine(report_day, datetime.max.time()).replace(microsecond=0)
    excluded_boundary = included_time + timedelta(seconds=1)
    excluded_microsecond = excluded_boundary + timedelta(microseconds=1)

    orders = [
        Order(
            order_id="ORD-T240-INCLUDED",
            staff_id="F240",
            member_id=None,
            total_amount=Decimal("12.50"),
            actual_amount=Decimal("12.50"),
            transaction_time=included_time,
            order_status=0,
        ),
        Order(
            order_id="ORD-T240-EXCLUDED-BOUNDARY",
            staff_id="F240",
            member_id=None,
            total_amount=Decimal("12.50"),
            actual_amount=Decimal("12.50"),
            transaction_time=excluded_boundary,
            order_status=0,
        ),
        Order(
            order_id="ORD-T240-EXCLUDED-MICRO",
            staff_id="F240",
            member_id=None,
            total_amount=Decimal("12.50"),
            actual_amount=Decimal("12.50"),
            transaction_time=excluded_microsecond,
            order_status=0,
        ),
    ]
    db_session.add_all(orders)
    db_session.flush()
    db_session.add_all(
        [
            OrderDetail(
                order_id=order.order_id,
                batch_id="B-T240",
                quantity=1,
                sales_price=Decimal("12.50"),
            )
            for order in orders
        ]
    )
    db_session.commit()

    _login(client, "finance240")
    query = {"start": report_day.isoformat(), "end": report_day.isoformat()}

    report_response = client.get(
        "/reports/sales",
        query_string=query,
        headers={"Accept": "application/json"},
    )
    assert report_response.status_code == 200
    report_payload = report_response.get_json()
    assert report_payload["summary"]["orderCount"] == 1
    assert [order["orderId"] for order in report_payload["orders"]] == ["ORD-T240-INCLUDED"]

    export_response = client.get(
        "/reports/export",
        query_string={"report": "sales", **query},
    )
    assert export_response.status_code == 200
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    detail_rows = list(workbook["明细"].iter_rows(values_only=True))
    exported_order_ids = [row[0] for row in detail_rows[1:]]
    assert exported_order_ids == ["ORD-T240-INCLUDED"]
