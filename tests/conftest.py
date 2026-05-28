from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app import create_app
from app.models import Base, Member, Product, ProductBatch, PromotionStrategy, Staff, Supplier
from app.models.enums import (
    BusinessStatus,
    EmploymentStatus,
    ProductStatus,
    PromotionType,
    RecordStatus,
    StaffRole,
)
from app.utils.db import get_engine, get_session
from app.utils.security import hash_password


@pytest.fixture()
def app(tmp_path):
    db_path = tmp_path / "test.sqlite3"
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "WTF_CSRF_ENABLED": False,
            "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
            "LOG_DIR": tmp_path / "logs",
            "EXPORT_DIR": tmp_path / "exports",
            "MAINTENANCE_STATE_DIR": tmp_path / "maintenance",
        }
    )
    with app.app_context():
        Base.metadata.create_all(get_engine())
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db_session(app):
    with app.app_context():
        session = get_session()
        try:
            yield session
        finally:
            session.rollback()


def seed_staff(
    db_session,
    *,
    staff_id: str = "A001",
    account: str = "admin",
    role: int = StaffRole.ADMIN.value,
    employment_status: int = EmploymentStatus.ACTIVE.value,
    password: str = "password123",
    phone: str | None = None,
) -> Staff:
    staff = Staff(
        staff_id=staff_id,
        staff_name=f"Staff {staff_id}",
        account=account,
        password=hash_password(password),
        staff_auth=role,
        employment_status=employment_status,
        staff_phone=phone,
    )
    db_session.add(staff)
    db_session.commit()
    return staff


def seed_member(
    db_session,
    *,
    member_id: str = "M001",
    member_phone: str = "13900000001",
    member_level: str = "gold",
    points: str = "10.00",
) -> Member:
    member = Member(
        member_id=member_id,
        member_name="Member One",
        birthday=date(1995, 1, 1),
        member_phone=member_phone,
        points=Decimal(points),
        member_level=member_level,
    )
    db_session.add(member)
    db_session.commit()
    return member


def seed_product_graph(db_session) -> tuple[Supplier, Product]:
    supplier = Supplier(
        supplier_id="SUP1",
        company_name="Fresh Foods",
        contact_person="Lee",
        contact_phone="021-12345678",
        business_status=BusinessStatus.ACTIVE.value,
        address="Shanghai",
    )
    product = Product(
        product_id="PRD1",
        supplier_id=supplier.supplier_id,
        product_name="Milk",
        unit="盒",
        retail_price=Decimal("12.50"),
        product_status=ProductStatus.ACTIVE.value,
        category="Dairy",
    )
    db_session.add_all([supplier, product])
    db_session.commit()
    return supplier, product


def seed_batch(
    db_session,
    *,
    batch_id: str = "B001",
    product_id: str = "PRD1",
    warehouse_stock: str = "0",
    shelf_stock: str = "0",
    expiry_offset_days: int = 30,
    shelf_location: str | None = None,
) -> ProductBatch:
    today = date.today()
    batch = ProductBatch(
        batch_id=batch_id,
        product_id=product_id,
        manufacture_date=today - timedelta(days=7),
        expiry_date=today + timedelta(days=expiry_offset_days),
        purchase_price=Decimal("8.00"),
        warehouse_stock=int(Decimal(warehouse_stock)),
        shelf_stock=int(Decimal(shelf_stock)),
        shelf_location=shelf_location,
    )
    db_session.add(batch)
    db_session.commit()
    return batch


def seed_order(
    db_session,
    *,
    order_id: str = "ORD1",
    staff_id: str = "A001",
    member_id: str | None = "M001",
):
    from app.models.order import Order

    order = Order(
        order_id=order_id,
        staff_id=staff_id,
        member_id=member_id,
        total_amount=Decimal("100.00"),
        actual_amount=Decimal("90.00"),
        transaction_time=datetime.utcnow(),
        order_status=0,
    )
    db_session.add(order)
    db_session.commit()
    return order


def seed_promotion(
    db_session,
    *,
    strategy_id: str,
    strategy_name: str,
    discount_type: str = PromotionType.DISCOUNT.value,
    discount_value: str | None = "0.10",
    threshold_amount: str | None = None,
    member_level_req: str | None = None,
    product_id: str | None = None,
    start_offset_days: int = -1,
    end_offset_days: int = 7,
    status: int = RecordStatus.ACTIVE.value,
) -> PromotionStrategy:
    now = datetime.utcnow()
    promotion = PromotionStrategy(
        strategy_id=strategy_id,
        strategy_name=strategy_name,
        discount_type=discount_type,
        discount_value=Decimal(discount_value) if discount_value is not None else None,
        threshold_amount=Decimal(threshold_amount) if threshold_amount is not None else None,
        member_level_req=member_level_req,
        start_time=now + timedelta(days=start_offset_days),
        end_time=now + timedelta(days=end_offset_days),
        status=status,
        remarks=None,
        product_id=product_id,
    )
    db_session.add(promotion)
    db_session.commit()
    return promotion
