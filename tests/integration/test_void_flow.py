from __future__ import annotations

from decimal import Decimal

from app.models import Member, Order, ProductBatch, SystemLog
from app.models.enums import OrderStatus, StaffRole
from tests.conftest import seed_batch, seed_member, seed_product_graph, seed_staff


def _login(client, account: str) -> None:
    response = client.post("/login", json={"account": account, "password": "password123"})
    assert response.status_code == 200


def _checkout(client, *, quantity: str = "2.000") -> str:
    response = client.post(
        "/api/pos/checkout",
        json={
            "member_id": "M100",
            "items": [{"batch_id": "B-VOID", "quantity": quantity}],
        },
    )
    assert response.status_code == 201
    return response.get_json()["orderId"]


def test_void_approval_rolls_back_stock_points_and_status(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_member(
        db_session,
        member_id="M100",
        member_phone="13911112222",
        points="10.00",
    )
    seed_batch(db_session, batch_id="B-VOID", shelf_stock="5.000", expiry_offset_days=14)

    _login(client, "cashier")
    order_id = _checkout(client, quantity="2.000")

    request_response = client.post(
        f"/sales/{order_id}/void-request",
        json={"reason": "Customer cancelled entire order"},
    )
    assert request_response.status_code == 200

    duplicate_request = client.post(
        f"/sales/{order_id}/void-request",
        json={"reason": "Duplicate request"},
    )
    assert duplicate_request.status_code == 409

    client.post("/logout")
    _login(client, "admin")

    approve_response = client.post(
        f"/sales/{order_id}/void-approve",
        json={"reason": "Approved after review"},
    )
    approve_payload = approve_response.get_json()
    assert approve_response.status_code == 200
    assert approve_payload["status"] == "voided"
    assert approve_payload["pointsRolledBack"] == "25.00"
    assert approve_payload["restoredBatches"] == [{"batchId": "B-VOID", "quantity": "2.000"}]

    duplicate_approval = client.post(
        f"/sales/{order_id}/void-approve",
        json={"reason": "Duplicate approval should not roll back twice"},
    )
    assert duplicate_approval.status_code == 409

    db_session.expire_all()

    order = db_session.get(Order, order_id)
    assert order is not None
    assert order.order_status == int(OrderStatus.VOIDED)

    batch = db_session.get(ProductBatch, "B-VOID")
    assert batch is not None
    assert batch.shelf_stock == Decimal("5.000")

    member = db_session.get(Member, "M100")
    assert member is not None
    assert member.points == Decimal("10.00")

    statuses = client.get(
        "/sales",
        query_string={"status": "voided"},
        headers={"Accept": "application/json"},
    )
    assert statuses.status_code == 200
    assert statuses.get_json()["orders"][0]["countedInSales"] is False

    operation_types = [
        log.operation_type for log in db_session.query(SystemLog).order_by(SystemLog.log_id).all()
    ]
    assert "void.request" in operation_types
    assert operation_types.count("stock.rollback_sale") == 1
    assert operation_types.count("points.rollback") == 1
    assert operation_types.count("void.approve") == 1


def test_void_rejection_keeps_stock_points_and_blocks_repeat_review(client, db_session) -> None:
    seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN.value)
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_product_graph(db_session)
    seed_member(
        db_session,
        member_id="M100",
        member_phone="13911112222",
        points="10.00",
    )
    seed_batch(db_session, batch_id="B-VOID", shelf_stock="5.000", expiry_offset_days=14)

    _login(client, "cashier")
    order_id = _checkout(client, quantity="1.000")

    request_response = client.post(
        f"/sales/{order_id}/void-request",
        json={"reason": "Review requested"},
    )
    assert request_response.status_code == 200

    client.post("/logout")
    _login(client, "admin")

    reject_response = client.post(
        f"/sales/{order_id}/void-reject",
        json={"reason": "Evidence was insufficient"},
    )
    reject_payload = reject_response.get_json()
    assert reject_response.status_code == 200
    assert reject_payload["status"] == "void_rejected"

    duplicate_reject = client.post(
        f"/sales/{order_id}/void-reject",
        json={"reason": "Duplicate rejection should be blocked"},
    )
    assert duplicate_reject.status_code == 409

    approve_after_reject = client.post(
        f"/sales/{order_id}/void-approve",
        json={"reason": "Rejected orders cannot be approved later"},
    )
    assert approve_after_reject.status_code == 409

    client.post("/logout")
    _login(client, "cashier")

    second_request = client.post(
        f"/sales/{order_id}/void-request",
        json={"reason": "Rejected orders cannot restart review"},
    )
    assert second_request.status_code == 409

    db_session.expire_all()

    order = db_session.get(Order, order_id)
    assert order is not None
    assert order.order_status == int(OrderStatus.VOID_REJECTED)

    batch = db_session.get(ProductBatch, "B-VOID")
    assert batch is not None
    assert batch.shelf_stock == Decimal("4.000")

    member = db_session.get(Member, "M100")
    assert member is not None
    assert member.points == Decimal("22.50")

    operation_types = [
        log.operation_type for log in db_session.query(SystemLog).order_by(SystemLog.log_id).all()
    ]
    assert "void.reject" in operation_types
    assert "stock.rollback_sale" not in operation_types
