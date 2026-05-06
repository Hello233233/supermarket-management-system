from __future__ import annotations

import re
from pathlib import Path

from app.models.enums import PromotionType, StaffRole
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
        "shelfStock": "3.000",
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
