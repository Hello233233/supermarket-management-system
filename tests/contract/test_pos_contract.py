from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from app.models.enums import BusinessStatus, ProductStatus, PromotionType, StaffRole
from app.models.member import Member
from app.models.order import Order
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.models.promotion import PromotionRelation
from app.models.supplier import Supplier
from tests.conftest import seed_batch, seed_member, seed_product_graph, seed_promotion, seed_staff

POS_SCRIPT = Path("app/static/js/pos.js")
CHECKOUT_RESULT_TEMPLATE = Path("app/templates/pos/checkout_result.html")


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


def test_pos_page_exposes_quantity_stepper_and_tab_scoped_draft_contract(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)

    _login(client, account="cashier")

    page = client.get("/pos")
    assert page.status_code == 200
    assert "/static/js/pos.js" in page.get_data(as_text=True)

    script = POS_SCRIPT.read_text(encoding="utf-8")
    assert 'data-role="quantity-decrement"' in script
    assert 'data-role="quantity-increment"' in script
    assert 'data-role="quantity"' in script
    assert 'type="number"' in script
    assert "sessionStorage" in script
    assert "saveDraftCart" in script
    assert "restoreDraftCart" in script
    assert "clearDraftCart" in script
    assert "function escapeHtml" in script
    assert "escapeHtml(item.productName)" in script
    assert "escapeHtml(resolved.productName)" in script

    save_match = re.search(r"function saveDraftCart\(\) \{(?P<body>.*?)\n  \}", script, re.S)
    assert save_match is not None
    save_body = save_match.group("body")
    assert "batchId" in save_body
    assert "quantity" in save_body
    assert "member" not in save_body.lower()

    restore_match = re.search(
        r"async function restoreDraftCart\(\) \{(?P<body>.*?)\n  \}",
        script,
        re.S,
    )
    assert restore_match is not None
    restore_body = restore_match.group("body")
    assert "fetchBatch" in restore_body
    assert "Number.isInteger" in restore_body
    assert "shelfStock" in restore_body


