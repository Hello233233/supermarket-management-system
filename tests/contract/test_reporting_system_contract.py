from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import event

from app.models import OrderDetail, Product, SystemLog
from app.models.enums import ProductStatus, StaffRole
from app.models.promotion import PromotionStrategy
from app.services.help_service import HelpService
from app.services.system_service import SystemService
from app.utils.db import get_engine
from app.utils.errors import DatabaseOperationError
from app.utils.maintenance import enter_maintenance_mode, exit_maintenance_mode
from tests.conftest import seed_batch, seed_order, seed_product_graph, seed_promotion, seed_staff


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
            shelf_location="R-01-01",
        )

    _login(client, account="finance")
    response = client.get(
        "/reports/inventory",
        query_string={
            "product_id": "PRD1",
            "supplier_id": "SUP1",
            "expiring_before": "2099/01/01",
            "state": "sellable",
            "page": "2",
        },
    )
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'id="product_id" name="product_id"' in html
    assert 'id="supplier_id" name="supplier_id"' in html
    assert 'id="batch_id"' in html
    assert 'name="batch_id"' in html
    assert 'id="expiring_before"' in html
    assert 'name="expiring_before"' in html
    assert 'name="state" value="sellable"' in html
    assert 'btn-success' in html
    assert "data-date-field" in html
    assert 'data-date-input' in html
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
    assert "state=sellable" in html

    json_response = client.get(
        "/reports/inventory",
        query_string={
            "product_id": "PRD1",
            "supplier_id": "SUP1",
            "expiring_before": "2099/01/01",
            "state": "sellable",
            "page": "2",
        },
        headers={"Accept": "application/json"},
    )
    json_payload = json_response.get_json()
    assert json_response.status_code == 200
    assert json_payload["filters"]["page"] == 2
    assert json_payload["filters"]["state"] == "sellable"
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
            "state": "sellable",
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
            "state": "sellable",
        },
    )
    warehouse_html = warehouse_page.get_data(as_text=True)
    assert warehouse_page.status_code == 200
    assert 'id="product_id" name="product_id"' in warehouse_html
    assert "B-PAGE-01" in warehouse_html
    assert "导出 Excel" not in warehouse_html
    assert "/reports/export" not in warehouse_html


def test_sql_server_backup_file_name_is_unique_within_same_second() -> None:
    generated_at = datetime(2026, 5, 19, 12, 30, 45, 123456)

    first_name = SystemService._build_backup_file_name("Supermarket.Main-01", generated_at)
    second_name = SystemService._build_backup_file_name("Supermarket.Main-01", generated_at)

    assert first_name != second_name
    for backup_name in (first_name, second_name):
        assert backup_name.startswith("Supermarket.Main-01-full-")
        assert backup_name.endswith(".bak")
        assert re.fullmatch(
            r"[A-Za-z0-9_.-]+-full-\d{14}(?:\d{1,6}|-[A-Za-z0-9]+)?\.bak",
            backup_name,
        )


def test_inventory_state_filter_matches_page_json_and_excel(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-EXPIRED",
        warehouse_stock="1.000",
        shelf_stock="2.000",
        expiry_offset_days=-1,
        shelf_location="R-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-SELLABLE",
        warehouse_stock="1.000",
        shelf_stock="2.000",
        expiry_offset_days=30,
        shelf_location="R-01-02",
    )
    seed_batch(
        db_session,
        batch_id="B-ZERO",
        warehouse_stock="1.000",
        shelf_stock="0.000",
        expiry_offset_days=30,
        shelf_location="R-01-03",
    )

    _login(client, account="finance")

    page = client.get("/reports/inventory", query_string={"state": "unsellable"})
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert 'value="unsellable"' in html
    assert 'btn-secondary' in html
    assert "B-EXPIRED" in html
    assert "B-ZERO" in html
    assert "B-SELLABLE" not in html
    assert "state=unsellable" in html

    json_response = client.get(
        "/reports/inventory",
        query_string={"state": "unsellable"},
        headers={"Accept": "application/json"},
    )
    json_payload = json_response.get_json()
    assert json_response.status_code == 200
    assert json_payload["filters"]["state"] == "unsellable"
    assert [batch["batchId"] for batch in json_payload["batches"]] == [
        "B-EXPIRED",
        "B-ZERO",
    ]
    assert {batch["sellableState"] for batch in json_payload["batches"]} == {"不可售"}

    export_response = client.get(
        "/reports/export",
        query_string={"report": "inventory", "state": "unsellable"},
    )
    assert export_response.status_code == 200
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    rows = list(workbook["明细"].iter_rows(values_only=True))
    assert rows[0] == ("批次号", "商品", "供应商", "仓库库存", "货架库存", "到期日期", "状态")
    assert [row[0] for row in rows[1:]] == ["B-EXPIRED", "B-ZERO"]
    assert {row[6] for row in rows[1:]} == {"不可售"}

    sellable_response = client.get(
        "/reports/inventory",
        query_string={"state": "sellable"},
        headers={"Accept": "application/json"},
    )
    sellable_payload = sellable_response.get_json()
    assert sellable_response.status_code == 200
    assert [batch["batchId"] for batch in sellable_payload["batches"]] == ["B-SELLABLE"]
    assert sellable_payload["batches"][0]["sellableState"] == "可售"


def test_alerts_page_aggregates_by_product_and_hides_ordinary_batch_actions(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-AGG-A",
        warehouse_stock="4",
        shelf_stock="1",
        expiry_offset_days=30,
        shelf_location="A-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-AGG-B",
        warehouse_stock="5",
        shelf_stock="1",
        expiry_offset_days=35,
        shelf_location="A-01-02",
    )

    _login(client, account="warehouse")

    json_response = client.get("/alerts", headers={"Accept": "application/json"})
    payload = json_response.get_json()
    assert json_response.status_code == 200
    assert payload["total"] == 1
    alert = payload["alerts"][0]
    assert "batchId" not in alert
    assert alert["productId"] == "PRD1"
    assert alert["productName"] == "Milk"
    assert alert["supplierName"] == "Fresh Foods"
    assert alert["warehouseStockTotal"] == "9"
    assert alert["shelfStockTotal"] == "2"
    assert alert["totalStock"] == "11"
    assert alert["threshold"] == "2"
    assert alert["category"] == "low_stock"
    assert alert["expiryRiskCount"] == 0
    assert alert["expiryRiskBatches"] == []

    html_response = client.get("/alerts")
    html = html_response.get_data(as_text=True)
    assert html_response.status_code == 200
    assert "PRD1" in html
    assert "Fresh Foods" in html
    assert "B-AGG-A" not in html
    assert "B-AGG-B" not in html
    assert "/inventory/scrap?batch_id=" not in html
    assert "/shelf/B-AGG-A/edit" not in html
    assert "/shelf/B-AGG-B/edit" not in html

    traceability = client.get("/traceability/B-AGG-A", headers={"Accept": "application/json"})
    assert traceability.status_code == 200
    assert traceability.get_json()["batchId"] == "B-AGG-A"


