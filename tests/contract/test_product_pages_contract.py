from __future__ import annotations

from decimal import Decimal

from app.models.enums import BusinessStatus, ProductStatus, StaffRole
from app.models.product import Product
from app.models.supplier import Supplier
from tests.conftest import seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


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
    assert 'id="batch_shelf_area" name="shelf_area"' in new_html
    assert 'id="batch_shelf_number" name="shelf_number"' in new_html
    assert 'id="batch_shelf_level" name="shelf_level"' in new_html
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