def test_pos_endpoints_enforce_roles_and_return_contract_shapes(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-EARLY", shelf_stock="5.000", expiry_offset_days=5)
    seed_batch(db_session, batch_id="B-LATE", shelf_stock="8.000", expiry_offset_days=20)
    seed_member(db_session, member_id="M001", member_phone="13912345678", member_level="gold")
    seed_promotion(
        db_session,
        strategy_id="PROMO-PROD",
        strategy_name="Milk 10% off",
        discount_type=PromotionType.DISCOUNT.value,
        discount_value="0.10",
        product_id="PRD1",
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-ORDER",
        strategy_name="Spend 20 save 5",
        discount_type=PromotionType.REDUCTION.value,
        discount_value="5.00",
        threshold_amount="20.00",
    )

    _login(client, account="cashier")

    page = client.get("/pos")
    assert page.status_code == 200

    products = client.get("/api/pos/products", query_string={"product_id": "PRD1"})
    product_payload = products.get_json()
    assert products.status_code == 200
    assert product_payload["productId"] == "PRD1"
    assert product_payload["defaultBatchId"] == "B-EARLY"
    assert [item["batchId"] for item in product_payload["batches"]] == ["B-EARLY", "B-LATE"]

    batch_response = client.get("/api/pos/batches/B-LATE")
    batch_payload = batch_response.get_json()
    assert batch_response.status_code == 200
    assert batch_payload["batchId"] == "B-LATE"
    assert batch_payload["productId"] == "PRD1"
    assert batch_payload["sellable"] is True

    member_response = client.get(
        "/api/members/search",
        query_string={"phone": "13912345678"},
    )
    member_payload = member_response.get_json()
    assert member_response.status_code == 200
    assert member_payload["memberId"] == "M001"
    assert member_payload["memberLevel"] == "gold"

    active_promotions = client.get("/promotions/active")
    promotion_payload = active_promotions.get_json()
    assert active_promotions.status_code == 200
    assert {item["strategyId"] for item in promotion_payload["promotions"]} == {
        "PROMO-PROD",
        "PROMO-ORDER",
    }

    checkout = client.post(
        "/api/pos/checkout",
        json={
            "member_id": "M001",
            "items": [
                {"batch_id": "B-EARLY", "quantity": "1.000"},
                {"batch_id": "B-LATE", "quantity": "1.000"},
            ],
        },
    )
    checkout_payload = checkout.get_json()
    assert checkout.status_code == 201
    assert checkout_payload["orderId"].startswith("ORD")
    assert checkout_payload["memberId"] == "M001"
    assert checkout_payload["totals"]["totalAmount"] == "25.00"
    assert checkout_payload["totals"]["discountAmount"] == "7.50"
    assert checkout_payload["totals"]["actualAmount"] == "17.50"
    assert len(checkout_payload["items"]) == 2
    assert {item["batchId"] for item in checkout_payload["items"]} == {"B-EARLY", "B-LATE"}
    assert {item["strategyId"] for item in checkout_payload["appliedPromotions"]} == {
        "PROMO-PROD",
        "PROMO-ORDER",
    }

    client.post("/logout")
    _login(client, account="warehouse")

    forbidden = client.get("/api/pos/products", query_string={"product_id": "PRD1"})
    assert forbidden.status_code == 403


def test_pos_generated_lookup_ids_accept_values_without_manual_prefix(client, db_session) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    supplier = Supplier(
        supplier_id="SUP-PREFIX",
        company_name="Prefix Supplier",
        contact_person="Li",
        contact_phone="021-10000000",
        business_status=BusinessStatus.ACTIVE.value,
        address="Shanghai",
    )
    product = Product(
        product_id="PRD202605260001",
        supplier_id=supplier.supplier_id,
        product_name="Generated Product",
        unit="盒",
        retail_price=Decimal("12.50"),
        product_status=ProductStatus.ACTIVE.value,
        category="Dairy",
    )
    batch = ProductBatch(
        batch_id="BAT202605260001",
        product_id=product.product_id,
        manufacture_date=date.today() - timedelta(days=1),
        expiry_date=date.today() + timedelta(days=30),
        purchase_price=Decimal("8.00"),
        warehouse_stock=0,
        shelf_stock=5,
        shelf_location="A-01-01",
    )
    db_session.add_all([supplier, product, batch])
    db_session.commit()

    _login(client, account="cashier")

    product_response = client.get(
        "/api/pos/products",
        query_string={"product_id": "202605260001"},
    )
    assert product_response.status_code == 200
    product_payload = product_response.get_json()
    assert product_payload["productId"] == "PRD202605260001"
    assert product_payload["defaultBatchId"] == "BAT202605260001"

    batch_response = client.get("/api/pos/batches/202605260001")
    assert batch_response.status_code == 200
    batch_payload = batch_response.get_json()
    assert batch_payload["batchId"] == "BAT202605260001"
    assert batch_payload["productId"] == "PRD202605260001"


def test_pos_product_lookup_keeps_candidates_and_direct_adds_default_batch(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="C247A", account="cashier247a", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-FEFO-EARLY", shelf_stock="3", expiry_offset_days=2)
    seed_batch(db_session, batch_id="B-FEFO-LATE", shelf_stock="3", expiry_offset_days=20)

    _login(client, account="cashier247a")
    response = client.get("/api/pos/products", query_string={"product_id": "PRD1"})
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["defaultBatchId"] == "B-FEFO-EARLY"
    assert [item["batchId"] for item in payload["batches"]] == [
        "B-FEFO-EARLY",
        "B-FEFO-LATE",
    ]

    script = POS_SCRIPT.read_text(encoding="utf-8")
    lookup_start = script.index("async function lookupProduct()")
    lookup_end = script.index("async function fetchBatch", lookup_start)
    lookup_body = script[lookup_start:lookup_end]
    assert "renderCandidates(payload)" in lookup_body
    assert "defaultBatchId" in lookup_body
    assert "addBatchToCart" in lookup_body
    assert "payload.batches.find" in lookup_body


def test_pos_script_refreshes_server_stock_before_quantity_change_and_checkout() -> None:
    script = POS_SCRIPT.read_text(encoding="utf-8")

    adjust_start = script.index("async function adjustCartQuantity(batchId, delta)")
    adjust_end = script.index("async function lookupProduct", adjust_start)
    adjust_body = script[adjust_start:adjust_end]
    assert re.search(r"async function adjustCartQuantity\(\s*batchId,\s*delta\s*\)", adjust_body)
    assert re.search(r"await\s+fetchBatch\(\s*batchId\s*\)", adjust_body)
    assert re.search(r"item\.shelfStock\s*=", adjust_body)
    assert adjust_body.index("await fetchBatch") < adjust_body.index("state.cart.set")

    submit_start = script.index("async function submitCheckout()")
    submit_end = script.index("document.addEventListener", submit_start)
    submit_body = script[submit_start:submit_end]
    assert re.search(r"await\s+fetchBatch\(", submit_body)
    assert re.search(r"item\.shelfStock\s*=", submit_body)
    assert submit_body.index("await fetchBatch") < submit_body.index(
        "requestJson(config.checkoutUrl"
    )


def test_pos_page_exposes_clear_cart_action_and_script_clears_visible_cart(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="C247B", account="cashier247b", role=StaffRole.CASHIER.value)

    _login(client, account="cashier247b")
    page = client.get("/pos")
    html = page.get_data(as_text=True)
    script = POS_SCRIPT.read_text(encoding="utf-8")

    assert page.status_code == 200
    assert 'data-action="clear-cart"' in html
    assert 'trigger.dataset.action === "clear-cart"' in script
    clear_start = script.index('trigger.dataset.action === "clear-cart"')
    clear_end = script.index('} else if (trigger.dataset.action ===', clear_start + 1)
    clear_branch = script[clear_start:clear_end]
    assert "state.cart.clear()" in clear_branch
    assert "state.member = null" not in clear_branch
    assert "clearDraftCart()" in clear_branch
    assert "renderCart()" in clear_branch
    assert "refreshPreview()" in clear_branch


def test_pos_page_exposes_clear_member_action_without_clearing_cart(client, db_session) -> None:
    seed_staff(db_session, staff_id="C248", account="cashier248", role=StaffRole.CASHIER.value)

    _login(client, account="cashier248")
    page = client.get("/pos")
    html = page.get_data(as_text=True)
    script = POS_SCRIPT.read_text(encoding="utf-8")

    assert page.status_code == 200
    assert 'data-action="clear-member"' in html
    assert re.search(
        r'<div class="member-chip" data-member-chip>[\s\S]*'
        r'<div class="member-chip__content" data-member-content>[\s\S]*'
        r'data-action="clear-member"[\s\S]*data-clear-member',
        html,
    )
    assert "function clearMember()" in script

    clear_member_function_start = script.index("function clearMember()")
    clear_member_function_end = script.index("function addBatchToCart", clear_member_function_start)
    clear_member_function = script[clear_member_function_start:clear_member_function_end]
    assert "state.member = null" in clear_member_function
    assert "state.cart.clear()" not in clear_member_function
    assert "refreshPreview()" in clear_member_function
    assert "focusBatchInput()" in clear_member_function

    clear_member_start = script.index('trigger.dataset.action === "clear-member"')
    clear_member_end = script.index(
        '} else if (trigger.dataset.action ===',
        clear_member_start + 1,
    )
    clear_member_branch = script[clear_member_start:clear_member_end]
    assert "clearMember()" in clear_member_branch


def test_pos_hid_scan_contract_uses_batch_id_enter_and_qr_payload(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(
        db_session,
        batch_id="BAT202605260123",
        shelf_stock="2",
        expiry_offset_days=30,
        shelf_location="A-01-01",
    )

    _login(client, account="admin")

    page = client.get("/pos")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert 'data-scan-input' in html
    assert 'id="batch-id"' in html

    qr_response = client.get(f"/products/{product.product_id}/batches/{batch.batch_id}/qr")
    qr_payload = qr_response.get_json()
    assert qr_response.status_code == 200
    assert qr_payload["batchId"] == batch.batch_id
    assert qr_payload["qrLabel"].startswith("data:image/png;base64,")

    batch_lookup = client.get(f"/api/pos/batches/{batch.batch_id}")
    assert batch_lookup.status_code == 200
    assert batch_lookup.get_json()["batchId"] == batch.batch_id

    script = POS_SCRIPT.read_text(encoding="utf-8")
    assert 'elements.batchId.addEventListener("keydown"' in script
    assert 'event.key !== "Enter"' in script
    assert "scanBatchInput()" in script
    assert "focusBatchInput()" in script


def test_checkout_result_displays_row_subtotals_points_and_shared_time_format(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="C247C", account="cashier247c", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-RESULT", shelf_stock="5", expiry_offset_days=20)
    seed_member(
        db_session,
        member_id="M-RESULT",
        member_phone="13924740000",
        member_level="gold",
    )

    _login(client, account="cashier247c")
    checkout = client.post(
        "/api/pos/checkout",
        json={
            "member_id": "M-RESULT",
            "items": [{"batch_id": "B-RESULT", "quantity": "2"}],
        },
    )
    assert checkout.status_code == 201
    payload = checkout.get_json()

    result_page = client.get(f"/pos/checkout-result/{payload['orderId']}")
    html = result_page.get_data(as_text=True)

    assert result_page.status_code == 200
    assert "小计" in html
    assert "25.00" in html
    assert "获得积分" in html
    assert payload["pointsEarned"] in html
    assert "data-checkout-time" in html
    checkout_time_html = html[
        html.index("data-checkout-time") : html.index("data-checkout-time") + 80
    ]
    assert "." not in checkout_time_html

    template = CHECKOUT_RESULT_TEMPLATE.read_text(encoding="utf-8")
    assert "format_display" in template
    assert "strftime(" not in template


def test_pos_endpoints_validate_required_input_and_sellable_constraints(client, db_session) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-ZERO", shelf_stock="0.000", expiry_offset_days=10)

    _login(client, account="cashier")

    missing_product = client.get("/api/pos/products")
    assert missing_product.status_code == 400

    unavailable_batch = client.get("/api/pos/batches/B-ZERO")
    assert unavailable_batch.status_code == 409

    missing_phone = client.get("/api/members/search")
    assert missing_phone.status_code == 400

    bad_checkout = client.post("/api/pos/checkout", json={"items": []})
    assert bad_checkout.status_code == 400

    fractional_checkout = client.post(
        "/api/pos/checkout",
        json={"items": [{"batch_id": "B-ZERO", "quantity": "1.500"}]},
    )
    assert fractional_checkout.status_code == 400


def test_pos_batch_scan_endpoint_returns_valid_and_invalid_batch_shapes(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(
        db_session,
        batch_id="SCAN-OK",
        shelf_stock="3.000",
        expiry_offset_days=15,
        shelf_location="A-01-01",
    )
    seed_batch(db_session, batch_id="SCAN-ZERO", shelf_stock="0.000", expiry_offset_days=15)
    seed_batch(db_session, batch_id="SCAN-EXPIRED", shelf_stock="3.000", expiry_offset_days=-1)

    _login(client, account="cashier")

    valid_response = client.get("/api/pos/batches/SCAN-OK")
    valid_payload = valid_response.get_json()
    assert valid_response.status_code == 200
    assert valid_payload == {
        "batchId": "SCAN-OK",
        "productId": "PRD1",
        "productName": "Milk",
        "unit": "盒",
        "retailPrice": "12.50",
        "expiryDate": valid_payload["expiryDate"],
        "shelfStock": "3",
        "shelfLocation": "A-01-01",
        "sellable": True,
    }

    missing_response = client.get("/api/pos/batches/SCAN-MISSING")
    assert missing_response.status_code == 404
    assert "未找到批次 SCAN-MISSING" in missing_response.get_json()["error"]

    zero_stock_response = client.get("/api/pos/batches/SCAN-ZERO")
    assert zero_stock_response.status_code == 409
    assert "不可售" in zero_stock_response.get_json()["error"]

    expired_response = client.get("/api/pos/batches/SCAN-EXPIRED")
    assert expired_response.status_code == 409
    assert "不可售" in expired_response.get_json()["error"]


# ── T166: POS preview endpoint contract tests ──────────────────────────


def test_pos_preview_applies_promotions_without_side_effects(
    client,
    db_session,
) -> None:
    """POST /api/pos/preview returns correct totals and has zero DB side effects."""
    seed_staff(db_session, staff_id="C002", account="cashier2", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-PREV1", shelf_stock="5.000", expiry_offset_days=15)
    seed_batch(db_session, batch_id="B-PREV2", shelf_stock="8.000", expiry_offset_days=20)
    seed_member(db_session, member_id="M-PREV", member_phone="13911111111", member_level="gold")
    seed_promotion(
        db_session,
        strategy_id="PROMO-PREV-DISC",
        strategy_name="Prev Milk 10% off",
        discount_type=PromotionType.DISCOUNT.value,
        discount_value="0.10",
        product_id="PRD1",
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-PREV-REDUCE",
        strategy_name="Prev Spend 20 save 5",
        discount_type=PromotionType.REDUCTION.value,
        discount_value="5.00",
        threshold_amount="20.00",
    )

    orders_before = db_session.query(Order).count()
    relations_before = db_session.query(PromotionRelation).count()
    batch1_before = db_session.query(ProductBatch).filter_by(batch_id="B-PREV1").one()
    shelf1_before = batch1_before.shelf_stock
    member_before = db_session.query(Member).filter_by(member_id="M-PREV").one()
    points_before = member_before.points

    _login(client, account="cashier2")

    preview = client.post(
        "/api/pos/preview",
        json={
            "member_id": "M-PREV",
            "items": [
                {"batch_id": "B-PREV1", "quantity": "1.000"},
                {"batch_id": "B-PREV2", "quantity": "1.000"},
            ],
        },
    )
    assert preview.status_code == 200, f"preview failed: {preview.get_json()}"
    payload = preview.get_json()

    # Totals must match checkout: 2 × 12.50 = 25.00,
    # then 10% product discount 2.50 plus order reduction 5.00.
    assert payload["totals"]["totalAmount"] == "25.00"
    assert payload["totals"]["discountAmount"] == "7.50"
    assert payload["totals"]["actualAmount"] == "17.50"

    assert len(payload["items"]) == 2
    assert {item["batchId"] for item in payload["items"]} == {"B-PREV1", "B-PREV2"}
    assert {item["strategyId"] for item in payload["appliedPromotions"]} == {
        "PROMO-PREV-DISC",
        "PROMO-PREV-REDUCE",
    }

    # Preview must NOT include orderId or pointsEarned
    assert "orderId" not in payload
    assert "pointsEarned" not in payload

    # Zero side effects: no new orders, relations, stock change, points change
    db_session.expire_all()
    assert db_session.query(Order).count() == orders_before
    assert db_session.query(PromotionRelation).count() == relations_before
    assert (
        db_session.query(ProductBatch).filter_by(batch_id="B-PREV1").one().shelf_stock
        == shelf1_before
    )
    assert (
        db_session.query(Member).filter_by(member_id="M-PREV").one().points
        == points_before
    )


def test_pos_preview_rejects_invalid_quantity_and_overstock(
    client,
    db_session,
) -> None:
    """POST /api/pos/preview validates quantity and stock like checkout does."""
    seed_staff(db_session, staff_id="C003", account="cashier3", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-QTY", shelf_stock="2.000", expiry_offset_days=15)

    _login(client, account="cashier3")

    # Fractional quantity → 400
    frac = client.post(
        "/api/pos/preview",
        json={"items": [{"batch_id": "B-QTY", "quantity": "1.500"}]},
    )
    assert frac.status_code == 400

    # Exceeds shelf stock → 409
    over = client.post(
        "/api/pos/preview",
        json={"items": [{"batch_id": "B-QTY", "quantity": "3.000"}]},
    )
    assert over.status_code == 409


def test_pos_preview_treats_json_null_member_as_guest_cart(client, db_session) -> None:
    """POST /api/pos/preview accepts member_id: null as an unbound member cart."""
    seed_staff(db_session, staff_id="C004", account="cashier4", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-GUEST1", shelf_stock="5.000", expiry_offset_days=15)
    seed_batch(db_session, batch_id="B-GUEST2", shelf_stock="5.000", expiry_offset_days=20)
    seed_promotion(
        db_session,
        strategy_id="PROMO-GUEST-DISC",
        strategy_name="Guest Milk 10% off",
        discount_type=PromotionType.DISCOUNT.value,
        discount_value="0.10",
        product_id="PRD1",
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-GUEST-REDUCE",
        strategy_name="Guest Spend 20 save 5",
        discount_type=PromotionType.REDUCTION.value,
        discount_value="5.00",
        threshold_amount="20.00",
    )

    _login(client, account="cashier4")

    preview = client.post(
        "/api/pos/preview",
        json={
            "member_id": None,
            "items": [
                {"batch_id": "B-GUEST1", "quantity": "1"},
                {"batch_id": "B-GUEST2", "quantity": "1"},
            ],
        },
    )

    assert preview.status_code == 200, preview.get_json()
    payload = preview.get_json()
    assert payload["memberId"] is None
    assert payload["totals"]["totalAmount"] == "25.00"
    assert payload["totals"]["discountAmount"] == "7.50"
    assert payload["totals"]["actualAmount"] == "17.50"
    assert {promo["strategyId"] for promo in payload["appliedPromotions"]} == {
        "PROMO-GUEST-DISC",
        "PROMO-GUEST-REDUCE",
    }


def test_pos_preview_enforces_rbac(client, db_session) -> None:
    """POST /api/pos/preview requires ADMIN or CASHIER role."""
    seed_staff(db_session, staff_id="W002", account="wh2", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-RBAC", shelf_stock="1.000", expiry_offset_days=15)

    # Unauthenticated → redirected or 401
    unauth = client.post(
        "/api/pos/preview",
        json={"items": [{"batch_id": "B-RBAC", "quantity": "1.000"}]},
    )
    assert unauth.status_code in (302, 401)

    # Warehouse → 403
    _login(client, account="wh2")
    forbidden = client.post(
        "/api/pos/preview",
        json={"items": [{"batch_id": "B-RBAC", "quantity": "1.000"}]},
    )
    assert forbidden.status_code == 403


# ── T171: POS preview page contract coverage ──────────────────────────


def test_pos_page_exposes_preview_placeholders_and_preview_url(
    client,
    db_session,
) -> None:
    """T171: /pos page config includes previewUrl; JS and template have preview elements."""
    seed_staff(db_session, staff_id="C171", account="cashier171", role=StaffRole.CASHIER.value)

    _login(client, account="cashier171")
    page = client.get("/pos")
    assert page.status_code == 200
    html = page.get_data(as_text=True)

    # pos-config must include previewUrl
    assert '"previewUrl"' in html

    # Template must contain preview data attributes and empty-state text
    assert 'data-preview-total' in html
    assert 'data-preview-discount' in html
    assert 'data-preview-actual' in html
    assert 'data-preview-promotions' in html
    assert 'data-preview-status' in html
    assert "添加商品后计算优惠" in html

    script = POS_SCRIPT.read_text(encoding="utf-8")

    # JS must contain refreshPreview function
    assert "refreshPreview" in script

    # JS must reference the preview data attributes
    assert "data-preview-actual" in script
    assert "data-preview-promotions" in script

    # DRAFT_STORAGE_KEY save must still NOT include member
    save_match = re.search(r"function saveDraftCart\(\) \{(?P<body>.*?)\n  \}", script, re.S)
    assert save_match is not None
    save_body = save_match.group("body")
    assert "batchId" in save_body
    assert "quantity" in save_body
    assert "member" not in save_body.lower()

    # pos-config JSON block must have previewUrl key
    config_match = re.search(
        r'id="pos-config">\s*\n?(?P<json>.*?)</script>',
        html,
        re.S,
    )
    assert config_match is not None
    config_text = config_match.group("json")
    assert "previewUrl" in config_text


def test_pos_preview_empty_cart_invalidates_inflight_preview_response() -> None:
    """T171: empty-cart preview refresh must invalidate older non-empty preview responses."""
    script = POS_SCRIPT.read_text(encoding="utf-8")
    function_start = script.index("async function refreshPreview()")
    empty_branch = script.index("if (!rows.length)", function_start)
    request_token = script.index("const requestId = ++previewRequestId;", function_start)

    assert request_token < empty_branch
