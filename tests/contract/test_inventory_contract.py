from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal

from flask import template_rendered
from werkzeug.datastructures import MultiDict

from app.models.enums import BusinessStatus, ProductStatus, StaffRole
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.models.supplier import Supplier
from app.models.system_log import SystemLog
from tests.conftest import seed_batch, seed_product_graph, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post(
        "/login",
        json={"account": account, "password": password},
    )
    assert response.status_code == 200


def _get_with_rendered_context(app, client, path: str):
    rendered_templates = []

    def record_template(sender, template, context, **extra) -> None:
        rendered_templates.append((template.name, dict(context)))

    template_rendered.connect(record_template, app)
    try:
        response = client.get(path)
    finally:
        template_rendered.disconnect(record_template, app)

    contexts = {template_name: context for template_name, context in rendered_templates}
    return response, contexts


def test_inventory_pages_pass_product_items_to_templates(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B001", shelf_location="A-01-01")

    _login(client, account="warehouse")

    inbound, inbound_contexts = _get_with_rendered_context(app, client, "/inventory/inbound")
    shelf, shelf_contexts = _get_with_rendered_context(app, client, "/shelf")
    scrap = client.get("/inventory/scrap")

    assert inbound.status_code == 200
    assert shelf.status_code == 200
    assert scrap.status_code == 200
    assert b'action="/inventory/scrap"' in scrap.data
    scrap_html = scrap.get_data(as_text=True)
    assert 'id="scrap_product_id"' in scrap_html
    assert 'data-scrap-preview' in scrap_html
    shelf_html = shelf.get_data(as_text=True)
    assert 'id="shelf_batch_id"' in shelf_html
    assert 'id="shelf_product_id"' in shelf_html
    assert 'name="state"' in shelf_html
    assert "选择批次" in shelf_html
    assert 'href="/shelf/B001/edit' in shelf_html
    assert "selected_batch_id" not in shelf_html
    assert 'action="/shelf/putaway"' not in shelf_html
    assert 'action="/shelf/transfer"' not in shelf_html
    assert 'action="/shelf/remove"' not in shelf_html
    assert 'id="putaway_batch_id" name="batch_id"' not in shelf_html

    for contexts, template_name in (
        (inbound_contexts, "inventory/inbound.html"),
        (shelf_contexts, "inventory/shelf.html"),
    ):
        products = contexts[template_name]["products"]
        assert isinstance(products, list)
        assert [product.product_id for product in products] == ["PRD1"]


def test_inventory_scrap_entry_is_visible_to_inventory_roles(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)

    for account in ("admin", "warehouse"):
        client.post("/logout")
        _login(client, account=account)

        dashboard, contexts = _get_with_rendered_context(app, client, "/dashboard")
        assert dashboard.status_code == 200

        dashboard_context = contexts["dashboard.html"]
        navigation_items = [
            item
            for section in dashboard_context["navigation_sections"]
            for item in section["items"]
        ]
        dashboard_items = [
            item
            for section in dashboard_context["dashboard_sections"]
            for item in section["items"]
        ]

        assert any(
            item["label"] == "库存报废" and item["href"] == "/inventory/scrap"
            for item in navigation_items
        )
        assert any(
            item["label"] == "库存报废" and item["href"] == "/inventory/scrap"
            for item in dashboard_items
        )

    client.post("/logout")
    _login(client, account="cashier")
    forbidden = client.get("/inventory/scrap")
    assert forbidden.status_code == 403


def test_inventory_scrap_page_preselects_active_batch_from_query(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-SCRAP-PRE",
        warehouse_stock="4",
        shelf_stock="2",
        expiry_offset_days=5,
        shelf_location="S-01-01",
    )
    archived = seed_batch(
        db_session,
        batch_id="B-SCRAP-ARCHIVED",
        warehouse_stock="1",
        shelf_stock="0",
        expiry_offset_days=5,
    )
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")

    page = client.get("/inventory/scrap", query_string={"batch_id": "B-SCRAP-PRE"})
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert 'data-initial-batch-id="B-SCRAP-PRE"' in html
    assert 'value="PRD1" selected' in html
    assert 'value="B-SCRAP-PRE" data-product-id="PRD1" selected' in html
    assert "Milk / 仓库 4 / 货架 2 / 货位 S-01-01 / 到期" in html

    missing_page = client.get("/inventory/scrap", query_string={"batch_id": "B-MISSING"})
    assert missing_page.status_code == 200
    assert "批次 B-MISSING 不存在或已归档，无法预选。" in missing_page.get_data(
        as_text=True
    )

    archived_page = client.get(
        "/inventory/scrap",
        query_string={"batch_id": "B-SCRAP-ARCHIVED"},
    )
    archived_html = archived_page.get_data(as_text=True)
    assert archived_page.status_code == 200
    assert 'value="B-SCRAP-ARCHIVED"' not in archived_html
    assert "批次 B-SCRAP-ARCHIVED 不存在或已归档，无法预选。" in archived_html

    archived_scrap = client.post(
        "/inventory/scrap",
        json={
            "batch_id": "B-SCRAP-ARCHIVED",
            "quantity": "1",
            "location": "warehouse",
            "reason": "archived cannot bypass validation",
        },
    )
    assert archived_scrap.status_code == 409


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


def test_supplier_form_uses_status_switch_and_normalizes_submitted_status(
    client, db_session
) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)

    _login(client, account="admin")

    new_page = client.get("/suppliers/new")
    assert new_page.status_code == 200
    new_html = new_page.get_data(as_text=True)
    assert "status-switch-card" in new_html
    assert 'data-business-status-label' in new_html
    assert 'data-business-status-switch' in new_html
    assert 'name="business_status" value="1"' in new_html
    assert 'id="business_status"' in new_html
    assert 'type="checkbox"' in new_html
    assert 'value="0"' in new_html
    assert "启用" in new_html
    assert 'form-select" id="business_status"' not in new_html

    edit_page = client.get("/suppliers/SUP1/edit")
    assert edit_page.status_code == 200
    edit_html = edit_page.get_data(as_text=True)
    assert "status-switch-card" in edit_html
    assert 'data-business-status-label' in edit_html
    assert 'data-business-status-switch' in edit_html
    assert 'name="business_status" value="1"' in edit_html
    assert 'type="checkbox"' in edit_html
    assert 'value="0"' in edit_html
    assert "checked" in edit_html

    checked_payload = MultiDict(
        [
            ("_method", "PATCH"),
            ("company_name", "Fresh Foods"),
            ("contact_person", "Lee"),
            ("contact_phone", "021-12345678"),
            ("address", "Shanghai"),
            ("business_status", "1"),
            ("business_status", "0"),
        ]
    )
    enabled = client.post("/suppliers/SUP1", data=checked_payload)
    assert enabled.status_code == 302
    db_session.expire_all()
    supplier = db_session.get(Supplier, "SUP1")
    assert supplier is not None
    assert supplier.business_status == BusinessStatus.ACTIVE.value

    disabled = client.post(
        "/suppliers/SUP1",
        data={
            "_method": "PATCH",
            "company_name": "Fresh Foods",
            "contact_person": "Lee",
            "contact_phone": "021-12345678",
            "address": "Shanghai",
            "business_status": str(BusinessStatus.DISABLED.value),
        },
    )
    assert disabled.status_code == 302
    db_session.expire_all()
    supplier = db_session.get(Supplier, "SUP1")
    assert supplier is not None
    assert supplier.business_status == BusinessStatus.DISABLED.value
    disable_log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "supplier.disable")
        .one_or_none()
    )
    assert disable_log is not None

    invalid = client.patch(
        "/suppliers/SUP1",
        json={
            "company_name": "Fresh Foods",
            "contact_person": "Lee",
            "contact_phone": "021-12345678",
            "address": "Shanghai",
            "business_status": "illegal",
        },
    )
    assert invalid.status_code == 400

    client.post("/logout")
    _login(client, account="warehouse")
    forbidden = client.patch(
        "/suppliers/SUP1",
        json={"business_status": str(BusinessStatus.ACTIVE.value)},
    )
    assert forbidden.status_code == 403


