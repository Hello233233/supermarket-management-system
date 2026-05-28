from __future__ import annotations

from decimal import Decimal

import pytest

from app.models import Member, Order, OrderDetail, ProductBatch, PromotionRelation, SystemLog
from app.models.enums import PromotionType
from tests.conftest import seed_batch, seed_member, seed_product_graph, seed_promotion, seed_staff


def _login(client) -> None:
    response = client.post("/login", json={"account": "cashier", "password": "password123"})
    assert response.status_code == 200


def test_checkout_flow_applies_promotions_updates_stock_and_points(client, db_session) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=1)
    seed_product_graph(db_session)
    seed_member(
        db_session,
        member_id="M100",
        member_phone="13911112222",
        member_level="gold",
        points="10.00",
    )
    seed_batch(db_session, batch_id="B-FEFO", shelf_stock="2.000", expiry_offset_days=3)
    seed_batch(db_session, batch_id="B-MANUAL", shelf_stock="3.000", expiry_offset_days=12)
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
        strategy_id="PROMO-MEMBER",
        strategy_name="Gold 5% off",
        discount_type=PromotionType.DISCOUNT.value,
        discount_value="0.05",
        member_level_req="gold",
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-ORDER",
        strategy_name="Spend 20 save 5",
        discount_type=PromotionType.REDUCTION.value,
        discount_value="5.00",
        threshold_amount="20.00",
    )

    _login(client)

    fefo_lookup = client.get("/api/pos/products", query_string={"product_id": "PRD1"})
    assert fefo_lookup.status_code == 200
    assert fefo_lookup.get_json()["defaultBatchId"] == "B-FEFO"

    manual_lookup = client.get("/api/pos/batches/B-MANUAL")
    assert manual_lookup.status_code == 200
    assert manual_lookup.get_json()["batchId"] == "B-MANUAL"

    checkout = client.post(
        "/api/pos/checkout",
        json={
            "member_id": "M100",
            "items": [
                {"batch_id": "B-MANUAL", "quantity": "1.000"},
                {"batch_id": "B-MANUAL", "quantity": "1.000"},
            ],
        },
    )
    payload = checkout.get_json()
    assert checkout.status_code == 201
    assert payload["totals"]["totalAmount"] == "25.00"
    assert payload["totals"]["discountAmount"] == "7.50"
    assert payload["totals"]["actualAmount"] == "17.50"
    assert payload["pointsEarned"] == "17.50"
    assert len(payload["items"]) == 1
    assert payload["items"][0]["batchId"] == "B-MANUAL"
    assert payload["items"][0]["quantity"] == "2"
    assert [item["strategyId"] for item in payload["appliedPromotions"]] == [
        "PROMO-PROD",
        "PROMO-ORDER",
    ]

    db_session.expire_all()

    order = db_session.get(Order, payload["orderId"])
    assert order is not None
    assert order.member_id == "M100"
    assert order.total_amount == Decimal("25.00")
    assert order.actual_amount == Decimal("17.50")

    details = (
        db_session.query(OrderDetail)
        .filter(OrderDetail.order_id == payload["orderId"])
        .order_by(OrderDetail.order_detail_id)
        .all()
    )
    assert len(details) == 1
    assert details[0].batch_id == "B-MANUAL"
    assert details[0].quantity == 2

    promotions = (
        db_session.query(PromotionRelation)
        .filter(PromotionRelation.order_id == payload["orderId"])
        .order_by(PromotionRelation.strategy_id)
        .all()
    )
    assert [(item.strategy_id, item.discount_amount) for item in promotions] == [
        ("PROMO-ORDER", Decimal("5.00")),
        ("PROMO-PROD", Decimal("2.50")),
    ]

    batch = db_session.get(ProductBatch, "B-MANUAL")
    assert batch is not None
    assert batch.shelf_stock == 1

    member = db_session.get(Member, "M100")
    assert member is not None
    assert member.points == Decimal("27.50")

    operation_types = [
        log.operation_type for log in db_session.query(SystemLog).order_by(SystemLog.log_id)
    ]
    assert "stock.sale" in operation_types
    assert "points.accrue" in operation_types
    assert "checkout.complete" in operation_types


def test_checkout_rejects_oversold_duplicate_batch_quantities(client, db_session) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=1)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-LIMIT", shelf_stock="1.000", expiry_offset_days=8)

    _login(client)

    checkout = client.post(
        "/api/pos/checkout",
        json={
            "items": [
                {"batch_id": "B-LIMIT", "quantity": "1"},
                {"batch_id": "B-LIMIT", "quantity": "1"},
            ]
        },
    )
    assert checkout.status_code == 409

    db_session.expire_all()
    batch = db_session.get(ProductBatch, "B-LIMIT")
    assert batch is not None
    assert batch.shelf_stock == 1
    assert db_session.query(Order).count() == 0


@pytest.mark.parametrize(
    ("quantity", "expected_status"),
    [
        ("0", 400),
        ("-1", 400),
        ("1.500", 400),
        ("2", 409),
    ],
)
def test_checkout_rejects_invalid_integer_and_overstock_quantities(
    client,
    db_session,
    quantity: str,
    expected_status: int,
) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=1)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-LIMIT", shelf_stock="1.000", expiry_offset_days=8)

    _login(client)

    checkout = client.post(
        "/api/pos/checkout",
        json={"items": [{"batch_id": "B-LIMIT", "quantity": quantity}]},
    )
    assert checkout.status_code == expected_status

    db_session.expire_all()
    batch = db_session.get(ProductBatch, "B-LIMIT")
    assert batch is not None
    assert batch.shelf_stock == 1
    assert db_session.query(Order).count() == 0


def test_pos_catalog_and_checkout_reject_archived_batches(client, db_session) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=1)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-POS-ACTIVE", shelf_stock="2", expiry_offset_days=8)
    archived = seed_batch(
        db_session,
        batch_id="B-POS-ARCHIVED",
        shelf_stock="2",
        expiry_offset_days=7,
    )
    archived.batch_status = 0
    db_session.commit()

    _login(client)

    lookup = client.get("/api/pos/products", query_string={"product_id": "PRD1"})
    assert lookup.status_code == 200
    payload = lookup.get_json()
    assert payload["defaultBatchId"] == "B-POS-ACTIVE"
    assert [item["batchId"] for item in payload["batches"]] == ["B-POS-ACTIVE"]

    archived_lookup = client.get("/api/pos/batches/B-POS-ARCHIVED")
    assert archived_lookup.status_code == 409
    assert "不可售" in archived_lookup.get_json()["error"]

    checkout = client.post(
        "/api/pos/checkout",
        json={"items": [{"batch_id": "B-POS-ARCHIVED", "quantity": "1"}]},
    )
    assert checkout.status_code == 409
    assert "不可售" in checkout.get_json()["error"]
