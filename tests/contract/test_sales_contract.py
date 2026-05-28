from __future__ import annotations

from app.models.enums import StaffRole
from tests.conftest import seed_batch, seed_member, seed_order, seed_product_graph, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


def _create_checkout_order(client, *, member_id: str = "M001") -> str:
    response = client.post(
        "/api/pos/checkout",
        json={
            "member_id": member_id,
            "items": [{"batch_id": "B-SALES", "quantity": "1.000"}],
        },
    )
    assert response.status_code == 201
    return response.get_json()["orderId"]


def test_sales_name_keyword_filters_staff_and_member_and_preserves_navigation(
    client,
    db_session,
) -> None:
    alice_staff = seed_staff(
        db_session,
        staff_id="C001",
        account="cashier",
        role=StaffRole.CASHIER.value,
    )
    bob_staff = seed_staff(
        db_session,
        staff_id="C002",
        account="cashier2",
        role=StaffRole.CASHIER.value,
    )
    alice_staff.staff_name = "Alice Cashier"
    bob_staff.staff_name = "Bob Cashier"
    alice_member = seed_member(db_session, member_id="M001", member_phone="13900000001")
    bob_member = seed_member(db_session, member_id="M002", member_phone="13900000002")
    alice_member.member_name = "Alice Member"
    bob_member.member_name = "Bob Member"
    db_session.commit()

    for index in range(21):
        seed_order(
            db_session,
            order_id=f"ORD-ALICE-{index:02d}",
            staff_id="C001",
            member_id="M001",
        )
    seed_order(db_session, order_id="ORD-BOB-01", staff_id="C002", member_id="M002")

    _login(client, account="cashier")

    staff_response = client.get(
        "/sales",
        query_string={"name": "Alice Cashier"},
        headers={"Accept": "application/json"},
    )
    assert staff_response.status_code == 200
    staff_payload = staff_response.get_json()
    assert staff_payload["total"] == 21
    assert staff_payload["filters"]["name"] == "Alice Cashier"
    assert {item["staffName"] for item in staff_payload["orders"]} == {"Alice Cashier"}

    member_response = client.get(
        "/sales",
        query_string={"name": "Alice Member"},
        headers={"Accept": "application/json"},
    )
    assert member_response.status_code == 200
    member_payload = member_response.get_json()
    assert member_payload["total"] == 21
    assert {item["memberName"] for item in member_payload["orders"]} == {"Alice Member"}

    blank_response = client.get(
        "/sales",
        query_string={"name": "   "},
        headers={"Accept": "application/json"},
    )
    assert blank_response.status_code == 200
    assert blank_response.get_json()["total"] == 22

    list_page = client.get("/sales", query_string={"name": "Alice", "page": "1"})
    assert list_page.status_code == 200
    list_html = list_page.get_data(as_text=True)
    assert 'id="name"' in list_html
    assert 'name="name"' in list_html
    assert 'value="Alice"' in list_html
    assert "name=Alice" in list_html
    assert "page=2" in list_html
    assert "/sales/ORD-ALICE-" in list_html

    detail_page = client.get("/sales/ORD-ALICE-00", query_string={"name": "Alice", "page": "2"})
    assert detail_page.status_code == 200
    detail_html = detail_page.get_data(as_text=True)
    assert 'class="btn btn-outline-secondary btn-sm"' in detail_html
    assert 'href="/sales?name=Alice&amp;page=2"' in detail_html