def test_supplier_disable_workflow_blocks_non_admin_and_new_inbound(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-SUP-DISABLE")

    _login(client, account="warehouse")
    warehouse_page = client.get("/suppliers")
    assert warehouse_page.status_code == 200
    assert b'value="disable"' not in warehouse_page.data
    forbidden = client.patch("/suppliers/SUP1", json={"action": "disable"})
    assert forbidden.status_code == 403

    client.post("/logout")
    _login(client, account="admin")
    admin_page = client.get("/suppliers")
    assert admin_page.status_code == 200
    assert b'value="disable"' in admin_page.data

    disabled = client.patch("/suppliers/SUP1", json={"action": "disable"})
    assert disabled.status_code == 200
    assert disabled.get_json()["status"] == "disabled"

    db_session.expire_all()
    supplier = db_session.get(Supplier, "SUP1")
    assert supplier is not None
    assert supplier.business_status == BusinessStatus.DISABLED.value
    disable_log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "supplier.disable")
        .one_or_none()
    )
    assert disable_log is not None

    client.post("/logout")
    _login(client, account="warehouse")
    inbound = client.post(
        "/inventory/inbound",
        json={"batch_id": "B-SUP-DISABLE", "quantity": "1.000"},
    )
    assert inbound.status_code == 409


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
            "unit_spec_quantity": "180",
            "unit_spec_unit": "g",
            "unit_package_unit": "杯",
            "retail_price": "6.50",
            "category": "Dairy",
        },
    )
    payload = created.get_json()
    assert created.status_code == 201
    assert payload["productId"].startswith("PRD")
    assert payload["productId"] != "PRD2"
    assert payload["status"] == "created"
    created_product = db_session.get(Product, payload["productId"])
    assert created_product is not None
    assert created_product.unit == "180g/杯"

    client.post("/logout")
    _login(client, account="cashier")
    forbidden = client.post(
        "/products",
        json={
            "product_id": "PRD3",
            "supplier_id": "SUP1",
            "product_name": "Juice",
            "unit_spec_quantity": "500",
            "unit_spec_unit": "ml",
            "unit_package_unit": "瓶",
            "retail_price": "8.50",
            "category": "Drinks",
        },
    )
    assert forbidden.status_code == 403


