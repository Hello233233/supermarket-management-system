from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from app.models.enums import PromotionType, StaffRole
from app.models.member import Member
from app.models.order import Order
from app.models.product_batch import ProductBatch
from app.models.promotion import PromotionRelation
from tests.conftest import seed_batch, seed_member, seed_product_graph, seed_promotion, seed_staff

POS_SCRIPT = Path("app/static/js/pos.js")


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
    assert checkout_payload["orderId"].startswith("ORD-")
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

    # Totals must match checkout: 2 × 12.50 = 25.00 → 10% product discount 2.50 + order reduction 5.00 = 7.50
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