def test_sales_endpoints_enforce_roles_and_return_contract_shapes(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_staff(db_session, staff_id="W001", account="warehouse", role=StaffRole.WAREHOUSE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-SALES", shelf_stock="5.000", expiry_offset_days=10)
    seed_member(db_session, member_id="M001", member_phone="13912345678")

    _login(client, account="cashier")
    order_id = _create_checkout_order(client)

    page = client.get("/sales")
    assert page.status_code == 200

    list_response = client.get("/sales", headers={"Accept": "application/json"})
    list_payload = list_response.get_json()
    assert list_response.status_code == 200
    assert list_payload["orders"][0]["orderId"] == order_id
    assert list_payload["orders"][0]["orderStatus"]["key"] == "completed"
    assert list_payload["orders"][0]["canRequestVoid"] is True
    assert ".000" not in list_payload["orders"][0]["transactionTime"], (
        "transactionTime must not leak microsecond precision"
    )
    assert "T" in list_payload["orders"][0]["transactionTime"], (
        "transactionTime must be in ISO format with seconds precision"
    )

    detail_response = client.get(f"/sales/{order_id}", headers={"Accept": "application/json"})
    detail_payload = detail_response.get_json()
    assert detail_response.status_code == 200
    assert detail_payload["orderId"] == order_id
    assert detail_payload["items"][0]["batchId"] == "B-SALES"
    assert detail_payload["items"][0]["quantity"] == "1"
    assert ".000" not in detail_payload["items"][0]["quantity"]
    assert detail_payload["voidActions"]["canRequest"] is True
    assert ".000" not in detail_payload["transactionTime"], (
        "sales detail transactionTime must not leak microsecond precision"
    )

    request_response = client.post(
        f"/sales/{order_id}/void-request",
        json={"reason": "Customer changed mind"},
    )
    request_payload = request_response.get_json()
    assert request_response.status_code == 200
    assert request_payload["orderId"] == order_id
    assert request_payload["status"] == "pending_void"

    client.post("/logout")
    _login(client, account="finance")

    finance_list = client.get("/sales", headers={"Accept": "application/json"})
    assert finance_list.status_code == 200

    finance_forbidden = client.post(
        f"/sales/{order_id}/void-request",
        json={"reason": "Finance cannot void"},
    )
    assert finance_forbidden.status_code == 403

    client.post("/logout")
    _login(client, account="admin")

    approve_response = client.post(
        f"/sales/{order_id}/void-approve",
        json={"reason": "Manager approved"},
    )
    approve_payload = approve_response.get_json()
    assert approve_response.status_code == 200
    assert approve_payload["orderId"] == order_id
    assert approve_payload["status"] == "voided"
    assert approve_payload["restoredBatches"][0]["batchId"] == "B-SALES"

    second_order_id = _create_checkout_order(client)
    request_second = client.post(
        f"/sales/{second_order_id}/void-request",
        json={"reason": "Second request"},
    )
    assert request_second.status_code == 200
    reject_response = client.post(
        f"/sales/{second_order_id}/void-reject",
        json={"reason": "Keep original sale"},
    )
    reject_payload = reject_response.get_json()
    assert reject_response.status_code == 200
    assert reject_payload["orderId"] == second_order_id
    assert reject_payload["status"] == "void_rejected"

    resubmit_rejected = client.post(
        f"/sales/{second_order_id}/void-request",
        json={"reason": "Try to resubmit rejected void"},
    )
    assert resubmit_rejected.status_code == 409

    rejected_detail = client.get(
        f"/sales/{second_order_id}",
        headers={"Accept": "application/json"},
    )
    rejected_detail_payload = rejected_detail.get_json()
    assert rejected_detail.status_code == 200
    assert rejected_detail_payload["orderStatus"]["key"] == "void_rejected"
    assert rejected_detail_payload["voidActions"]["canRequest"] is False
    assert rejected_detail_payload["voidActions"]["canApprove"] is False
    assert rejected_detail_payload["voidActions"]["canReject"] is False

    rejected_detail_page = client.get(f"/sales/{second_order_id}")
    rejected_detail_html = rejected_detail_page.get_data(as_text=True)
    assert rejected_detail_page.status_code == 200
    assert "审批驳回" in rejected_detail_html
    assert f'action="/sales/{second_order_id}/void-request"' not in rejected_detail_html
    assert "提交作废申请" not in rejected_detail_html

    client.post("/logout")
    _login(client, account="warehouse")

    forbidden = client.get("/sales", headers={"Accept": "application/json"})
    assert forbidden.status_code == 403


def test_sales_endpoints_validate_void_constraints(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-SALES", shelf_stock="5.000", expiry_offset_days=7)
    seed_member(db_session, member_id="M001", member_phone="13911112222")

    _login(client, account="cashier")
    order_id = _create_checkout_order(client)

    partial_request = client.post(
        f"/sales/{order_id}/void-request",
        json={"orderDetailId": 1, "reason": "Partial void is unsupported"},
    )
    assert partial_request.status_code == 400

    first_request = client.post(f"/sales/{order_id}/void-request", json={"reason": "Review needed"})
    assert first_request.status_code == 200

    duplicate_request = client.post(f"/sales/{order_id}/void-request", json={"reason": "Try again"})
    assert duplicate_request.status_code == 409

    client.post("/logout")
    _login(client, account="admin")

    missing_order = client.post("/sales/ORD-UNKNOWN/void-approve", json={"reason": "No order"})
    assert missing_order.status_code == 404