def test_product_edit_validates_master_data_and_batch_inputs(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    active_supplier = Supplier(
        supplier_id="SUP-A",
        company_name="Active Supplier",
        contact_person="Li",
        contact_phone="021-10000000",
        business_status=BusinessStatus.ACTIVE.value,
        address="Shanghai",
    )
    disabled_supplier = Supplier(
        supplier_id="SUP-X",
        company_name="Disabled Supplier",
        contact_person="Wang",
        contact_phone="021-20000000",
        business_status=BusinessStatus.DISABLED.value,
        address="Shanghai",
    )
    product = Product(
        product_id="S00001",
        supplier_id=active_supplier.supplier_id,
        product_name="Original Milk",
        unit="盒",
        retail_price=Decimal("12.50"),
        product_status=ProductStatus.ACTIVE.value,
        category="Dairy",
    )
    other_product = Product(
        product_id="S00002",
        supplier_id=active_supplier.supplier_id,
        product_name="Other Milk",
        unit="盒",
        retail_price=Decimal("10.00"),
        product_status=ProductStatus.ACTIVE.value,
        category="Dairy",
    )
    today = date.today()
    batch = ProductBatch(
        batch_id="B-S00001",
        product_id=product.product_id,
        manufacture_date=today - timedelta(days=3),
        expiry_date=today + timedelta(days=30),
        purchase_price=Decimal("8.00"),
        warehouse_stock=2,
        shelf_stock=1,
        shelf_location="A-01-01",
    )
    other_batch = ProductBatch(
        batch_id="B-OTHER",
        product_id=other_product.product_id,
        manufacture_date=today - timedelta(days=3),
        expiry_date=today + timedelta(days=30),
        purchase_price=Decimal("7.00"),
        warehouse_stock=1,
        shelf_stock=0,
    )
    db_session.add_all(
        [active_supplier, disabled_supplier, product, other_product, batch, other_batch]
    )
    db_session.commit()

    _login(client, account="warehouse")
    edit_page = client.get("/products/S00001/edit")
    assert edit_page.status_code == 200

    valid_payload = {
        "supplier_id": "SUP-A",
        "product_name": "Updated Milk",
        "unit": "盒",
        "retail_price": "13.00",
        "product_status": str(ProductStatus.ACTIVE.value),
        "category": "Fresh Dairy",
    }
    updated = client.patch("/products/S00001", json=valid_payload)
    assert updated.status_code == 200
    assert updated.get_json()["status"] == "updated"

    db_session.expire_all()
    refreshed_product = db_session.get(Product, "S00001")
    refreshed_batch = db_session.get(ProductBatch, "B-S00001")
    assert refreshed_product is not None
    assert refreshed_product.product_name == "Updated Milk"
    assert refreshed_product.category == "Fresh Dairy"
    # Batch must not be changed by product update
    assert refreshed_batch is not None
    assert refreshed_batch.warehouse_stock == 2
    assert refreshed_batch.shelf_stock == 1

    invalid_cases = [
        ({**valid_payload, "supplier_id": "NOPE", "product_name": "Should Not Save"}, 404),
        ({**valid_payload, "supplier_id": "SUP-X", "product_name": "Should Not Save"}, 409),
        ({**valid_payload, "retail_price": "-1.00", "product_name": "Should Not Save"}, 400),
        ({**valid_payload, "unit": "30个每箱", "product_name": "Should Not Save"}, 400),
    ]
    for payload, expected_status in invalid_cases:
        response = client.patch("/products/S00001", json=payload)
        assert response.status_code == expected_status
        db_session.expire_all()
        unchanged = db_session.get(Product, "S00001")
        assert unchanged is not None
        assert unchanged.product_name == "Updated Milk"


def test_product_list_supports_search_and_pagination(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    supplier = Supplier(
        supplier_id="SUP-PAGE",
        company_name="Paged Supplier",
        contact_person="Chen",
        contact_phone="021-30000000",
        business_status=BusinessStatus.ACTIVE.value,
        address="Shanghai",
    )
    db_session.add(supplier)
    for index in range(1, 23):
        category = "Snack" if index <= 21 else "Dairy"
        db_session.add(
            Product(
                product_id=f"P{index:04d}",
                supplier_id=supplier.supplier_id,
                product_name=f"{category} Product {index:04d}",
                unit="袋",
                retail_price=Decimal("5.00"),
                product_status=ProductStatus.ACTIVE.value,
                category=category,
            )
        )
    db_session.commit()

    _login(client, account="warehouse")
    response = client.get(
        "/products",
        query_string={"q": "Snack", "page": "99"},
        headers={"Accept": "application/json"},
    )
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["pagination"]["total"] == 21
    assert payload["pagination"]["page"] == 2
    assert payload["pagination"]["totalPages"] == 2
    assert [item["productId"] for item in payload["products"]] == ["P0021"]

    filtered = client.get(
        "/products",
        query_string={"q": "Snack 0020"},
        headers={"Accept": "application/json"},
    ).get_json()
    assert filtered["pagination"]["total"] == 1
    assert filtered["products"][0]["productId"] == "P0020"

    html_page = client.get("/products", query_string={"q": "Snack", "page": "2"})
    assert html_page.status_code == 200
    assert "第 2 / 2 页".encode() in html_page.data


def test_shelf_workbench_filters_and_batch_edit_page(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    supplier, _product = seed_product_graph(db_session)
    second_product = Product(
        product_id="PRD2",
        supplier_id=supplier.supplier_id,
        product_name="Yogurt",
        unit="杯",
        retail_price=Decimal("6.50"),
        product_status=ProductStatus.ACTIVE.value,
        category="Dairy",
    )
    db_session.add(second_product)
    db_session.commit()
    seed_batch(
        db_session,
        batch_id="B-SELLABLE",
        warehouse_stock="5.000",
        shelf_stock="3.000",
        shelf_location="A-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-WAREHOUSE",
        warehouse_stock="4.000",
        shelf_stock="0.000",
    )
    seed_batch(
        db_session,
        batch_id="B-OTHER",
        product_id="PRD2",
        warehouse_stock="0.000",
        shelf_stock="2.000",
        shelf_location="B-02-01",
    )

    _login(client, account="warehouse")

    by_batch = client.get("/shelf", query_string={"batch_id": "B-SELLABLE"})
    assert by_batch.status_code == 200
    by_batch_html = by_batch.get_data(as_text=True)
    assert "B-SELLABLE" in by_batch_html
    assert "B-WAREHOUSE" not in by_batch_html

    by_product = client.get("/shelf", query_string={"product_id": "PRD2"})
    assert by_product.status_code == 200
    by_product_html = by_product.get_data(as_text=True)
    assert "B-OTHER" in by_product_html
    assert "B-SELLABLE" not in by_product_html

    by_area = client.get("/shelf", query_string={"shelf_area": "A"})
    assert by_area.status_code == 200
    by_area_html = by_area.get_data(as_text=True)
    assert "B-SELLABLE" in by_area_html
    assert "B-OTHER" not in by_area_html

    by_area_and_shelf = client.get(
        "/shelf",
        query_string={"shelf_area": "B", "shelf_number": "02"},
    )
    assert by_area_and_shelf.status_code == 200
    by_area_and_shelf_html = by_area_and_shelf.get_data(as_text=True)
    assert "B-OTHER" in by_area_and_shelf_html
    assert "B-SELLABLE" not in by_area_and_shelf_html

    by_location_and_state = client.get(
        "/shelf",
        query_string={
            "shelf_area": "A",
            "shelf_number": "01",
            "shelf_level": "01",
            "state": "sellable",
            "selected_batch_id": "B-WAREHOUSE",
        },
    )
    assert by_location_and_state.status_code == 200
    html = by_location_and_state.get_data(as_text=True)
    assert "B-SELLABLE" in html
    assert "Milk" in html
    assert ">5<" in html
    assert ">3<" in html
    assert "A-01-01" in html
    assert "可售" in html
    assert 'href="/shelf/B-SELLABLE/edit?' in html
    assert "state=sellable" in html
    assert "selected_batch_id" not in html
    assert 'action="/shelf/putaway"' not in html
    assert 'action="/shelf/transfer"' not in html
    assert 'action="/shelf/remove"' not in html

    edit_page = client.get("/shelf/B-SELLABLE/edit")
    assert edit_page.status_code == 200
    edit_html = edit_page.get_data(as_text=True)
    assert "B-SELLABLE" in edit_html
    assert "Milk" in edit_html
    assert ">5<" in edit_html
    assert ">3<" in edit_html
    assert "A-01-01" in edit_html
    assert "可售" in edit_html
    assert 'href="/shelf"' in edit_html
    assert 'name="batch_id" value="B-SELLABLE"' in edit_html
    assert 'action="/shelf/putaway"' in edit_html
    assert 'action="/shelf/transfer"' in edit_html
    assert 'action="/shelf/remove"' in edit_html
    assert 'id="putaway_quantity" name="quantity" type="number" min="1" step="1"' in edit_html
    assert '<option value="unavailable">暂存不可售</option>' in edit_html

    unsellable = client.get("/shelf", query_string={"state": "unsellable", "show_unshelved": "1"})
    assert unsellable.status_code == 200
    unsellable_html = unsellable.get_data(as_text=True)
    assert "B-WAREHOUSE" in unsellable_html
    assert "B-SELLABLE" not in unsellable_html


def test_shelf_workbench_paginates_and_preserves_filters(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    for index in range(1, 23):
        seed_batch(
            db_session,
            batch_id=f"B-PAGEKEEP-{index:03d}",
            warehouse_stock="1",
            shelf_stock="1",
            shelf_location="A-01-01",
        )
    archived = seed_batch(
        db_session,
        batch_id="B-PAGEKEEP-023",
        warehouse_stock="1",
        shelf_stock="1",
        shelf_location="A-01-01",
    )
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")
    page = client.get(
        "/shelf",
        query_string={
            "batch_id": "PAGEKEEP",
            "product_id": "PRD1",
            "shelf_area": "A",
            "shelf_number": "01",
            "shelf_level": "01",
            "state": "sellable",
            "include_archived": "1",
            "page": "2",
        },
    )

    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "B-PAGEKEEP-021" in html
    assert "B-PAGEKEEP-022" in html
    assert "B-PAGEKEEP-023" in html
    assert "B-PAGEKEEP-001" not in html
    assert "B-PAGEKEEP-020" not in html
    assert "第 2 / 2 页" in html
    assert "上一页" in html
    assert "下一页" in html
    for expected_query in (
        "batch_id=PAGEKEEP",
        "product_id=PRD1",
        "shelf_area=A",
        "shelf_number=01",
        "shelf_level=01",
        "state=sellable",
        "include_archived=1",
        "page=1",
        "page=2",
    ):
        assert expected_query in html


def test_shelf_transfer_copy_explains_full_position_move(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-FULL-POSITION",
        warehouse_stock="0",
        shelf_stock="5",
        shelf_location="A-01-01",
    )

    _login(client, account="warehouse")
    page = client.get("/shelf/B-FULL-POSITION/edit")

    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "货架转移" in html
    assert "完整货架库存" in html
    assert "不支持部分转移" in html


def test_shelf_edit_page_renders_state_aware_layout_and_feedback_contract(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-SHELF-FULL",
        warehouse_stock="0",
        shelf_stock="48",
        shelf_location="A-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-SHELF-WAREHOUSE",
        warehouse_stock="5",
        shelf_stock="0",
    )

    _login(client, account="warehouse")

    full_page = client.get("/shelf/B-SHELF-FULL/edit")
    assert full_page.status_code == 200
    full_html = full_page.get_data(as_text=True)
    assert 'data-shelf-summary' in full_html
    assert 'data-shelf-feedback' in full_html
    assert "B-SHELF-FULL" in full_html
    assert "Milk" in full_html
    assert "仓库库存" in full_html
    assert "货架库存" in full_html
    assert "当前货位" in full_html
    assert "到期日" in full_html
    assert "可售" in full_html
    assert 'data-shelf-action-form="putaway"' in full_html
    assert 'data-shelf-action-form="transfer"' in full_html
    assert 'data-shelf-action-form="remove"' in full_html
    assert full_html.count("novalidate") == 3
    assert (
        'id="putaway_quantity" name="quantity" type="number" '
        'min="1" step="1" max="0"'
    ) in full_html
    assert "仓库库存为 0，无法上架。" in full_html
    assert 'data-shelf-action-submit="putaway"' in full_html
    assert 'data-shelf-action-submit="putaway" disabled' in full_html
    assert (
        'id="remove_quantity" name="quantity" type="number" '
        'min="1" step="1" max="48"'
    ) in full_html
    assert '<option value="A" selected>A</option>' in full_html
    assert '<option value="01" selected>01</option>' in full_html
    assert 'event.preventDefault()' in full_html
    assert "fetch(form.action" in full_html
    assert '"Accept": "application/json"' in full_html

    warehouse_page = client.get("/shelf/B-SHELF-WAREHOUSE/edit")
    assert warehouse_page.status_code == 200
    warehouse_html = warehouse_page.get_data(as_text=True)
    assert "未上架" in warehouse_html
    assert (
        'id="putaway_quantity" name="quantity" type="number" '
        'min="1" step="1" max="5"'
    ) in warehouse_html
    assert 'data-shelf-action-submit="putaway" disabled' not in warehouse_html
    assert "货架库存为 0，无法转移或下架。" in warehouse_html
    assert 'data-shelf-action-submit="transfer" disabled' in warehouse_html
    assert 'data-shelf-action-submit="remove" disabled' in warehouse_html
    assert (
        'id="remove_quantity" name="quantity" type="number" '
        'min="1" step="1" max="0"'
    ) in warehouse_html
    assert 'id="remove_reason" name="reason" data-required-when-unavailable' in warehouse_html


def test_shelf_action_form_errors_honor_accept_json(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-SHELF-ERROR",
        warehouse_stock="0",
        shelf_stock="3",
        shelf_location="A-01-01",
    )

    _login(client, account="warehouse")

    response = client.post(
        "/shelf/remove",
        data={
            "batch_id": "B-SHELF-ERROR",
            "quantity": "1",
            "target_status": "unavailable",
        },
        headers={"Accept": "application/json"},
    )

    assert response.status_code == 400
    assert response.is_json
    assert response.get_json()["error"] == "暂存不可售必须填写原因。"


def test_shelf_edit_transfer_shows_selected_location_occupancy(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    supplier, _product = seed_product_graph(db_session)
    db_session.add(
        Product(
            product_id="PRD-OCCUPIED",
            supplier_id=supplier.supplier_id,
            product_name="Yogurt",
            unit="杯",
            retail_price=Decimal("6.50"),
            product_status=ProductStatus.ACTIVE.value,
            category="Dairy",
        )
    )
    db_session.commit()
    seed_batch(
        db_session,
        batch_id="B-OCCUPIED-A",
        warehouse_stock="0",
        shelf_stock="3",
        shelf_location="A-01-01",
    )
    seed_batch(
        db_session,
        batch_id="B-OCCUPIED-B",
        product_id="PRD-OCCUPIED",
        warehouse_stock="0",
        shelf_stock="2",
        shelf_location="A-01-01",
    )

    _login(client, account="warehouse")

    response = client.get("/shelf/B-OCCUPIED-A/edit")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'data-shelf-occupancy-panel' in html
    assert 'data-shelf-occupancy-list' in html
    assert 'data-shelf-occupancy-empty' in html
    assert 'data-shelf-occupancy-location' in html
    assert 'data-shelf-occupancy-json' in html
    assert "所选货位占用" in html
    assert "空" in html
    assert '"A-01-01"' in html
    assert '"batchId": "B-OCCUPIED-A"' in html
    assert '"productName": "Milk"' in html
    assert '"batchId": "B-OCCUPIED-B"' in html
    assert '"productName": "Yogurt"' in html
    assert "renderShelfOccupancy" in html


def test_inventory_endpoints_enforce_roles_and_validate_payloads(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B001")

    _login(client, account="warehouse")

    inbound = client.post(
        "/inventory/inbound",
        json={"batch_id": "B001", "quantity": "10", "remark": "first inbound"},
    )
    inbound_payload = inbound.get_json()
    assert inbound.status_code == 201
    assert inbound_payload["recordId"].startswith("INB-")
    assert inbound_payload["batchId"] == "B001"
    assert inbound_payload["warehouseStock"] == "10"
    inbound_log = (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "stock.inbound")
        .order_by(SystemLog.log_id.desc())
        .first()
    )
    assert inbound_log is not None
    inbound_log_payload = json.loads(inbound_log.operation_description)
    assert inbound_log_payload["metadata"]["remark"] == "first inbound"
    assert (
        db_session.query(SystemLog)
        .filter(SystemLog.operation_type == "inventory.inbound_note")
        .count()
        == 0
    )

    revert = client.post(f"/inventory/inbound/{inbound_payload['recordId']}/revert", json={})
    revert_payload = revert.get_json()
    assert revert.status_code == 200
    assert revert_payload["status"] == "reverted"
    assert revert_payload["warehouseStock"] == "0"

    reinbound = client.post(
        "/inventory/inbound",
        json={"batch_id": "B001", "quantity": "4"},
    )
    assert reinbound.status_code == 201

    putaway = client.post(
        "/shelf/putaway",
        json={
            "batch_id": "B001",
            "quantity": "4",
            "shelf_area": "A",
            "shelf_number": "01",
            "shelf_level": "01",
        },
    )
    assert putaway.status_code == 200
    assert putaway.get_json()["location"] == "A-01-01"

    transfer = client.post(
        "/shelf/transfer",
        json={
            "batch_id": "B001",
            "shelf_area": "A",
            "shelf_number": "02",
            "shelf_level": "01",
        },
    )
    assert transfer.status_code == 200
    assert transfer.get_json()["location"] == "A-02-01"

    preview = client.get("/inventory/scrap/preview", query_string={"batch_id": "B001"})
    assert preview.status_code == 200
    assert preview.get_json()["batchId"] == "B001"

    scrap = client.post(
        "/inventory/scrap",
        json={
            "batch_id": "B001",
            "quantity": "1",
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
            "quantity": "3",
            "target_status": "warehouse",
            "reason": "temporary off-shelf",
        },
    )
    assert remove.status_code == 200
    assert remove.get_json()["status"] == "returned_to_warehouse"
    assert remove.get_json()["warehouseStock"] == "3"
    assert remove.get_json()["shelfStock"] == "0"

    putaway_again = client.post(
        "/shelf/putaway",
        json={
            "batch_id": "B001",
            "quantity": "1",
            "shelf_area": "A",
            "shelf_number": "03",
            "shelf_level": "01",
        },
    )
    assert putaway_again.status_code == 200

    unavailable = client.post(
        "/shelf/remove",
        json={
            "batch_id": "B001",
            "quantity": "1",
            "target_status": "unavailable",
            "reason": "quality check",
        },
    )
    assert unavailable.status_code == 200
    assert unavailable.get_json()["status"] == "held_unavailable"

    bad_scrap = client.post(
        "/inventory/scrap",
        json={
            "batch_id": "B001",
            "quantity": "1",
            "location": "truck",
            "reason": "invalid location",
        },
    )
    assert bad_scrap.status_code == 400

    bad_fraction = client.post(
        "/shelf/remove",
        json={
            "batch_id": "B001",
            "quantity": "1.500",
            "target_status": "warehouse",
            "reason": "fraction",
        },
    )
    assert bad_fraction.status_code == 400

    bad_location = client.post(
        "/shelf/transfer",
        json={
            "batch_id": "B001",
            "shelf_area": "Z",
            "shelf_number": "01",
            "shelf_level": "01",
        },
    )
    assert bad_location.status_code == 400

    missing_hold_reason = client.post(
        "/shelf/remove",
        json={"batch_id": "B001", "quantity": "1", "target_status": "unavailable"},
    )
    assert missing_hold_reason.status_code == 400

    client.post("/logout")
    _login(client, account="cashier")
    forbidden = client.post(
        "/inventory/inbound",
        json={"batch_id": "B001", "quantity": "1"},
    )
    assert forbidden.status_code == 403


def test_inbound_revert_rejects_repeated_reversal(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B010")

    _login(client, account="warehouse")
    inbound = client.post(
        "/inventory/inbound",
        json={"product_id": "PRD1", "quantity": "5"},
    )
    record_id = inbound.get_json()["recordId"]
    assert inbound.get_json()["batchId"] == "B010"

    first = client.post(f"/inventory/inbound/{record_id}/revert", json={})
    assert first.status_code == 200

    second = client.post(f"/inventory/inbound/{record_id}/revert", json={})
    assert second.status_code == 409

    db_session.expire_all()
    batch = db_session.get(ProductBatch, "B010")
    assert batch is not None
    assert batch.warehouse_stock == 0


# ---------------------------------------------------------------------------
# Phase 13 T101: Product update must not serve as a stock change entry point
# ---------------------------------------------------------------------------

def test_product_update_rejects_batch_stock_changes(client, db_session) -> None:
    """PATCH /products/{productId} must not change batch stock or create batches.

    After Phase 13 split, product update is exclusively for product master data.
    Submitting warehouse_stock, shelf_stock, or other batch fields via the
    product update endpoint must not alter batch records. Stock changes must
    go through /inventory/inbound, /shelf/putaway, etc.
    """
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    supplier = Supplier(
        supplier_id="SUP-INV-BND",
        company_name="Inv Boundary Supplier",
        contact_person="Li",
        contact_phone="021-80000000",
        business_status=BusinessStatus.ACTIVE.value,
        address="Shanghai",
    )
    product = Product(
        product_id="P-INV-BND-001",
        supplier_id=supplier.supplier_id,
        product_name="Inventory Boundary Milk",
        unit="盒",
        retail_price=Decimal("12.50"),
        product_status=ProductStatus.ACTIVE.value,
        category="Dairy",
    )
    today = date.today()
    existing_batch = ProductBatch(
        batch_id="B-INV-BND-001",
        product_id=product.product_id,
        manufacture_date=today - timedelta(days=3),
        expiry_date=today + timedelta(days=27),
        purchase_price=Decimal("8.00"),
        warehouse_stock=4,
        shelf_stock=2,
    )
    db_session.add_all([supplier, product, existing_batch])
    db_session.commit()

    _login(client, account="warehouse")

    # Submit batch stock fields via product update
    response = client.patch(
        f"/products/{product.product_id}",
        json={
            "product_name": "Updated Inv Boundary Milk",
            "batch_id": "B-INV-BND-001",
            "warehouse_stock": "999.000",
            "shelf_stock": "888.000",
            "purchase_price": "999.00",
        },
    )
    assert response.status_code == 200

    db_session.expire_all()

    # Product master data may be updated
    refreshed_product = db_session.get(Product, "P-INV-BND-001")
    assert refreshed_product is not None
    assert refreshed_product.product_name == "Updated Inv Boundary Milk"

    # But batch stock must be unchanged
    refreshed_batch = db_session.get(ProductBatch, "B-INV-BND-001")
    assert refreshed_batch is not None
    assert refreshed_batch.warehouse_stock == 4, \
        "Product update must not change warehouse_stock (stock changes go through inbound)"
    assert refreshed_batch.shelf_stock == 2, \
        "Product update must not change shelf_stock (stock changes go through shelf ops)"
    assert refreshed_batch.purchase_price == Decimal("8.00"), \
        "Product update must not change purchase_price (batch fields belong to batch edit)"


def test_product_create_without_batch_id_does_not_require_batch_payload(
    client, db_session,
) -> None:
    """POST /products with no batch_id must succeed without batch side effects.

    After Phase 13 split, product creation may optionally omit batch fields
    entirely. Creating a product without a batch should succeed and only
    create the product record.
    """
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)  # creates SUP1

    _login(client, account="warehouse")
    response = client.post(
        "/products",
        json={
            "product_id": "P-NO-BATCH",
            "supplier_id": "SUP1",
            "product_name": "No Batch Product",
            "unit_spec_unit": "g",
            "unit_spec_quantity": "500",
            "unit_package_unit": "瓶",
            "retail_price": "15.00",
            "category": "Beverages",
        },
    )
    assert response.status_code == 201
    payload = response.get_json()
    assert payload["productId"].startswith("PRD")
    assert payload["productId"] != "P-NO-BATCH"

    db_session.expire_all()
    product = db_session.get(Product, payload["productId"])
    assert product is not None
    assert product.product_name == "No Batch Product"


def test_inbound_rejects_batch_master_data_fields(client, db_session) -> None:
    """POST /inventory/inbound must reject batch creation/modification fields."""
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-INB-BOUND")
    _login(client, account="warehouse")

    batch_master_fields = [
        {"manufacture_date": "2026-01-01"},
        {"expiry_date": "2026-12-31"},
        {"purchase_price": "10.00"},
        {"shelf_location": "A-01-01"},
        {"warehouse_stock": "100"},
        {"shelf_stock": "50"},
        {"shelf_area": "A", "shelf_number": "01", "shelf_level": "01"},
        # camelCase variants
        {"manufactureDate": "2026-01-01"},
        {"expiryDate": "2026-12-31"},
        {"purchasePrice": "10.00"},
        {"shelfLocation": "A-01-01"},
        {"warehouseStock": "100"},
        {"shelfStock": "50"},
    ]

    for extra_field in batch_master_fields:
        payload = {"batch_id": "B-INB-BOUND", "quantity": "5", **extra_field}
        response = client.post("/inventory/inbound", json=payload)
        assert response.status_code == 400, (
            f"Inbound must reject payload with {list(extra_field.keys())}"
        )
        assert "批次主数据" in response.get_json()["error"]


def test_inventory_json_responses_use_integer_quantities(client, db_session) -> None:
    """All inventory JSON responses must render quantity fields as integers (no .000)."""
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-INT", warehouse_stock="10.000")

    _login(client, account="warehouse")

    inbound = client.post("/inventory/inbound", json={"batch_id": "B-INT", "quantity": "3"})
    assert inbound.status_code == 201
    inbound_json = inbound.get_json()
    assert "." not in inbound_json.get("warehouseStock", "")
    assert int(inbound_json["warehouseStock"]) == 13  # 10 + 3

    scrap_preview = client.get("/inventory/scrap/preview?batch_id=B-INT")
    assert scrap_preview.status_code == 200
    preview_json = scrap_preview.get_json()
    assert "." not in str(preview_json.get("warehouseStock", ""))
    assert "." not in str(preview_json.get("shelfStock", ""))

    putaway = client.post(
        "/shelf/putaway",
        json={
            "batch_id": "B-INT",
            "quantity": "2",
            "shelf_area": "A",
            "shelf_number": "01",
            "shelf_level": "01",
        },
    )
    assert putaway.status_code == 200
    putaway_json = putaway.get_json()
    assert "." not in putaway_json.get("warehouseStock", "")
    assert "." not in putaway_json.get("shelfStock", "")

    remove = client.post(
        "/shelf/remove",
        json={"batch_id": "B-INT", "quantity": "1", "target_status": "warehouse"},
    )
    assert remove.status_code == 200
    remove_json = remove.get_json()
    assert "." not in remove_json.get("warehouseStock", "")
    assert "." not in remove_json.get("shelfStock", "")

    # Shelf page renders HTML; integer display verified via scrapped response above


# ---------------------------------------------------------------------------
# Phase 22: BatchStatus filtering and write-path blocking
# ---------------------------------------------------------------------------


def test_inbound_batch_preview_rejects_archived_batches_and_returns_active_stock_context(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    active = seed_batch(
        db_session,
        batch_id="B-INB-PREVIEW-ACTIVE",
        warehouse_stock="7",
        shelf_stock="3",
        shelf_location="A-03-02",
    )
    archived = seed_batch(
        db_session,
        batch_id="B-INB-PREVIEW-ARCHIVED",
        warehouse_stock="0",
        shelf_stock="0",
    )
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")

    active_preview = client.get(
        "/inventory/inbound/batch-preview",
        query_string={"batch_id": "B-INB-PREVIEW-ACTIVE"},
    )
    assert active_preview.status_code == 200
    active_payload = active_preview.get_json()
    assert active_payload["manufactureDate"] == active.manufacture_date.isoformat()
    assert active_payload["expiryDate"] == active.expiry_date.isoformat()
    assert active_payload["warehouseStock"] == "7"
    assert active_payload["shelfStock"] == "3"
    assert active_payload["shelfLocation"] == "A-03-02"

    archived_preview = client.get(
        "/inventory/inbound/batch-preview",
        query_string={"batch_id": "B-INB-PREVIEW-ARCHIVED"},
    )
    assert archived_preview.status_code in {404, 409}
    assert "不存在或已归档" in archived_preview.get_json()["error"]


def test_inbound_and_scrap_pages_hide_archived_batches(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-ACTIVE-OPTION")
    archived = seed_batch(db_session, batch_id="B-ARCHIVED-OPTION")
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")
    inbound_html = client.get("/inventory/inbound").get_data(as_text=True)
    scrap_html = client.get("/inventory/scrap").get_data(as_text=True)

    assert "B-ACTIVE-OPTION" in inbound_html
    assert "B-ACTIVE-OPTION" in scrap_html
    assert "B-ARCHIVED-OPTION" not in inbound_html
    assert "B-ARCHIVED-OPTION" not in scrap_html
    assert 'value="B-ACTIVE-OPTION"' in inbound_html
    assert 'value="B-ACTIVE-OPTION"' in scrap_html
    assert 'value="B-ARCHIVED-OPTION"' not in inbound_html
    assert 'value="B-ARCHIVED-OPTION"' not in scrap_html


def test_archived_batch_cannot_be_used_for_inbound_or_scrap(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    archived = seed_batch(
        db_session,
        batch_id="B-ARCHIVED-WRITE",
        warehouse_stock="5",
        shelf_stock="0",
    )
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")
    inbound = client.post(
        "/inventory/inbound",
        json={"batch_id": "B-ARCHIVED-WRITE", "quantity": "1"},
    )
    scrap = client.post(
        "/inventory/scrap",
        json={
            "batch_id": "B-ARCHIVED-WRITE",
            "quantity": "1",
            "location": "warehouse",
            "reason": "expired",
        },
    )

    assert inbound.status_code == 409
    assert "已归档" in inbound.get_json()["error"]
    assert scrap.status_code == 409
    assert "已归档" in scrap.get_json()["error"]


def test_shelf_workbench_include_archived_switch_controls_archived_visibility(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="B-SHELF-ACTIVE",
        shelf_stock="1",
        shelf_location="A-01-01",
    )
    archived = seed_batch(
        db_session,
        batch_id="B-SHELF-ARCHIVED",
        shelf_stock="1",
        shelf_location="A-01-02",
    )
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")
    default_html = client.get("/shelf").get_data(as_text=True)
    include_html = client.get("/shelf", query_string={"include_archived": "1"}).get_data(
        as_text=True
    )

    assert "B-SHELF-ACTIVE" in default_html
    assert "B-SHELF-ARCHIVED" not in default_html
    assert "包含已完结" in default_html
    assert "B-SHELF-ARCHIVED" in include_html
    assert 'value="B-SHELF-ARCHIVED"' not in client.get(
        "/inventory/inbound"
    ).get_data(as_text=True)
    assert 'value="B-SHELF-ARCHIVED"' not in client.get(
        "/inventory/scrap"
    ).get_data(as_text=True)


def test_inventory_report_defaults_to_active_batches_and_can_include_archived(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-REPORT-ACTIVE", warehouse_stock="1")
    archived = seed_batch(db_session, batch_id="B-REPORT-ARCHIVED", warehouse_stock="1")
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")
    default_payload = client.get("/reports/inventory", headers={"Accept": "application/json"})
    include_payload = client.get(
        "/reports/inventory",
        query_string={"include_archived": "1"},
        headers={"Accept": "application/json"},
    )

    assert default_payload.status_code == 200
    assert [item["batchId"] for item in default_payload.get_json()["batches"]] == [
        "B-REPORT-ACTIVE"
    ]
    assert include_payload.status_code == 200
    assert {
        item["batchId"] for item in include_payload.get_json()["batches"]
    } == {"B-REPORT-ACTIVE", "B-REPORT-ARCHIVED"}


def test_inventory_report_batch_id_supports_fuzzy_search(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="BAT202605190001", warehouse_stock="1")
    seed_batch(db_session, batch_id="BAT202605190002", warehouse_stock="1")
    seed_batch(db_session, batch_id="LOT202605190003", warehouse_stock="1")
    db_session.commit()

    _login(client, account="warehouse")
    response = client.get(
        "/reports/inventory",
        query_string={"batch_id": "20260519"},
        headers={"Accept": "application/json"},
    )

    assert response.status_code == 200
    assert [item["batchId"] for item in response.get_json()["batches"]] == [
        "BAT202605190001",
        "BAT202605190002",
        "LOT202605190003",
    ]


def test_alerts_hide_archived_batches_and_show_them_after_restore(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    archived = seed_batch(
        db_session,
        batch_id="B-ALERT-ARCHIVED",
        shelf_stock="1",
        expiry_offset_days=-1,
    )
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")
    hidden = client.get("/alerts", headers={"Accept": "application/json"})
    assert hidden.status_code == 200
    assert hidden.get_json()["alerts"] == []

    restore = client.post("/products/PRD1/batches/B-ALERT-ARCHIVED/restore", json={})
    assert restore.status_code == 200
    visible = client.get("/alerts", headers={"Accept": "application/json"})
    assert visible.status_code == 200
    visible_alerts = visible.get_json()["alerts"]
    assert [item["productId"] for item in visible_alerts] == ["PRD1"]
    assert [item["batchId"] for item in visible_alerts[0]["expiryRiskBatches"]] == [
        "B-ALERT-ARCHIVED"
    ]
