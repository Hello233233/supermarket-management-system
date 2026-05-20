"""Contract tests for product master, batch master, and their page boundaries.

These tests assert the Phase 13 split where product edit ONLY handles product
master data, and batch create/edit use independent routes.

The tests are designed to FAIL initially because:
- The product edit page (form.html) still contains batch maintenance fields.
- The product list page (list.html) does not yet have batch action buttons.
- Product update (PATCH /products/{productId}) still accepts and applies batch fields.
- The independent batch CRUD routes do not exist yet (marked with @pytest.mark.skip).
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal

from app.models.enums import BusinessStatus, ProductStatus, StaffRole
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.models.supplier import Supplier
from tests.conftest import seed_batch, seed_product_graph, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


# ---------------------------------------------------------------------------
# Legacy test -- product form supplier select and unit builder
# ---------------------------------------------------------------------------

def test_product_form_uses_supplier_select_with_active_options(client, db_session) -> None:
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
        product_id="PRD-X",
        supplier_id=disabled_supplier.supplier_id,
        product_name="Legacy Product",
        unit="盒",
        retail_price=Decimal("12.50"),
        product_status=ProductStatus.ACTIVE.value,
        category="Legacy",
    )
    db_session.add_all([active_supplier, disabled_supplier, product])
    db_session.commit()

    _login(client, account="warehouse")

    new_page = client.get("/products/new")
    new_html = new_page.get_data(as_text=True)
    assert new_page.status_code == 200
    assert 'id="supplier_id" name="supplier_id"' in new_html
    assert 'id="unit_spec_quantity" name="unit_spec_quantity"' in new_html
    assert 'id="unit_package_unit" name="unit_package_unit"' in new_html
    assert 'name="unit" type="hidden"' in new_html
    # After Phase 13 split, new product page no longer has batch shelf selectors
    assert 'name="shelf_area"' not in new_html
    assert 'name="shelf_number"' not in new_html
    assert 'name="shelf_level"' not in new_html
    assert 'value="SUP-A"' in new_html
    assert "Active Supplier" in new_html
    assert 'value="SUP-X"' not in new_html

    edit_page = client.get("/products/PRD-X/edit")
    edit_html = edit_page.get_data(as_text=True)
    assert edit_page.status_code == 200
    assert 'value="SUP-X"' in edit_html
    assert "Disabled Supplier" in edit_html
    assert "已停用" in edit_html
    assert "不可用于新入库/新商品" in edit_html

    disabled_option_start = edit_html.index('value="SUP-X"')
    assert "selected" in edit_html[disabled_option_start : disabled_option_start + 120]


def test_new_product_page_shows_readonly_system_product_id(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    supplier = Supplier(
        supplier_id="SUP-A",
        company_name="Active Supplier",
        contact_person="Li",
        contact_phone="021-10000000",
        business_status=BusinessStatus.ACTIVE.value,
        address="Shanghai",
    )
    db_session.add(supplier)
    db_session.commit()

    _login(client, account="warehouse")

    page = client.get("/products/new")

    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert 'id="product_id"' in html
    assert 'name="product_id"' in html
    assert "system-readonly-field" in html
    assert "readonly" in html
    assert 'aria-readonly="true"' in html
    assert re.search(r'value="PRD\d{8}0001"', html)


# ---------------------------------------------------------------------------
# Phase 13 T101: Product edit page must NOT contain batch maintenance fields
# ---------------------------------------------------------------------------

class TestProductEditPageExcludesBatchFields:
    """GET /products/{productId}/edit must NOT contain batch maintenance fields.

    After Phase 13 split, the product edit page is only for product master data
    (supplier, status, name, unit, retail price, category). Batch fields must
    be managed through independent batch create/edit routes.
    """

    def test_product_edit_page_has_no_batch_id_field(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)
        seed_batch(db_session, batch_id="B-EDPG-001")

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/edit")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'name="batch_id"' not in html, \
            "Product edit page must not contain batch_id input"

    def test_product_edit_page_has_no_warehouse_stock_field(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/edit")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'name="warehouse_stock"' not in html, \
            "Product edit page must not contain warehouse_stock input"

    def test_product_edit_page_has_no_shelf_stock_field(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/edit")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'name="shelf_stock"' not in html, \
            "Product edit page must not contain shelf_stock input"

    def test_product_edit_page_has_no_manufacture_date_field(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/edit")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'name="manufacture_date"' not in html, \
            "Product edit page must not contain manufacture_date input"

    def test_product_edit_page_has_no_expiry_date_field(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/edit")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'name="expiry_date"' not in html, \
            "Product edit page must not contain expiry_date input"

    def test_product_edit_page_has_no_purchase_price_field(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/edit")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'name="purchase_price"' not in html, \
            "Product edit page must not contain purchase_price input"

    def test_product_edit_page_has_no_shelf_area_select(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/edit")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'name="shelf_area"' not in html, \
            "Product edit page must not contain shelf_area select"

    def test_product_edit_page_has_no_batch_maintenance_section(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/edit")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert "批次维护" not in html, \
            "Product edit page must not contain batch maintenance section heading"


# ---------------------------------------------------------------------------
# Phase 13 T101: Product list page must have batch action buttons
# ---------------------------------------------------------------------------

class TestProductListBatchActionButtons:
    """GET /products must have per-product-card and per-batch-row action buttons.

    After Phase 13 split, the product list page should show:
    - Per product card: "编辑商品" and "新增批次" actions
    - Per batch row: "编辑批次" action
    """

    def test_product_list_has_new_batch_button_per_product_card(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)
        seed_batch(db_session, batch_id="B-LIST-ACT-001")

        _login(client, account="warehouse")
        page = client.get("/products")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert "新增批次" in html, \
            "Product list must show '新增批次' action per product card"

    def test_product_list_has_new_batch_route_link(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get("/products")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        new_batch_url = f"/products/{product.product_id}/batches/new"
        assert new_batch_url in html, \
            f"Product list must link to batch create route {new_batch_url}"

    def test_product_list_has_edit_batch_button_per_batch_row(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)
        seed_batch(db_session, batch_id="B-LIST-EDIT-001")

        _login(client, account="warehouse")
        page = client.get("/products")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert "编辑批次" in html, \
            "Product list must show '编辑批次' action per batch row"

    def test_product_list_has_edit_batch_route_link(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)
        seed_batch(db_session, batch_id="B-LIST-EDIT-002")

        _login(client, account="warehouse")
        page = client.get("/products")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        edit_batch_url = (
            f"/products/{product.product_id}/batches/B-LIST-EDIT-002/edit"
        )
        assert edit_batch_url in html, \
            f"Product list must link to batch edit route {edit_batch_url}"

    def test_product_list_batch_edit_route_refers_to_correct_product(self, app, client, db_session):
        """Each batch row's edit link must include its own product_id and batch_id."""
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier = Supplier(
            supplier_id="SUP-MULTI",
            company_name="Multi Product Supplier",
            contact_person="Zhang",
            contact_phone="021-50000000",
            business_status=BusinessStatus.ACTIVE.value,
            address="Shanghai",
        )
        product_a = Product(
            product_id="P-MULTI-A",
            supplier_id=supplier.supplier_id,
            product_name="Product A",
            unit="盒",
            retail_price=Decimal("10.00"),
            product_status=ProductStatus.ACTIVE.value,
            category="CategoryA",
        )
        product_b = Product(
            product_id="P-MULTI-B",
            supplier_id=supplier.supplier_id,
            product_name="Product B",
            unit="袋",
            retail_price=Decimal("8.00"),
            product_status=ProductStatus.ACTIVE.value,
            category="CategoryB",
        )
        batch_a = ProductBatch(
            batch_id="B-MULTI-A",
            product_id=product_a.product_id,
            manufacture_date=date.today() - timedelta(days=5),
            expiry_date=date.today() + timedelta(days=25),
            purchase_price=Decimal("6.00"),
            warehouse_stock=1,
            shelf_stock=0,
        )
        batch_b = ProductBatch(
            batch_id="B-MULTI-B",
            product_id=product_b.product_id,
            manufacture_date=date.today() - timedelta(days=3),
            expiry_date=date.today() + timedelta(days=20),
            purchase_price=Decimal("5.00"),
            warehouse_stock=2,
            shelf_stock=0,
        )
        db_session.add_all([supplier, product_a, product_b, batch_a, batch_b])
        db_session.commit()

        _login(client, account="warehouse")
        page = client.get("/products")
        assert page.status_code == 200
        html = page.get_data(as_text=True)

        # Batch edit links must reference their own product
        edit_a_url = f"/products/{product_a.product_id}/batches/{batch_a.batch_id}/edit"
        edit_b_url = f"/products/{product_b.product_id}/batches/{batch_b.batch_id}/edit"
        assert edit_a_url in html, f"Product list must contain edit link {edit_a_url}"
        assert edit_b_url in html, f"Product list must contain edit link {edit_b_url}"

    def test_product_list_all_status_orders_active_products_before_inactive(
        self, app, client, db_session
    ):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier = Supplier(
            supplier_id="SUP-ORDER",
            company_name="Order Supplier",
            contact_person="Li",
            contact_phone="021-50000001",
            business_status=BusinessStatus.ACTIVE.value,
            address="Shanghai",
        )
        inactive_product = Product(
            product_id="A-INACTIVE-FIRST",
            supplier_id=supplier.supplier_id,
            product_name="Inactive Product",
            unit="盒",
            retail_price=Decimal("8.00"),
            product_status=ProductStatus.INACTIVE.value,
            category="Dairy",
        )
        active_product = Product(
            product_id="Z-ACTIVE-LAST",
            supplier_id=supplier.supplier_id,
            product_name="Active Product",
            unit="盒",
            retail_price=Decimal("9.00"),
            product_status=ProductStatus.ACTIVE.value,
            category="Dairy",
        )
        db_session.add_all([supplier, inactive_product, active_product])
        db_session.commit()

        _login(client, account="warehouse")
        page = client.get("/products", query_string={"status": "all"})

        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert html.index("Active Product") < html.index("Inactive Product")