def test_traceability_exposes_active_and_archived_batch_status_labels(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    active_batch = seed_batch(
        db_session,
        batch_id="B-TRACE-ACTIVE",
        warehouse_stock="1",
        shelf_stock="1",
        expiry_offset_days=30,
    )
    archived_batch = seed_batch(
        db_session,
        batch_id="B-TRACE-ARCHIVED",
        warehouse_stock="0",
        shelf_stock="0",
        expiry_offset_days=30,
    )
    archived_batch.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")

    active_payload = client.get(
        f"/traceability/{active_batch.batch_id}",
        headers={"Accept": "application/json"},
    ).get_json()
    archived_payload = client.get(
        f"/traceability/{archived_batch.batch_id}",
        headers={"Accept": "application/json"},
    ).get_json()

    assert active_payload["currentStock"]["statusLabel"] == "活跃"
    assert active_payload["currentStock"]["isArchived"] is False
    assert archived_payload["currentStock"]["statusLabel"] == "已完结"
    assert archived_payload["currentStock"]["isArchived"] is True


def test_alerts_expiry_risk_actions_are_batch_level_links(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    supplier, _product = seed_product_graph(db_session)
    db_session.add(
        Product(
            product_id="PRD2",
            supplier_id=supplier.supplier_id,
            product_name="Yogurt",
            unit="盒",
            retail_price=Decimal("9.90"),
            product_status=0,
            category="Dairy",
        )
    )
    db_session.commit()
    seed_batch(
        db_session,
        batch_id="B-ONE-RISK",
        product_id="PRD1",
        warehouse_stock="1",
        shelf_stock="3",
        expiry_offset_days=1,
        shelf_location="A-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-MULTI-EXPIRED",
        product_id="PRD2",
        warehouse_stock="1",
        shelf_stock="3",
        expiry_offset_days=-1,
        shelf_location="B-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-MULTI-NEAR",
        product_id="PRD2",
        warehouse_stock="1",
        shelf_stock="3",
        expiry_offset_days=2,
        shelf_location="B-01-02",
    )
    seed_batch(
        db_session,
        batch_id="B-MULTI-NORMAL",
        product_id="PRD2",
        warehouse_stock="1",
        shelf_stock="3",
        expiry_offset_days=30,
        shelf_location="B-01-03",
    )

    _login(client, account="warehouse")

    html_response = client.get("/alerts")
    html = html_response.get_data(as_text=True)
    assert html_response.status_code == 200
    assert "/shelf/B-ONE-RISK/edit" in html
    assert "/inventory/scrap?batch_id=B-ONE-RISK" in html
    assert "/traceability/B-ONE-RISK" in html
    assert "查看到期批次" in html
    for batch_id in ("B-MULTI-EXPIRED", "B-MULTI-NEAR"):
        assert f"/shelf/{batch_id}/edit" in html
        assert f"/inventory/scrap?batch_id={batch_id}" in html
        assert f"/traceability/{batch_id}" in html
    assert "B-MULTI-NORMAL" not in html
    assert 'action="/shelf/remove"' not in html
    assert 'action="/inventory/scrap"' not in html

    payload = client.get("/alerts", headers={"Accept": "application/json"}).get_json()
    alerts_by_product = {item["productId"]: item for item in payload["alerts"]}
    assert alerts_by_product["PRD1"]["expiryRiskCount"] == 1
    assert [item["batchId"] for item in alerts_by_product["PRD1"]["expiryRiskBatches"]] == [
        "B-ONE-RISK"
    ]
    assert alerts_by_product["PRD2"]["expiryRiskCount"] == 2
    assert [item["batchId"] for item in alerts_by_product["PRD2"]["expiryRiskBatches"]] == [
        "B-MULTI-EXPIRED",
        "B-MULTI-NEAR",
    ]


def test_alerts_combined_recommendations_and_expiry_quantity_summary(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-COMBO-EXPIRED",
        warehouse_stock="5",
        shelf_stock="1",
        expiry_offset_days=-1,
        shelf_location="X-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-COMBO-NEAR",
        warehouse_stock="3",
        shelf_stock="1",
        expiry_offset_days=2,
        shelf_location="X-01-02",
    )
    seed_batch(
        db_session,
        batch_id="B-COMBO-OK",
        warehouse_stock="4",
        shelf_stock="0",
        expiry_offset_days=30,
        shelf_location="X-01-03",
    )

    _login(client, account="warehouse")

    json_response = client.get("/alerts", headers={"Accept": "application/json"})
    payload = json_response.get_json()
    assert json_response.status_code == 200
    alert = payload["alerts"][0]
    assert {"expired", "near_expiry", "low_stock"} <= set(alert["categories"])
    recommendation_types = {item["type"] for item in alert["recommendations"]}
    assert {"expired", "near_expiry", "low_stock"} <= recommendation_types
    assert "已过期" in alert["recommendation"]
    assert "临期" in alert["recommendation"]
    assert "货架库存低于阈值" in alert["recommendation"]
    assert alert["expiryRiskSummary"] == {
        "nearExpiryWarehouseStock": "3",
        "nearExpiryShelfStock": "1",
        "nearExpiryTotal": "4",
        "hasNearExpiryStock": True,
        "expiredWarehouseStock": "5",
        "expiredShelfStock": "1",
        "expiredTotal": "6",
        "hasExpiredStock": True,
    }

    html_response = client.get("/alerts")
    html = html_response.get_data(as_text=True)
    assert html_response.status_code == 200
    for rec_type in ("expired", "near_expiry", "low_stock"):
        assert f'data-alert-recommendation="{rec_type}"' in html
    assert 'data-expiry-risk-row="expired"' in html
    assert 'data-expiry-risk-row="near_expiry"' in html
    assert "已过期" in html
    assert "临期" in html
    assert "仓 5" in html
    assert "架 1" in html
    assert "<th>临期仓库数量</th>" not in html
    assert "<th>过期货架数量</th>" not in html
    for batch_id, location in (
        ("B-COMBO-EXPIRED", "X-01-01"),
        ("B-COMBO-NEAR", "X-01-02"),
    ):
        assert batch_id in html
        assert location in html
        assert f"/shelf/{batch_id}/edit" in html
        assert f"/inventory/scrap?batch_id={batch_id}" in html
        assert f"/traceability/{batch_id}" in html
    assert "B-COMBO-OK" not in html
    assert 'class="alert-row alert-row--high"' in html


def test_alerts_inactive_product_with_shelf_stock_is_medium_without_replenishment(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    _supplier, product = seed_product_graph(db_session)
    product.product_status = ProductStatus.INACTIVE.value
    db_session.commit()
    seed_batch(
        db_session,
        batch_id="B-INACTIVE-SHELF",
        warehouse_stock="20",
        shelf_stock="5",
        expiry_offset_days=30,
        shelf_location="I-01-01",
    )

    _login(client, account="warehouse")

    json_response = client.get("/alerts", headers={"Accept": "application/json"})
    payload = json_response.get_json()
    assert json_response.status_code == 200
    assert payload["total"] == 1
    alert = payload["alerts"][0]
    assert alert["productId"] == "PRD1"
    assert alert["categories"] == ["inactive_product"]
    assert alert["category"] == "inactive_product"
    assert alert["categoryLabel"] == "商品停用"
    assert alert["severity"] == "medium"
    assert alert["severityLabel"] == "中"
    assert alert["sellableState"] == "alert"
    assert alert["sellableStateLabel"] == "预警"
    assert alert["shelfStockTotal"] == "5"
    assert alert["recommendations"] == [
        {
            "type": "inactive_product",
            "severity": "medium",
            "severityLabel": "中",
            "text": "商品被停用，请重新启用商品或下架处理货架库存。",
        }
    ]
    assert "商品被停用" in alert["recommendation"]
    assert "补货" not in alert["recommendation"]
    assert "货架无可售库存" not in alert["recommendation"]

    html_response = client.get("/alerts")
    html = html_response.get_data(as_text=True)
    assert html_response.status_code == 200
    assert 'class="alert-row alert-row--medium"' in html
    assert 'data-alert-recommendation="inactive_product"' in html
    assert "商品停用" in html
    assert "商品被停用，请重新启用商品或下架处理货架库存。" in html
    assert "货架无可售库存，请补货或调整商品状态。" not in html

    export_response = client.get("/alerts/export")
    assert export_response.status_code == 200
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    summary_rows = list(workbook["商品预警汇总"].iter_rows(values_only=True))
    product_row = summary_rows[1]
    assert product_row[:9] == (
        "PRD1",
        "Milk",
        "Fresh Foods",
        "20",
        "5",
        "25",
        "2",
        "商品停用",
        "中",
    )
    assert product_row[16] == "商品被停用，请重新启用商品或下架处理货架库存。"
    assert "补货" not in product_row[16]
    assert "货架无可售库存" not in product_row[16]


def test_alerts_export_contract_and_roles(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-EXPORT-EXP",
        warehouse_stock="2",
        shelf_stock="3",
        expiry_offset_days=-1,
        shelf_location="C-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-EXPORT-OK",
        warehouse_stock="5",
        shelf_stock="2",
        expiry_offset_days=30,
        shelf_location="C-01-02",
    )

    assert client.get("/alerts/export").status_code != 200

    for account in ("cashier", "finance"):
        client.post("/logout")
        _login(client, account=account)
        assert client.get("/alerts/export").status_code == 403

    client.post("/logout")
    _login(client, account="warehouse")
    export_response = client.get("/alerts/export")
    assert export_response.status_code == 200
    assert (
        export_response.headers["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "attachment" in export_response.headers["Content-Disposition"]
    assert "alerts-" in export_response.headers["Content-Disposition"]
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    assert "商品预警汇总" in workbook.sheetnames
    summary_rows = list(workbook["商品预警汇总"].iter_rows(values_only=True))
    assert summary_rows[0] == (
        "商品编号",
        "商品名称",
        "供应商",
        "仓库库存总和",
        "货架库存总和",
        "总库存",
        "阈值",
        "预警类型",
        "严重程度",
        "到期风险批次数",
        "最近到期日",
        "最近到期批次号",
        "临期仓库数量",
        "临期货架数量",
        "过期仓库数量",
        "过期货架数量",
        "处理建议",
    )
    product_row = summary_rows[1]
    assert product_row[:7] == ("PRD1", "Milk", "Fresh Foods", "7", "5", "12", "2")
    assert "已过期" in product_row[7]
    assert product_row[8] == "高"
    assert product_row[9] == 1
    assert product_row[11] == "B-EXPORT-EXP"
    assert product_row[12:16] == ("0", "0", "2", "3")

    assert "到期批次明细" in workbook.sheetnames
    detail_rows = list(workbook["到期批次明细"].iter_rows(values_only=True))
    assert detail_rows[0] == (
        "商品编号",
        "商品名称",
        "批次号",
        "仓库库存",
        "货架库存",
        "货位",
        "到期日",
        "剩余天数",
        "建议操作",
    )
    assert [row[2] for row in detail_rows[1:]] == ["B-EXPORT-EXP"]
    assert "B-EXPORT-OK" not in {row[2] for row in detail_rows[1:]}

    client.post("/logout")
    _login(client, account="admin")
    assert client.get("/alerts/export").status_code == 200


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
        shelf_location="S-01-01",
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
            quantity=1,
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
        "start": order.transaction_time.strftime("%Y/%m/%d"),
        "end": order.transaction_time.strftime("%Y/%m/%d"),
    }
    response = client.get("/reports/sales", query_string=query)
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'id="start"' in html
    assert 'name="start"' in html
    assert 'id="end"' in html
    assert 'name="end"' in html
    assert 'data-max-date="today"' in html
    assert 'data-date-input' in html
    assert 'id="status" name="status"' in html
    assert 'id="staff_id"' in html
    assert 'name="staff_id"' in html
    assert 'id="product_id" name="product_id"' in html
    assert 'id="supplier_id" name="supplier_id"' in html
    assert 'id="batch_id"' in html
    assert 'name="batch_id"' in html
    assert "ORD-SALES" in html
    assert "导出 Excel" in html
    assert "/reports/export" in html
    assert "report=sales" in html
    assert "staff_id=F001" in html
    assert "product_id=PRD1" in html
    assert "supplier_id=SUP1" in html
    assert "batch_id=B-SALES" in html

    # Chart data is lazy-loaded; first render should keep the page light.
    assert 'id="chart-data"' not in html
    assert 'id="lookup-data"' not in html
    assert 'data-chart-loaded="false"' in html
    assert 'data-chart-endpoint="/reports/sales/trend"' in html
    assert 'data-chart-endpoint="/reports/sales/category"' in html
    assert 'data-chart-endpoint="/reports/sales/member-level"' in html
    assert 'data-lookup-endpoint="/reports/sales/lookup"' in html
    # Granularity options are still present (in gear panels)
    assert "按天" in html
    assert "按周" in html
    assert "按月" in html
    # Chart canvases are present
    assert 'id="trend-chart"' in html
    assert 'id="category-pie-chart"' in html
    assert 'id="category-bar-chart"' in html
    assert 'id="member-level-chart"' in html
    # Chart.js script is loaded
    assert 'chart.umd.min.js' in html
    assert 'sales-report-charts.js' in html
    # Year granularity option
    assert "按年" in html
    # Gear panels and eye buttons
    assert 'chart-settings-btn' in html
    assert 'chart-eye-btn' in html
    assert 'chart-settings-collapse' in html
    # Comparison chart card
    assert 'id="compare-chart"' in html
    assert 'id="compare-search"' in html
    assert 'id="compare-tags"' in html
    assert 'id="compare-empty"' in html
    assert "跳至" in html
    assert 'name="page"' in html
    # Detail table should keep neutral striped rows; status color belongs only on badges.
    assert "table-success" not in html
    assert "table-warning" not in html
    assert "table-secondary" not in html
    assert "table-danger" not in html
    assert re.search(
        r"<tr>\s*<td>ORD-SALES</td>.*?badge text-bg-success.*?已完成",
        html,
        re.DOTALL,
    )

    repo_root = Path(__file__).resolve().parents[2]
    chart_script = (repo_root / "app/static/js/sales-report-charts.js").read_text(encoding="utf-8")
    assert "chartPalette" in chart_script
    assert "function mergeSettingDefaults" in chart_script
    assert "loadSettingWithDefaults('settings:trend-chart-card'" in chart_script
    for bootstrap_status_color in ("#dc3545", "#fd7e14", "#d63384", "#6f42c1"):
        assert bootstrap_status_color not in chart_script

    trend_response = client.get("/reports/sales/trend", query_string=query)
    trend_payload = trend_response.get_json()
    assert trend_response.status_code == 200
    assert trend_payload["trend"], "seeded order should produce trend chart data"
    assert trend_payload["granularity"] == "day"

    category_response = client.get("/reports/sales/category", query_string=query)
    category_payload = category_response.get_json()
    assert category_response.status_code == 200
    assert category_payload["category"], "seeded order should produce category chart data"
    assert "orderCount" in category_payload["category"][0]

    member_response = client.get("/reports/sales/member-level", query_string=query)
    member_payload = member_response.get_json()
    assert member_response.status_code == 200
    assert "memberLevel" in member_payload
    assert "memberRatio" in member_payload
    assert "member" in member_payload["memberRatio"]
    assert "nonMember" in member_payload["memberRatio"]
    if member_payload["memberLevel"]:
        ml_item = member_payload["memberLevel"][0]
        assert "level" in ml_item
        assert "amount" in ml_item
        assert "ratio" in ml_item

    lookup_response = client.get("/reports/sales/lookup", query_string={"q": "B-SALES"})
    lookup_payload = lookup_response.get_json()
    assert lookup_response.status_code == 200
    assert len(lookup_payload["results"]) <= 10
    assert any(
        item["type"] == "batch" and item["id"] == "B-SALES"
        for item in lookup_payload["results"]
    )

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

    today = datetime.today()
    inverted_range = client.get(
        "/reports/sales",
        query_string={
            "start": today.strftime("%Y/%m/%d"),
            "end": (today - timedelta(days=1)).strftime("%Y/%m/%d"),
        },
    )
    assert inverted_range.status_code == 400

    future_day = (datetime.today() + timedelta(days=1)).strftime("%Y/%m/%d")
    future_export = client.get(
        "/reports/export",
        query_string={"report": "sales", "start": future_day},
    )
    assert future_export.status_code == 400


def test_sales_report_staff_and_batch_filters_support_fuzzy_search(
    client, db_session
) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_staff(db_session, staff_id="OPS-ALPHA", account="alpha", role=StaffRole.CASHIER.value)
    seed_staff(db_session, staff_id="OPS-BETA", account="beta", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-REPORT-ALPHA-001", shelf_stock="5")
    seed_batch(db_session, batch_id="B-REPORT-BETA-001", shelf_stock="5")
    alpha_order = seed_order(
        db_session,
        order_id="ORD-REPORT-ALPHA",
        staff_id="OPS-ALPHA",
        member_id=None,
    )
    beta_order = seed_order(
        db_session,
        order_id="ORD-REPORT-BETA",
        staff_id="OPS-BETA",
        member_id=None,
    )
    db_session.add_all(
        [
            OrderDetail(
                order_id=alpha_order.order_id,
                batch_id="B-REPORT-ALPHA-001",
                quantity=1,
                sales_price=Decimal("12.50"),
            ),
            OrderDetail(
                order_id=beta_order.order_id,
                batch_id="B-REPORT-BETA-001",
                quantity=1,
                sales_price=Decimal("12.50"),
            ),
        ]
    )
    db_session.commit()

    _login(client, account="finance")
    query = {"staff_id": "ALP", "batch_id": "ALPHA"}
    response = client.get(
        "/reports/sales",
        query_string=query,
        headers={"Accept": "application/json"},
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["total"] == 1
    assert payload["filters"]["staffId"] == "ALP"
    assert payload["filters"]["batchId"] == "ALPHA"
    assert payload["orders"][0]["orderId"] == "ORD-REPORT-ALPHA"

    export_response = client.get(
        "/reports/export",
        query_string={"report": "sales", **query},
    )
    assert export_response.status_code == 200
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    rows = list(workbook["明细"].iter_rows(values_only=True))
    assert [row[0] for row in rows[1:]] == ["ORD-REPORT-ALPHA"]


def test_sales_report_page_mode_uses_sql_pagination_and_keeps_summary_total(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-REPORT-PAGE", shelf_stock="30")
    for index in range(1, 23):
        order = seed_order(
            db_session,
            order_id=f"ORD-RPT-PAGE-{index:02d}",
            staff_id="F001",
            member_id=None,
        )
        order.transaction_time = datetime(2026, 5, 1, 9, index, 0)
        db_session.add(
            OrderDetail(
                order_id=order.order_id,
                batch_id="B-REPORT-PAGE",
                quantity=1,
                sales_price=Decimal("12.50"),
            )
        )
    db_session.commit()

    statements: list[str] = []

    def capture_sql(_conn, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    engine = get_engine()
    event.listen(engine, "before_cursor_execute", capture_sql)
    try:
        _login(client, account="finance")
        response = client.get(
            "/reports/sales",
            query_string={"page": "2"},
            headers={"Accept": "application/json"},
        )
    finally:
        event.remove(engine, "before_cursor_execute", capture_sql)

    payload = response.get_json()
    assert response.status_code == 200
    assert payload["total"] == 22
    assert payload["summary"]["orderCount"] == 22
    assert len(payload["orders"]) == 2
    assert [order["orderId"] for order in payload["orders"]] == [
        "ORD-RPT-PAGE-02",
        "ORD-RPT-PAGE-01",
    ]
    paginated_order_queries = [
        statement
        for statement in statements
        if 'FROM "Orders"' in statement and "LIMIT" in statement and "OFFSET" in statement
    ]
    assert paginated_order_queries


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
        "start": "2026/04/23",
        "end": "2026/04/23",
        "staff_id": "F001",
        "operation_type": "system.restore",
    }
    response = client.get("/system/logs", query_string=query)
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'id="start"' in html
    assert 'name="start"' in html
    assert 'id="end"' in html
    assert 'name="end"' in html
    assert 'data-date-field' in html
    assert 'data-date-input' in html
    assert 'id="staff_id"' in html
    assert 'name="staff_id"' in html
    assert 'id="operation_type" name="operation_type"' in html
    assert 'value="2026/04/23"' in html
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
    assert "2026-04-23T10:30:00.00" in html, (
        "log page must display operation time with 2-decimal precision"
    )
    assert 'data-backup-form' not in html
    assert 'data-restore-form' not in html
    assert "SQL Server .bak 备份" not in html
    assert "SQL Server .bak 恢复" not in html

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
    assert rows[1][0] == "2026-04-23T10:30:00.00000", (
        "log export must show operation time with 5-decimal precision"
    )
    assert rows[1][1] == "F001"
    assert rows[1][2] == "system.restore"
    assert rows[1][4] == "已登记恢复演练。"
    assert "backup_path" in rows[1][5]
    assert all(row[1] != "A001" for row in rows[1:])

    client.post("/logout")
    _login(client, account="cashier")
    assert client.get("/system/logs/export", query_string=query).status_code == 403


def test_system_log_staff_filter_supports_fuzzy_search_for_page_and_export(
    client, db_session
) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_staff(db_session, staff_id="OPS-ALPHA", account="alpha", role=StaffRole.CASHIER.value)
    seed_staff(db_session, staff_id="OPS-BETA", account="beta", role=StaffRole.CASHIER.value)
    operation_time = datetime(2026, 4, 23, 10, 30, 0)
    db_session.add_all(
        [
            SystemLog(
                staff_id="OPS-ALPHA",
                operation_type="stock.inbound",
                operation_description=json.dumps(
                    {"message": "Alpha 操作记录。", "metadata": {"batch_id": "B-ALPHA"}},
                    ensure_ascii=False,
                ),
                operation_time=operation_time,
            ),
            SystemLog(
                staff_id="OPS-BETA",
                operation_type="stock.inbound",
                operation_description=json.dumps(
                    {"message": "Beta 操作记录。", "metadata": {"batch_id": "B-BETA"}},
                    ensure_ascii=False,
                ),
                operation_time=operation_time,
            ),
        ]
    )
    db_session.commit()

    _login(client, account="finance")
    query = {"staff_id": "ALP", "operation_type": "stock.inbound"}
    response = client.get("/system/logs", query_string=query)
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'value="ALP"' in html
    assert "Alpha 操作记录。" in html
    assert "Beta 操作记录。" not in html

    export_response = client.get("/system/logs/export", query_string=query)
    assert export_response.status_code == 200
    workbook = load_workbook(BytesIO(export_response.data), data_only=True)
    rows = list(workbook.active.iter_rows(values_only=True))
    assert [row[1] for row in rows[1:]] == ["OPS-ALPHA"]
    assert rows[1][4] == "Alpha 操作记录。"


def test_database_maintenance_page_is_admin_only_and_logs_page_has_no_forms(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    finance_page = client.get("/system/logs")
    finance_html = finance_page.get_data(as_text=True)
    assert finance_page.status_code == 200
    assert 'data-backup-form' not in finance_html
    assert 'data-restore-form' not in finance_html
    assert 'id="backup_reason"' not in finance_html
    assert 'id="server_backup_path"' not in finance_html
    assert 'id="restore_confirmation"' not in finance_html
    assert 'name="reason"' not in finance_html
    assert "SQL Server .bak 备份" not in finance_html
    assert "SQL Server .bak 恢复" not in finance_html
    assert client.get("/system/database-maintenance").status_code == 403

    client.post("/logout")
    _login(client, account="admin")
    admin_logs = client.get("/system/logs")
    admin_logs_html = admin_logs.get_data(as_text=True)
    assert admin_logs.status_code == 200
    assert 'data-backup-form' not in admin_logs_html
    assert 'data-restore-form' not in admin_logs_html
    assert "SQL Server .bak 备份" not in admin_logs_html
    assert "SQL Server .bak 恢复" not in admin_logs_html

    maintenance_page = client.get("/system/database-maintenance")
    maintenance_html = maintenance_page.get_data(as_text=True)
    assert maintenance_page.status_code == 200
    assert "数据库维护" in maintenance_html
    assert "查看系统日志" not in maintenance_html
    assert 'data-backup-form' in maintenance_html
    assert 'id="backup_reason"' in maintenance_html
    assert 'name="reason"' in maintenance_html
    assert 'action="/system/backup"' in maintenance_html
    assert "创建 .bak 备份" in maintenance_html
    assert 'data-backup-result' in maintenance_html
    assert 'data-restore-form' in maintenance_html
    assert 'data-restore-result' in maintenance_html
    assert 'id="server_backup_path"' in maintenance_html
    assert 'name="backup_file"' in maintenance_html
    assert 'id="acknowledge_restore"' in maintenance_html
    assert 'id="restore_confirmation"' in maintenance_html
    assert 'action="/system/restore"' in maintenance_html
    assert "执行 .bak 恢复" in maintenance_html
    assert "覆盖审计" not in maintenance_html
    assert "T077" not in maintenance_html
    assert "检查项" not in maintenance_html
    assert "维护模式状态" in maintenance_html


def test_system_backup_contract_rejects_sqlite_and_logs_failure(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    _login(client, account="admin")

    response = client.post("/system/backup", json={"reason": "SQLite should fail"})
    payload = response.get_json()
    assert response.status_code == 500
    assert "SQL Server" in payload["error"]

    db_session.expire_all()
    log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "system.backup")
        .order_by(SystemLog.operation_time.desc())
        .first()
    )
    assert log is not None
    metadata = json.loads(log.operation_description)["metadata"]
    assert metadata["status"] == "failed"
    assert metadata["reason"] == "SQLite should fail"
    assert metadata["backup_path"].endswith(".bak")
    assert metadata["backup_directory_source"] == "app_export"
    assert "SQLite" not in metadata["backup_path"]


def test_system_backup_contract_returns_bak_metadata_and_writes_logs(
    app,
    client,
    db_session,
    monkeypatch,
    tmp_path,
) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    app.config["EXPORT_DIR"] = str(tmp_path / "sql-backups")

    def fake_execute_backup(self, *, backup_path, expected_database):
        assert backup_path.suffix == ".bak"
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_bytes(b"mock-sql-server-backup")
        return "SupermarketDB"

    def fake_verify_backup(self, *, backup_path, expected_database):
        assert backup_path.suffix == ".bak"
        assert expected_database == "SupermarketDB"
        assert backup_path.exists()

    monkeypatch.setattr(
        "app.services.system_service.SystemService._execute_sql_server_backup",
        fake_execute_backup,
    )
    monkeypatch.setattr(
        "app.services.system_service.SystemService._verify_sql_server_backup",
        fake_verify_backup,
    )

    _login(client, account="admin")

    json_response = client.post("/system/backup", json={"reason": "Pre-release backup"})
    json_payload = json_response.get_json()
    assert json_response.status_code == 201
    assert json_payload["status"] == "created"
    assert json_payload["database"] == "SupermarketDB"
    assert json_payload["reason"] == "Pre-release backup"
    assert json_payload["backupPath"].endswith(".bak")
    assert json_payload["backupFileName"].endswith(".bak")
    assert json_payload["backupDirectorySource"] == "app_export"
    assert json_payload["verificationMethod"] == "RESTORE HEADERONLY + VERIFYONLY"
    assert ".mdf" not in json_payload["backupPath"]
    assert ".ldf" not in json_payload["backupPath"]
    assert (
        json_payload["message"]
        == "已完成 SQL Server .bak 备份，并通过 RESTORE HEADERONLY / VERIFYONLY 校验。"
    )

    html_response = client.post("/system/backup", data={"reason": "Manual verification backup"})
    html = html_response.get_data(as_text=True)
    assert html_response.status_code == 201
    assert "数据库维护" in html
    assert 'data-backup-result' in html
    assert "最近一次备份结果" in html
    assert "Manual verification backup" in html
    assert ".bak" in html
    assert "已完成 SQL Server .bak 备份，并通过 RESTORE HEADERONLY / VERIFYONLY 校验。" in html
    assert "app_export" in html
    assert "RESTORE HEADERONLY + VERIFYONLY" in html

    db_session.expire_all()
    log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "system.backup")
        .order_by(SystemLog.operation_time.desc())
        .first()
    )
    assert log is not None
    payload = json.loads(log.operation_description)
    assert payload["message"] == "已完成 SQL Server .bak 备份。"
    assert payload["metadata"]["status"] == "created"
    assert payload["metadata"]["database"] == "SupermarketDB"
    assert payload["metadata"]["backup_path"].endswith(".bak")
    assert payload["metadata"]["backup_file_name"].endswith(".bak")
    assert payload["metadata"]["backup_directory_source"] == "app_export"
    assert payload["metadata"]["verification_method"] == "RESTORE HEADERONLY + VERIFYONLY"


def test_system_backup_contract_treats_verification_failure_as_failed_backup(
    app,
    client,
    db_session,
    monkeypatch,
    tmp_path,
) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    app.config["EXPORT_DIR"] = str(tmp_path / "sql-backups")

    def fake_execute_backup(self, *, backup_path, expected_database):
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_bytes(b"mock-sql-server-backup")
        return "SupermarketDB"

    def fake_verify_backup(self, *, backup_path, expected_database):
        raise DatabaseOperationError(
            "SQL Server .bak 备份校验失败：RESTORE HEADERONLY 未返回备份头信息。"
        )

    monkeypatch.setattr(
        "app.services.system_service.SystemService._execute_sql_server_backup",
        fake_execute_backup,
    )
    monkeypatch.setattr(
        "app.services.system_service.SystemService._verify_sql_server_backup",
        fake_verify_backup,
    )

    _login(client, account="admin")

    response = client.post("/system/backup", json={"reason": "Verification must fail closed"})
    payload = response.get_json()
    assert response.status_code == 500
    assert (
        payload["error"]
        == "SQL Server .bak 备份校验失败：RESTORE HEADERONLY 未返回备份头信息。"
    )

    db_session.expire_all()
    log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "system.backup")
        .order_by(SystemLog.operation_time.desc())
        .first()
    )
    assert log is not None
    log_payload = json.loads(log.operation_description)
    assert log_payload["metadata"]["status"] == "failed"
    assert log_payload["metadata"]["reason"] == "Verification must fail closed"
    assert log_payload["metadata"]["verification_method"] == "RESTORE HEADERONLY + VERIFYONLY"
    assert "RESTORE HEADERONLY" in log_payload["metadata"]["error"]


def test_system_restore_contract_requires_strong_confirmation_and_logs_cancelled(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    _login(client, account="admin")

    response = client.post(
        "/system/restore",
        json={
            "backup_path": "C:/sql-backups/supermarket-full.bak",
            "reason": "Missing confirmation should stop restore",
            "acknowledge_restore": True,
        },
    )
    payload = response.get_json()
    assert response.status_code == 400
    assert "恢复确认不正确" in payload["error"]

    db_session.expire_all()
    log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "system.restore")
        .order_by(SystemLog.operation_time.desc())
        .first()
    )
    assert log is not None
    log_payload = json.loads(log.operation_description)
    assert log_payload["metadata"]["status"] == "cancelled"
    assert log_payload["metadata"]["stage"] == "confirmation"
    assert log_payload["metadata"]["backup_path"].endswith(".bak")


def test_system_restore_contract_returns_restore_metadata_and_writes_audit_logs(
    app,
    client,
    db_session,
    monkeypatch,
    tmp_path,
) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    app.config["EXPORT_DIR"] = str(tmp_path / "sql-backups")

    def fake_execute_backup(self, *, backup_path, expected_database):
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_bytes(b"mock-safety-backup")
        return "supermarket"

    def fake_verify_backup(self, *, backup_path, expected_database):
        assert backup_path.exists()

    def fake_execute_restore(self, *, backup_path, expected_database):
        assert str(backup_path).endswith(".bak")
        assert expected_database == "supermarket"
        return {
            "database": expected_database,
            "backupDatabase": "supermarket",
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

    _login(client, account="admin")
    response = client.post(
        "/system/restore",
        json={
            "backup_path": "C:/sql-backups/supermarket-full.bak",
            "reason": "Recovery rehearsal",
            "acknowledge_restore": True,
            "confirmation": "supermarket",
        },
    )
    payload = response.get_json()
    assert response.status_code == 200
    assert payload["status"] == "restored"
    assert payload["backupPath"].endswith(".bak")
    assert payload["safetyBackup"]["status"] == "created"
    assert payload["safetyBackup"]["backupPath"].endswith(".bak")
    assert payload["connectionRebuild"]["status"] == "rebuilt"
    assert payload["restoreMetadata"]["verificationMethod"] == "mocked restore"

    db_session.expire_all()
    operation_types = {
        row[0]
        for row in db_session.query(SystemLog.operation_type)
        .filter(SystemLog.staff_id == "A001")
        .all()
    }
    assert {
        "system.maintenance.enter",
        "system.backup",
        "system.restore.connection_rebuild",
        "system.restore",
        "system.maintenance.exit",
    } <= operation_types
    restore_log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "system.restore")
        .order_by(SystemLog.operation_time.desc())
        .first()
    )
    assert restore_log is not None
    restore_payload = json.loads(restore_log.operation_description)
    assert restore_payload["metadata"]["status"] == "restored"
    assert restore_payload["metadata"]["safety_backup"]["backup_path"].endswith(".bak")
    assert restore_payload["metadata"]["connection_rebuild"]["status"] == "rebuilt"

    html_response = client.post(
        "/system/restore",
        data={
            "backup_path": "C:/sql-backups/supermarket-full.bak",
            "reason": "HTML recovery rehearsal",
            "acknowledge_restore": "true",
            "confirmation": "supermarket",
        },
        follow_redirects=False,
    )
    assert html_response.status_code == 303
    assert html_response.headers["Location"].endswith("/system/database-maintenance")

    result_page = client.get("/system/database-maintenance")
    result_html = result_page.get_data(as_text=True)
    assert result_page.status_code == 200
    assert "最近一次恢复结果" in result_html
    assert "HTML recovery rehearsal" in result_html
    assert 'data-restore-result' in result_html


def test_promotion_page_edit_entry_options_and_form_error_feedback(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_promotion(
        db_session,
        strategy_id="PROMO-EDIT",
        strategy_name="Editable Milk Discount",
        product_id="PRD1",
        member_level_req="gold",
    )

    _login(client, account="finance")

    page = client.get("/promotions")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert 'data-help-module="promotions.list"' in html
    assert 'href="/promotions/new"' in html
    assert 'id="promotion-search"' in html
    assert 'name="q"' in html
    assert 'href="/promotions/PROMO-EDIT"' in html
    assert 'href="/promotions/PROMO-EDIT/edit"' not in html
    assert 'id="discount_type" name="discount_type"' not in html

    detail_page = client.get("/promotions/PROMO-EDIT")
    detail_html = detail_page.get_data(as_text=True)
    assert detail_page.status_code == 200
    assert 'data-help-module="promotions.detail"' in detail_html
    assert 'href="/promotions/PROMO-EDIT/edit"' in detail_html
    assert "Editable Milk Discount" in detail_html
    assert "gold" in detail_html
    assert "PRD1" in detail_html

    edit_page = client.get("/promotions/PROMO-EDIT/edit")
    edit_html = edit_page.get_data(as_text=True)
    assert edit_page.status_code == 200
    assert 'action="/promotions/PROMO-EDIT"' in edit_html
    assert 'name="_method" value="PATCH"' in edit_html
    assert 'value="PROMO-EDIT" readonly' in edit_html
    assert 'data-help-module="promotions.form"' in edit_html
    assert "保存修改" in edit_html
    assert "Editable Milk Discount" in edit_html

    selected_product = edit_html.index('value="PRD1"')
    assert "selected" in edit_html[selected_product : selected_product + 120]
    selected_level = edit_html.index('value="gold"')
    assert "selected" in edit_html[selected_level : selected_level + 120]

    invalid_update = client.post(
        "/promotions/PROMO-EDIT",
        data={"_method": "PATCH", "discount_value": "101"},
    )
    invalid_update_html = invalid_update.get_data(as_text=True)
    assert invalid_update.status_code == 400
    assert "折扣百分比必须在1-100之间" in invalid_update_html
    assert 'data-promotion-form-error' in invalid_update_html
    assert 'value="101"' in invalid_update_html
    assert "Editable Milk Discount" in invalid_update_html

    db_session.expire_all()
    unchanged = db_session.get(PromotionStrategy, "PROMO-EDIT")
    assert unchanged is not None
    assert unchanged.discount_value == Decimal("0.10")

    invalid_create = client.post(
        "/promotions",
        data={
            "strategy_id": "PROMO-BAD",
            "strategy_name": "Missing Product",
            "discount_type": "discount",
            "discount_value": "10",
            "product_id": "PRD-NOPE",
            "member_level_req": "gold",
            "start_time": "2026/04/01",
            "end_time": "2026/04/30",
            "status": "1",
        },
    )
    invalid_create_html = invalid_create.get_data(as_text=True)
    assert invalid_create.status_code == 404
    assert "未找到商品 PRD-NOPE。" in invalid_create_html
    assert 'name="strategy_id"' in invalid_create_html
    assert 'value="PRD-NOPE" selected' in invalid_create_html
    assert db_session.get(PromotionStrategy, "PROMO-BAD") is None


def test_promotion_split_pages_resolve_help_modules_and_seed_contains_detail() -> None:
    assert HelpService.resolve_module_name("promotions.list_promotions") == "promotions.list"
    assert HelpService.resolve_module_name("promotions.new_promotion") == "promotions.form"
    assert HelpService.resolve_module_name("promotions.promotion_detail") == "promotions.detail"
    assert HelpService.resolve_module_name("promotions.edit_promotion") == "promotions.form"
    assert HelpService.resolve_module_name("inventory.shelf_page") == "inventory.shelf"
    assert (
        HelpService.resolve_module_name("inventory.edit_shelf_batch")
        == "inventory.shelf.edit"
    )

    seed_sql = Path("sql/004_helpdoc_seed.sql").read_text(encoding="utf-8")
    assert "MERGE dbo.HelpDoc WITH (HOLDLOCK)" in seed_sql
    assert "N'promotions.list'" in seed_sql
    assert "N'promotions.detail'" in seed_sql
    assert "N'promotions.form'" in seed_sql
    assert "N'inventory.shelf.edit'" in seed_sql


def test_help_api_reports_missing_seed_fallback_for_unseeded_module(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    response = client.get("/api/help/reports.traceability")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["moduleName"] == "reports.traceability"
    assert payload["hasSqlHelpDoc"] is False
    assert payload["coverageStatus"] == "missing"
    assert payload["displayName"] == "批次追溯"
    assert "本页用途" in payload["content"]
    assert "HelpDoc 覆盖缺口" not in payload["title"]
    assert "SQL Server" not in payload["content"]
    assert "sql/004_helpdoc_seed.sql" not in payload["content"]
    assert "sql/004_helpdoc_seed.sql" not in payload["panelHtml"]
    assert payload["moduleName"] in payload["panelHtml"]
    assert "panelHtml" in payload


def test_inventory_report_date_fields_remain_yyyy_mm_dd(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    batch = seed_batch(
        db_session,
        batch_id="B-DATE-FMT",
        warehouse_stock="1",
        shelf_stock="1",
        expiry_offset_days=30,
    )

    _login(client, account="finance")
    response = client.get("/reports/inventory", headers={"Accept": "application/json"})
    payload = response.get_json()

    assert response.status_code == 200
    report_batch = next(item for item in payload["batches"] if item["batchId"] == batch.batch_id)
    assert report_batch["expiryDate"] == batch.expiry_date.isoformat()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", report_batch["expiryDate"])
    assert "/" not in report_batch["expiryDate"]
    assert "T" not in report_batch["expiryDate"]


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
        shelf_location="A-01-01",
    )

    _login(client, account="finance")

    page = client.get("/promotions")
    assert page.status_code == 200

    active_start = (datetime.today() - timedelta(days=1)).strftime("%Y-%m-%dT09:00:00")
    active_end = (datetime.today() + timedelta(days=7)).strftime("%Y-%m-%dT21:00:00")
    create_response = client.post(
        "/promotions",
        json={
            "strategy_name": "Milk Discount",
            "discount_type": "discount",
            "discount_value": "15",
            "product_id": "PRD1",
            "start_time": active_start,
            "end_time": active_end,
            "status": 1,
        },
    )
    create_payload = create_response.get_json()
    assert create_response.status_code == 201
    created_id = create_payload["strategyId"]
    assert created_id.startswith("DIS")
    assert create_payload["status"] == "created"

    update_response = client.patch(
        f"/promotions/{created_id}",
        json={
            "strategy_name": "Milk Discount Updated",
            "discount_value": "20",
        },
    )
    update_payload = update_response.get_json()
    assert update_response.status_code == 200
    assert update_payload["strategyId"] == created_id
    assert update_payload["status"] == "updated"

    active_response = client.get("/promotions/active")
    active_payload = active_response.get_json()
    assert active_response.status_code == 200
    assert active_payload["promotions"][0]["strategyId"] == created_id
    promo = active_payload["promotions"][0]
    assert ".000" not in promo.get("startTime", ""), (
        "promotion JSON startTime must not leak microsecond precision"
    )
    assert ".000" not in promo.get("endTime", ""), (
        "promotion JSON endTime must not leak microsecond precision"
    )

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
    for log_entry in logs_payload["logs"]:
        ot = log_entry.get("operationTime", "")
        # page display uses format_audit_display: 2 decimal places
        assert len(ot.split(".")[-1]) == 2 if "." in ot else False, (
            f"log operationTime must have 2-decimal precision, got: {ot}"
        )

    help_response = client.get("/api/help/reports")
    help_payload = help_response.get_json()
    assert help_response.status_code == 200
    assert help_payload["moduleName"] == "reports"
    assert "panelHtml" in help_payload

    client.post("/logout")
    _login(client, account="cashier")

    active_as_cashier = client.get("/promotions/active")
    assert active_as_cashier.status_code == 200
    assert client.get("/promotions").status_code == 403
    assert client.get("/reports/sales", headers={"Accept": "application/json"}).status_code == 403
    assert client.get("/system/logs", headers={"Accept": "application/json"}).status_code == 403
    assert client.get("/system/database-maintenance").status_code == 403
    assert client.get("/api/help/reports").status_code == 200

    client.post("/logout")
    _login(client, account="warehouse")

    alerts_response = client.get("/alerts", headers={"Accept": "application/json"})
    alerts_payload = alerts_response.get_json()
    assert alerts_response.status_code == 200
    assert alerts_payload["alerts"][0]["productId"] == "PRD1"
    assert alerts_payload["alerts"][0]["expiryRiskBatches"][0]["batchId"] == "B-RPT"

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
    assert client.get("/system/database-maintenance").status_code == 403
    assert client.post("/system/backup", json={}).status_code == 403
    assert client.post("/system/restore", json={}).status_code == 403

    client.post("/logout")
    _login(client, account="admin")
    admin_logs = client.get("/system/logs")
    admin_logs_html = admin_logs.get_data(as_text=True)
    assert admin_logs.status_code == 200
    assert 'data-backup-form' not in admin_logs_html
    assert 'data-restore-form' not in admin_logs_html

    database_maintenance = client.get("/system/database-maintenance")
    database_maintenance_html = database_maintenance.get_data(as_text=True)
    assert database_maintenance.status_code == 200
    assert 'data-backup-form' in database_maintenance_html
    assert 'action="/system/backup"' in database_maintenance_html
    assert 'data-restore-form' in database_maintenance_html
    assert 'action="/system/restore"' in database_maintenance_html


def test_session_staff_role_does_not_grant_normal_or_maintenance_rbac_when_database_is_available(
    app,
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    _login(client, account="cashier")

    with client.session_transaction() as browser_session:
        browser_session["staff_role"] = int(StaffRole.ADMIN)

    assert client.get("/system/logs", headers={"Accept": "application/json"}).status_code == 403
    assert client.post("/system/backup", json={"reason": "tampered role"}).status_code == 403

    with app.app_context():
        enter_maintenance_mode(
            reason="maintenance role fallback boundary",
            actor_id="A001",
            stage="test",
            message="test maintenance mode",
        )
    try:
        maintenance_response = client.get("/system/database-maintenance")
        assert maintenance_response.status_code == 403
    finally:
        with app.app_context():
            exit_maintenance_mode(stage="test_cleanup", message="test cleanup")


def test_promotion_status_filter_and_badges_on_list_page(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_promotion(
        db_session,
        strategy_id="PROMO-ACTIVE-F",
        strategy_name="Filter Active",
        status=1,
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-INACTIVE-F",
        strategy_name="Filter Inactive",
        status=0,
    )

    _login(client, account="finance")

    all_page = client.get("/promotions")
    all_html = all_page.get_data(as_text=True)
    assert all_page.status_code == 200
    assert "Filter Active" in all_html
    assert "Filter Inactive" in all_html

    active_page = client.get("/promotions", query_string={"status": "active"})
    active_html = active_page.get_data(as_text=True)
    assert active_page.status_code == 200
    assert "Filter Active" in active_html
    assert "Filter Inactive" not in active_html

    inactive_page = client.get("/promotions", query_string={"status": "inactive"})
    inactive_html = inactive_page.get_data(as_text=True)
    assert inactive_page.status_code == 200
    assert "Filter Inactive" in inactive_html
    assert "Filter Active" not in inactive_html

    assert "text-bg-success" in all_html
    assert "text-bg-secondary" in all_html


def test_promotion_json_api_rejects_start_time_exceeding_one_year(client, db_session) -> None:
    from datetime import date, timedelta

    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    far_future = (date.today() + timedelta(days=400)).isoformat()

    _login(client, account="finance")
    response = client.post(
        "/promotions",
        json={
            "strategy_id": "PROMO-FAR-API",
            "strategy_name": "Far Future API",
            "discount_type": "discount",
            "discount_value": "10",
            "start_time": far_future,
            "end_time": far_future,
            "status": 1,
        },
    )
    payload = response.get_json()
    assert response.status_code == 400
    assert "开始时间不能超过一年后" in payload.get("error", "")


def test_promotion_json_api_creates_with_permanent_flag(client, db_session) -> None:
    from datetime import date, timedelta

    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    _login(client, account="finance")
    response = client.post(
        "/promotions",
        json={
            "strategy_name": "Permanent API",
            "discount_type": "discount",
            "discount_value": "10",
            "threshold_amount": "100.00",
            "start_time": tomorrow,
            "end_time": tomorrow,
            "permanent": True,
            "status": 1,
        },
    )
    payload = response.get_json()
    assert response.status_code == 201
    created_id = payload["strategyId"]
    assert created_id.startswith("DIS")

    strategy = db_session.get(PromotionStrategy, created_id)
    assert strategy is not None
    assert strategy.is_permanent_flag is True
    assert strategy.end_time is None


def test_promotion_json_api_permanent_does_not_relax_start_time(client, db_session) -> None:
    from datetime import date, timedelta

    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    far_future = (date.today() + timedelta(days=400)).isoformat()

    _login(client, account="finance")
    response = client.post(
        "/promotions",
        json={
            "strategy_id": "PROMO-PERM-FAR-API",
            "strategy_name": "Permanent Far API",
            "discount_type": "discount",
            "discount_value": "10",
            "start_time": far_future,
            "end_time": far_future,
            "permanent": True,
            "status": 1,
        },
    )
    payload = response.get_json()
    assert response.status_code == 400
    assert "开始时间不能超过一年后" in payload.get("error", "")


def test_compare_endpoint_returns_correct_json_structure(app, client, db_session, monkeypatch):
    """GET /reports/sales/compare returns valid multi-series JSON."""
    from app.services.report_chart_service import ReportChartService

    monkeypatch.setattr(
        ReportChartService,
        "compare_trend_data",
        lambda self, filters, items, granularity: [
            {
                "label": "Milk",
                "type": "product",
                "id": "PRD1",
                "data": [
                    {"date": "05/26", "grossSales": "9.90", "netSales": "9.90", "orderCount": 1}
                ],
            },
            {
                "label": "B-CMP",
                "type": "batch",
                "id": "B-CMP",
                "data": [
                    {"date": "05/26", "grossSales": "9.90", "netSales": "9.90", "orderCount": 1}
                ],
            },
        ],
    )

    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    db_session.commit()

    _login(client, account="finance")
    resp = client.get(
        "/reports/sales/compare",
        query_string={"items": ["p:PRD1", "b:B-CMP"], "granularity": "day"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert "series" in data
    assert isinstance(data["series"], list)
    assert len(data["series"]) == 2
    s0 = data["series"][0]
    assert "label" in s0
    assert "type" in s0
    assert "id" in s0
    assert "data" in s0
    assert isinstance(s0["data"], list)


def test_trend_endpoint_returns_json(app, client, db_session, monkeypatch):
    """GET /reports/sales/trend returns valid trend JSON."""
    from app.services.report_chart_service import ReportChartService

    monkeypatch.setattr(
        ReportChartService,
        "trend_data",
        lambda self, filters, granularity: [
            {"date": "2026/05", "grossSales": "5.00", "netSales": "5.00"},
        ],
    )

    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    db_session.commit()

    _login(client, account="finance")
    resp = client.get(
        "/reports/sales/trend",
        query_string={"granularity": "month"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert "trend" in data
    assert "granularity" in data
    assert data["granularity"] == "month"
    assert isinstance(data["trend"], list)


def test_compare_endpoint_rejects_warehouse_role(app, client, db_session):
    """WAREHOUSE role cannot access compare endpoint."""
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    db_session.commit()
    _login(client, account="warehouse")
    resp = client.get("/reports/sales/compare", query_string={"granularity": "day"})
    assert resp.status_code == 403