# ---------------------------------------------------------------------------
# Phase 13 T101: New batch create page contract
# ---------------------------------------------------------------------------

class TestNewBatchCreatePage:
    """GET /products/{productId}/batches/new -- independent batch creation page.

    The new batch page must display parent product context and provide a batch
    creation form. It must NOT offer warehouse_stock or shelf_stock as editable
    fields (new batches default to stock=0).
    """

    def test_new_batch_page_shows_parent_product_context(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/batches/new")
        assert page.status_code == 200
        html = page.get_data(as_text=True)

        # Parent product info must be visible
        assert product.product_id in html
        assert product.product_name in html
        assert product.category in html
        assert product.supplier_id in html
        assert product.unit in html

    def test_new_batch_page_has_batch_creation_form_fields(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/batches/new")
        assert page.status_code == 200
        html = page.get_data(as_text=True)

        # Batch creation form fields must be present
        assert 'name="batch_id"' in html
        assert 'name="manufacture_date"' in html
        assert 'name="expiry_date"' in html
        assert 'name="purchase_price"' in html
        assert 'name="shelf_area"' not in html
        assert 'name="shelf_number"' not in html
        assert 'name="shelf_level"' not in html

    def test_new_batch_page_shows_readonly_system_batch_id(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/batches/new")
        assert page.status_code == 200
        html = page.get_data(as_text=True)

        assert 'id="batch_id"' in html
        assert 'name="batch_id"' in html
        assert "system-readonly-field" in html
        assert "readonly" in html
        assert 'aria-readonly="true"' in html
        assert re.search(r'value="BAT\d{8}0001"', html)

    def test_new_batch_page_has_no_stock_input_fields(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        page = client.get(f"/products/{product.product_id}/batches/new")
        assert page.status_code == 200
        html = page.get_data(as_text=True)

        assert 'name="warehouse_stock"' not in html, \
            "New batch page must not have editable warehouse_stock field"
        assert 'name="shelf_stock"' not in html, \
            "New batch page must not have editable shelf_stock field"

    def test_new_batch_page_requires_warehouse_or_admin_role(self, app, client, db_session):
        seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="cashier")
        page = client.get(f"/products/{product.product_id}/batches/new")
        assert page.status_code == 403


# ---------------------------------------------------------------------------
# Phase 13 T101: Batch edit page contract
# ---------------------------------------------------------------------------

class TestBatchEditPage:
    """GET /products/{productId}/batches/{batchId}/edit -- independent batch edit page.

    The batch edit page must pre-fill existing batch data, show batch_id as
    read-only, allow editing dates/price, show shelf location as read-only, and NOT expose
    warehouse_stock or shelf_stock as editable fields.
    """

    def test_batch_edit_page_prefills_existing_data(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)
        today = date.today()
        batch = ProductBatch(
            batch_id="B-EDIT-PG-001",
            product_id=product.product_id,
            manufacture_date=today - timedelta(days=10),
            expiry_date=today + timedelta(days=20),
            purchase_price=Decimal("9.50"),
            warehouse_stock=5,
            shelf_stock=3,
            shelf_location="A-01-03",
        )
        db_session.add(batch)
        db_session.commit()

        _login(client, account="warehouse")
        page = client.get(
            f"/products/{product.product_id}/batches/{batch.batch_id}/edit"
        )
        assert page.status_code == 200
        html = page.get_data(as_text=True)

        # Pre-filled data must appear
        assert "B-EDIT-PG-001" in html
        assert "A-01-03" in html

    def test_batch_edit_page_shows_batch_id_as_readonly(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)
        today = date.today()
        batch = ProductBatch(
            batch_id="B-EDIT-RO-001",
            product_id=product.product_id,
            manufacture_date=today - timedelta(days=5),
            expiry_date=today + timedelta(days=25),
            purchase_price=Decimal("7.00"),
            warehouse_stock=0,
            shelf_stock=0,
        )
        db_session.add(batch)
        db_session.commit()

        _login(client, account="warehouse")
        page = client.get(
            f"/products/{product.product_id}/batches/{batch.batch_id}/edit"
        )
        assert page.status_code == 200
        html = page.get_data(as_text=True)

        # batch_id must be displayed but NOT as an editable text input
        assert batch.batch_id in html
        # If read-only it might be plain text, a disabled input, or a hidden+display combo.
        # At minimum there must NOT be a writable text input for batch_id
        read_only_indicators = (
            'readonly' in html,
            'disabled' in html,
            'name="batch_id"' not in html,
        )
        assert any(read_only_indicators), \
            "batch_id must be read-only on the batch edit page"

    def test_batch_edit_page_allows_editing_dates_and_price_only(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)
        today = date.today()
        batch = ProductBatch(
            batch_id="B-EDIT-FLD-001",
            product_id=product.product_id,
            manufacture_date=today - timedelta(days=5),
            expiry_date=today + timedelta(days=25),
            purchase_price=Decimal("7.00"),
            warehouse_stock=0,
            shelf_stock=0,
        )
        db_session.add(batch)
        db_session.commit()

        _login(client, account="warehouse")
        page = client.get(
            f"/products/{product.product_id}/batches/{batch.batch_id}/edit"
        )
        assert page.status_code == 200
        html = page.get_data(as_text=True)

        # Editable fields must be present
        assert 'name="manufacture_date"' in html
        assert 'name="expiry_date"' in html
        assert 'name="purchase_price"' in html

        assert "当前货位" in html
        assert 'name="shelf_area"' not in html
        assert 'name="shelf_number"' not in html
        assert 'name="shelf_level"' not in html

    def test_batch_edit_page_has_no_stock_input_fields(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)
        today = date.today()
        batch = ProductBatch(
            batch_id="B-EDIT-NOSTK-001",
            product_id=product.product_id,
            manufacture_date=today - timedelta(days=5),
            expiry_date=today + timedelta(days=25),
            purchase_price=Decimal("7.00"),
            warehouse_stock=5,
            shelf_stock=3,
        )
        db_session.add(batch)
        db_session.commit()

        _login(client, account="warehouse")
        page = client.get(
            f"/products/{product.product_id}/batches/{batch.batch_id}/edit"
        )
        assert page.status_code == 200
        html = page.get_data(as_text=True)

        assert 'name="warehouse_stock"' not in html, \
            "Batch edit page must not have editable warehouse_stock field"
        assert 'name="shelf_stock"' not in html, \
            "Batch edit page must not have editable shelf_stock field"

    def test_batch_edit_page_requires_warehouse_or_admin_role(self, app, client, db_session):
        seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
        supplier, product = seed_product_graph(db_session)
        today = date.today()
        batch = ProductBatch(
            batch_id="B-EDIT-AUTH-001",
            product_id=product.product_id,
            manufacture_date=today - timedelta(days=5),
            expiry_date=today + timedelta(days=25),
            purchase_price=Decimal("7.00"),
            warehouse_stock=0,
            shelf_stock=0,
        )
        db_session.add(batch)
        db_session.commit()

        _login(client, account="cashier")
        page = client.get(
            f"/products/{product.product_id}/batches/{batch.batch_id}/edit"
        )
        assert page.status_code == 403


# ---------------------------------------------------------------------------
# Phase 13 T101: Batch create POST contract
# ---------------------------------------------------------------------------

class TestBatchCreatePost:
    """POST /products/{productId}/batches -- create a new batch for an existing product.

    Batch creation defaults warehouse_stock=0 and shelf_stock=0. Real stock
    quantities must come through /inventory/inbound.
    """

    def test_batch_create_defaults_stock_to_zero(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        today = date.today()
        response = client.post(
            f"/products/{product.product_id}/batches",
            json={
                "batch_id": "B-CREATE-001",
                "manufacture_date": today.isoformat(),
                "expiry_date": (today + timedelta(days=30)).isoformat(),
                "purchase_price": "10.00",
            },
        )
        assert response.status_code == 201
        payload = response.get_json()
        assert re.fullmatch(r"BAT\d{8}0001", payload["batchId"])

        db_session.expire_all()
        batch = db_session.get(ProductBatch, payload["batchId"])
        assert batch is not None
        assert batch.warehouse_stock == 0, \
            "New batch warehouse_stock must default to 0"
        assert batch.shelf_stock == 0, \
            "New batch shelf_stock must default to 0"

    def test_batch_create_rejects_shelf_location_fields(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        today = date.today()
        response = client.post(
            f"/products/{product.product_id}/batches",
            json={
                "manufacture_date": today.isoformat(),
                "expiry_date": (today + timedelta(days=30)).isoformat(),
                "purchase_price": "10.00",
                "shelf_area": "A",
                "shelf_number": "01",
                "shelf_level": "01",
            },
        )

        assert response.status_code == 400
        assert "货位只能通过货架作业维护" in response.get_json()["error"]

    def test_batch_create_fails_for_nonexistent_product(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)

        _login(client, account="warehouse")
        today = date.today()
        response = client.post(
            "/products/NONEXIST/batches",
            json={
                "batch_id": "B-FAIL-404",
                "manufacture_date": today.isoformat(),
                "expiry_date": (today + timedelta(days=30)).isoformat(),
                "purchase_price": "10.00",
            },
        )
        assert response.status_code == 404

    def test_batch_create_ignores_submitted_duplicate_batch_id(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)
        seed_batch(db_session, batch_id="B-DUP-CREATE")

        _login(client, account="warehouse")
        today = date.today()
        response = client.post(
            f"/products/{product.product_id}/batches",
            json={
                "batch_id": "B-DUP-CREATE",
                "manufacture_date": today.isoformat(),
                "expiry_date": (today + timedelta(days=30)).isoformat(),
                "purchase_price": "10.00",
            },
        )
        assert response.status_code == 201
        payload = response.get_json()
        assert re.fullmatch(r"BAT\d{8}0001", payload["batchId"])
        assert payload["batchId"] != "B-DUP-CREATE"

    def test_batch_create_enforces_roles(self, app, client, db_session):
        seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="cashier")
        today = date.today()
        response = client.post(
            f"/products/{product.product_id}/batches",
            json={
                "batch_id": "B-ROLE-001",
                "manufacture_date": today.isoformat(),
                "expiry_date": (today + timedelta(days=30)).isoformat(),
                "purchase_price": "10.00",
            },
        )
        assert response.status_code == 403

    def test_batch_create_validates_dates(self, app, client, db_session):
        """Manufacture date must not be later than expiry date."""
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        today = date.today()
        response = client.post(
            f"/products/{product.product_id}/batches",
            json={
                "batch_id": "B-BADDATE-001",
                "manufacture_date": (today + timedelta(days=30)).isoformat(),
                "expiry_date": today.isoformat(),
                "purchase_price": "10.00",
            },
        )
        assert response.status_code == 400

    def test_batch_create_validates_purchase_price_non_negative(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        today = date.today()
        response = client.post(
            f"/products/{product.product_id}/batches",
            json={
                "batch_id": "B-NEGPRICE-001",
                "manufacture_date": today.isoformat(),
                "expiry_date": (today + timedelta(days=30)).isoformat(),
                "purchase_price": "-5.00",
            },
        )
        assert response.status_code == 400

    def test_batch_create_ignores_stock_fields_if_submitted(self, app, client, db_session):
        """If stock fields are submitted, they must be ignored -- stock stays at 0."""
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier, product = seed_product_graph(db_session)

        _login(client, account="warehouse")
        today = date.today()
        response = client.post(
            f"/products/{product.product_id}/batches",
            json={
                "batch_id": "B-STKIGN-001",
                "manufacture_date": today.isoformat(),
                "expiry_date": (today + timedelta(days=30)).isoformat(),
                "purchase_price": "10.00",
                "warehouse_stock": "99.000",
                "shelf_stock": "99.000",
            },
        )
        # Should succeed but stock must be 0
        assert response.status_code == 201
        payload = response.get_json()

        db_session.expire_all()
        batch = db_session.get(ProductBatch, payload["batchId"])
        assert batch is not None
        assert batch.warehouse_stock == 0, \
            "warehouse_stock must be 0 even if submitted"
        assert batch.shelf_stock == 0, \
            "shelf_stock must be 0 even if submitted"


# ---------------------------------------------------------------------------
# Phase 13 T101: Product update must NOT create or modify batches
# ---------------------------------------------------------------------------

class TestProductUpdateDoesNotCreateOrModifyBatches:
    """PATCH /products/{productId} must NOT create or modify batches.

    After Phase 13 split, product update is exclusively for product master data.
    Submitting batch fields via product update must not create new batches or
    modify existing batch data.
    """

    def test_product_update_does_not_create_new_batch_from_batch_fields(
        self, app, client, db_session
    ):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier = Supplier(
            supplier_id="SUP-PUBND",
            company_name="PU Boundary Supplier",
            contact_person="Li",
            contact_phone="021-60000000",
            business_status=BusinessStatus.ACTIVE.value,
            address="Shanghai",
        )
        product = Product(
            product_id="P-PUBND-001",
            supplier_id=supplier.supplier_id,
            product_name="Boundary Milk",
            unit="盒",
            retail_price=Decimal("12.50"),
            product_status=ProductStatus.ACTIVE.value,
            category="Dairy",
        )
        db_session.add_all([supplier, product])
        db_session.commit()

        _login(client, account="warehouse")
        today = date.today()
        response = client.patch(
            f"/products/{product.product_id}",
            json={
                "product_name": "Updated Boundary Milk",
                "batch_id": "B-SHOULD-NOT-EXIST",
                "manufacture_date": today.isoformat(),
                "expiry_date": (today + timedelta(days=60)).isoformat(),
                "purchase_price": "15.00",
                "warehouse_stock": "50.000",
                "shelf_stock": "50.000",
                "shelf_area": "Z",
                "shelf_number": "99",
                "shelf_level": "99",
            },
        )
        assert response.status_code == 200

        db_session.expire_all()

        # Product master data may be updated
        refreshed_product = db_session.get(Product, "P-PUBND-001")
        assert refreshed_product is not None
        assert refreshed_product.product_name == "Updated Boundary Milk"

        # But batch must NOT have been created
        new_batch = db_session.get(ProductBatch, "B-SHOULD-NOT-EXIST")
        assert new_batch is None, \
            "Product update must not create a new batch from batch fields"

    def test_product_update_does_not_modify_existing_batch_stock(
        self, app, client, db_session
    ):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier = Supplier(
            supplier_id="SUP-PUBND2",
            company_name="PU Boundary Supplier 2",
            contact_person="Wang",
            contact_phone="021-70000000",
            business_status=BusinessStatus.ACTIVE.value,
            address="Shanghai",
        )
        product = Product(
            product_id="P-PUBND-002",
            supplier_id=supplier.supplier_id,
            product_name="Boundary Yogurt",
            unit="杯",
            retail_price=Decimal("6.50"),
            product_status=ProductStatus.ACTIVE.value,
            category="Dairy",
        )
        today = date.today()
        existing_batch = ProductBatch(
            batch_id="B-PUBND-EXIST",
            product_id=product.product_id,
            manufacture_date=today - timedelta(days=5),
            expiry_date=today + timedelta(days=25),
            purchase_price=Decimal("4.00"),
            warehouse_stock=10,
            shelf_stock=5,
            shelf_location="A-01-01",
        )
        db_session.add_all([supplier, product, existing_batch])
        db_session.commit()

        _login(client, account="warehouse")

        # Submit batch fields via product update
        response = client.patch(
            f"/products/{product.product_id}",
            json={
                "product_name": "Updated Boundary Yogurt",
                "batch_id": "B-PUBND-EXIST",
                "warehouse_stock": "99.000",
                "shelf_stock": "77.000",
                "purchase_price": "99.00",
                "manufacture_date": (today + timedelta(days=10)).isoformat(),
                "expiry_date": today.isoformat(),
                "shelf_area": "X",
                "shelf_number": "99",
                "shelf_level": "99",
            },
        )
        assert response.status_code == 200

        db_session.expire_all()

        # Product master data may be updated
        refreshed_product = db_session.get(Product, "P-PUBND-002")
        assert refreshed_product is not None
        assert refreshed_product.product_name == "Updated Boundary Yogurt"

        # Existing batch must be unchanged
        refreshed_batch = db_session.get(ProductBatch, "B-PUBND-EXIST")
        assert refreshed_batch is not None
        assert refreshed_batch.warehouse_stock == 10, \
            "Product update must not change warehouse_stock"
        assert refreshed_batch.shelf_stock == 5, \
            "Product update must not change shelf_stock"
        assert refreshed_batch.purchase_price == Decimal("4.00"), \
            "Product update must not change purchase_price"
        assert refreshed_batch.shelf_location == "A-01-01", \
            "Product update must not change shelf_location"
        assert refreshed_batch.manufacture_date == today - timedelta(days=5), \
            "Product update must not change manufacture_date"
        assert refreshed_batch.expiry_date == today + timedelta(days=25), \
            "Product update must not change expiry_date"


# ---------------------------------------------------------------------------
# Phase 19: Batch QR label API
# ---------------------------------------------------------------------------

class TestBatchQrApi:
    """GET /products/{productId}/batches/{batchId}/qr returns a base64 PNG Data URI."""

    def test_get_batch_qr_returns_data_uri(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier = Supplier(
            supplier_id="SUP-QR",
            company_name="QR Supplier",
            contact_person="Li",
            contact_phone="021-70000000",
            business_status=BusinessStatus.ACTIVE.value,
            address="Shanghai",
        )
        product = Product(
            product_id="P-QR-001",
            supplier_id=supplier.supplier_id,
            product_name="QR Milk",
            unit="盒",
            retail_price=Decimal("6.00"),
            product_status=ProductStatus.ACTIVE.value,
            category="Dairy",
        )
        batch = ProductBatch(
            batch_id="B-QR-001",
            product_id=product.product_id,
            manufacture_date=date.today() - timedelta(days=7),
            expiry_date=date.today() + timedelta(days=30),
            purchase_price=Decimal("5.00"),
            warehouse_stock=0,
            shelf_stock=0,
        )
        db_session.add_all([supplier, product, batch])
        db_session.commit()

        _login(client, account="warehouse")
        response = client.get(f"/products/{product.product_id}/batches/{batch.batch_id}/qr")
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["batchId"] == "B-QR-001"
        assert payload["productId"] == "P-QR-001"
        assert payload["qrLabel"].startswith("data:image/png;base64,")
        assert len(payload["qrLabel"]) > len("data:image/png;base64,")

    def test_get_batch_qr_requires_admin_or_warehouse(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
        supplier = Supplier(
            supplier_id="SUP-QR2",
            company_name="QR2 Supplier",
            contact_person="Li",
            contact_phone="021-70000001",
            business_status=BusinessStatus.ACTIVE.value,
            address="Shanghai",
        )
        product = Product(
            product_id="P-QR-002",
            supplier_id=supplier.supplier_id,
            product_name="QR Juice",
            unit="瓶",
            retail_price=Decimal("8.00"),
            product_status=ProductStatus.ACTIVE.value,
            category="Drinks",
        )
        batch = ProductBatch(
            batch_id="B-QR-002",
            product_id=product.product_id,
            manufacture_date=date.today() - timedelta(days=7),
            expiry_date=date.today() + timedelta(days=30),
            purchase_price=Decimal("6.00"),
            warehouse_stock=0,
            shelf_stock=0,
        )
        db_session.add_all([supplier, product, batch])
        db_session.commit()

        # Unauthorized — not logged in
        unauth = client.get(f"/products/{product.product_id}/batches/{batch.batch_id}/qr")
        assert unauth.status_code == 302

        # Forbidden — cashier role
        _login(client, account="cashier")
        forbidden = client.get(f"/products/{product.product_id}/batches/{batch.batch_id}/qr")
        assert forbidden.status_code == 403

    def test_get_batch_qr_batch_not_found_returns_404(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier = Supplier(
            supplier_id="SUP-QR3",
            company_name="QR3 Supplier",
            contact_person="Li",
            contact_phone="021-70000002",
            business_status=BusinessStatus.ACTIVE.value,
            address="Shanghai",
        )
        product = Product(
            product_id="P-QR-003",
            supplier_id=supplier.supplier_id,
            product_name="QR Bread",
            unit="袋",
            retail_price=Decimal("5.00"),
            product_status=ProductStatus.ACTIVE.value,
            category="Bakery",
        )
        db_session.add_all([supplier, product])
        db_session.commit()

        _login(client, account="warehouse")
        response = client.get(f"/products/{product.product_id}/batches/B-NOT-EXIST/qr")
        assert response.status_code == 404

    def test_get_batch_qr_batch_not_belong_to_product_returns_409(self, app, client, db_session):
        seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
        supplier = Supplier(
            supplier_id="SUP-QR4",
            company_name="QR4 Supplier",
            contact_person="Li",
            contact_phone="021-70000003",
            business_status=BusinessStatus.ACTIVE.value,
            address="Shanghai",
        )
        product_a = Product(
            product_id="P-QR-A",
            supplier_id=supplier.supplier_id,
            product_name="Product A",
            unit="个",
            retail_price=Decimal("10.00"),
            product_status=ProductStatus.ACTIVE.value,
            category="General",
        )
        product_b = Product(
            product_id="P-QR-B",
            supplier_id=supplier.supplier_id,
            product_name="Product B",
            unit="个",
            retail_price=Decimal("20.00"),
            product_status=ProductStatus.ACTIVE.value,
            category="General",
        )
        batch_a = ProductBatch(
            batch_id="B-QR-A",
            product_id=product_a.product_id,
            manufacture_date=date.today() - timedelta(days=7),
            expiry_date=date.today() + timedelta(days=30),
            purchase_price=Decimal("8.00"),
            warehouse_stock=0,
            shelf_stock=0,
        )
        batch_b = ProductBatch(
            batch_id="B-QR-B",
            product_id=product_b.product_id,
            manufacture_date=date.today() - timedelta(days=7),
            expiry_date=date.today() + timedelta(days=30),
            purchase_price=Decimal("15.00"),
            warehouse_stock=0,
            shelf_stock=0,
        )
        db_session.add_all([supplier, product_a, product_b, batch_a, batch_b])
        db_session.commit()

        _login(client, account="warehouse")
        # Request B-QR-B under P-QR-A (batch belongs to product_b, not product_a)
        response = client.get(f"/products/{product_a.product_id}/batches/{batch_b.batch_id}/qr")
        assert response.status_code == 409


# ---------------------------------------------------------------------------
# Phase 22: BatchStatus archive/restore contracts
# ---------------------------------------------------------------------------


def test_archive_batch_endpoint_marks_zero_stock_batch_archived(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(db_session, batch_id="B-ARCHIVE-API", warehouse_stock="0", shelf_stock="0")

    _login(client, account="warehouse")
    response = client.post(
        f"/products/{product.product_id}/batches/{batch.batch_id}/archive",
        json={},
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "archived"
    db_session.expire_all()
    archived = db_session.get(ProductBatch, "B-ARCHIVE-API")
    assert archived is not None
    assert archived.batch_status == 0


def test_archive_batch_endpoint_rejects_non_zero_stock(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(db_session, batch_id="B-ARCHIVE-BLOCK", warehouse_stock="2", shelf_stock="1")

    _login(client, account="warehouse")
    response = client.post(
        f"/products/{product.product_id}/batches/{batch.batch_id}/archive",
        json={},
    )

    assert response.status_code == 409
    assert "批次仍有库存" in response.get_json()["error"]
    assert "当前仓库 2 + 货架 1 = 3" in response.get_json()["error"]


def test_restore_batch_endpoint_marks_archived_batch_active(client, db_session) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(db_session, batch_id="B-RESTORE-API")
    batch.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")
    response = client.post(
        f"/products/{product.product_id}/batches/{batch.batch_id}/restore",
        json={},
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "active"
    db_session.expire_all()
    restored = db_session.get(ProductBatch, "B-RESTORE-API")
    assert restored is not None
    assert restored.batch_status == 1


def test_product_list_hides_archived_batches_unless_show_archived_enabled(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    _supplier, _product = seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-ACTIVE-LIST")
    archived = seed_batch(db_session, batch_id="B-ARCHIVED-LIST")
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")
    default_page = client.get("/products")
    default_html = default_page.get_data(as_text=True)
    assert default_page.status_code == 200
    assert "B-ACTIVE-LIST" in default_html
    assert "B-ARCHIVED-LIST" not in default_html
    assert "显示已完结" in default_html

    archived_page = client.get("/products", query_string={"show_archived": "1"})
    archived_html = archived_page.get_data(as_text=True)
    assert archived_page.status_code == 200
    assert "B-ARCHIVED-LIST" in archived_html
    assert "恢复活跃" in archived_html


def test_product_list_shows_archive_button_only_for_active_zero_stock_batches(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    _supplier, _product = seed_product_graph(db_session)
    zero = seed_batch(db_session, batch_id="B-ZERO-ACTION", warehouse_stock="0", shelf_stock="0")
    non_zero = seed_batch(
        db_session,
        batch_id="B-NONZERO-ACTION",
        warehouse_stock="1",
        shelf_stock="0",
    )
    archived = seed_batch(db_session, batch_id="B-ARCHIVED-ACTION")
    archived.batch_status = 0
    db_session.commit()

    _login(client, account="warehouse")
    page = client.get("/products", query_string={"show_archived": "1"})
    html = page.get_data(as_text=True)

    assert page.status_code == 200
    assert f"/products/{zero.product_id}/batches/{zero.batch_id}/archive" in html
    assert f"/products/{non_zero.product_id}/batches/{non_zero.batch_id}/archive" not in html
    assert f"/products/{archived.product_id}/batches/{archived.batch_id}/restore" in html
