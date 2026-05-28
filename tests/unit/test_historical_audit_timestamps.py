from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from app.models.enums import OrderStatus, StaffRole
from app.models.order_detail import OrderDetail
from app.repositories.system_repository import SystemRepository
from app.services.audit_log_service import AuditLogService
from app.services.points_service import PointsService
from app.services.stock_service import StockService
from app.services.unit_of_work import UnitOfWork
from app.services.void_approval_service import VoidApprovalService
from app.services.void_rejection_service import VoidRejectionService
from app.services.void_request_service import VoidRequestService
from tests.conftest import seed_batch, seed_member, seed_order, seed_product_graph, seed_staff


def _latest_operation_time(db_session, operation_type: str) -> datetime:
    logs, total = SystemRepository(db_session).list_logs(operation_type=operation_type)
    assert total >= 1
    return logs[0].operation_time


def test_audit_log_record_uses_explicit_operation_time(db_session):
    staff = seed_staff(db_session, staff_id="A001", account="admin")
    occurred_at = datetime(2025, 7, 2, 9, 30, 15)

    AuditLogService(SystemRepository(db_session)).record(
        actor_id=staff.staff_id,
        operation_type="seed.audit",
        message="historical audit",
        metadata={"source": "test"},
        occurred_at=occurred_at,
    )
    db_session.commit()

    assert _latest_operation_time(db_session, "seed.audit") == occurred_at


def test_audit_log_record_defaults_to_current_time(db_session):
    staff = seed_staff(db_session, staff_id="A001", account="admin")
    before = datetime.utcnow() - timedelta(seconds=1)

    AuditLogService(SystemRepository(db_session)).record(
        actor_id=staff.staff_id,
        operation_type="seed.audit.default",
        message="current audit",
    )
    db_session.commit()
    after = datetime.utcnow() + timedelta(seconds=1)

    logged_at = _latest_operation_time(db_session, "seed.audit.default")
    assert before <= logged_at <= after


def test_stock_sell_and_points_accrue_use_explicit_operation_time(db_session):
    staff = seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER)
    member = seed_member(db_session, member_id="VIP202506010001", member_phone="13900001001")
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(
        db_session,
        batch_id="BAT202506010001",
        product_id=product.product_id,
        shelf_stock="10",
    )
    occurred_at = datetime(2025, 8, 12, 18, 45, 0)

    with UnitOfWork.from_session(db_session) as uow:
        StockService(uow).sell(
            batch.batch_id,
            2,
            actor_id=staff.staff_id,
            source="ORD202508120001",
            occurred_at=occurred_at,
        )
        PointsService(uow).accrue(
            member.member_id,
            Decimal("25.00"),
            actor_id=staff.staff_id,
            source="ORD202508120001",
            occurred_at=occurred_at,
        )

    assert _latest_operation_time(db_session, "stock.sale") == occurred_at
    assert _latest_operation_time(db_session, "points.accrue") == occurred_at
    db_session.refresh(batch)
    assert batch.shelf_stock == 8


def test_void_services_use_historical_review_times(db_session):
    admin = seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN)
    cashier = seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER)
    member = seed_member(db_session, member_id="VIP202506010001", member_phone="13900001001")
    _supplier, product = seed_product_graph(db_session)
    batch = seed_batch(
        db_session,
        batch_id="BAT202506010001",
        product_id=product.product_id,
        shelf_stock="5",
    )
    order = seed_order(
        db_session,
        order_id="ORD202509050001",
        staff_id=cashier.staff_id,
        member_id=member.member_id,
    )
    db_session.add(
        OrderDetail(
            order_id=order.order_id,
            batch_id=batch.batch_id,
            quantity=1,
            sales_price=Decimal("12.50"),
        )
    )
    db_session.commit()

    request_time = datetime(2025, 9, 5, 12, 5, 0)
    approve_time = datetime(2025, 9, 6, 10, 0, 0)

    VoidRequestService(db_session).submit(
        order.order_id,
        {"reason": "seed request"},
        actor_id=cashier.staff_id,
        occurred_at=request_time,
    )
    VoidApprovalService(db_session).approve(
        order.order_id,
        {"reason": "seed approval"},
        actor_id=admin.staff_id,
        occurred_at=approve_time,
    )

    assert _latest_operation_time(db_session, "void.request") == request_time
    assert _latest_operation_time(db_session, "void.pending_review") == request_time
    assert _latest_operation_time(db_session, "stock.rollback_sale") == approve_time
    assert _latest_operation_time(db_session, "points.rollback") == approve_time
    assert _latest_operation_time(db_session, "void.approve") == approve_time
    db_session.refresh(order)
    assert order.order_status == int(OrderStatus.VOIDED)


def test_void_rejection_uses_historical_review_time(db_session):
    admin = seed_staff(db_session, staff_id="A001", account="admin", role=StaffRole.ADMIN)
    cashier = seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER)
    seed_member(db_session, member_id="VIP202506010001", member_phone="13900001001")
    order = seed_order(db_session, order_id="ORD202510010001", staff_id=cashier.staff_id)
    request_time = datetime(2025, 10, 1, 14, 20, 0)
    reject_time = datetime(2025, 10, 2, 9, 0, 0)

    VoidRequestService(db_session).submit(
        order.order_id,
        {"reason": "seed request"},
        actor_id=cashier.staff_id,
        occurred_at=request_time,
    )
    VoidRejectionService(db_session).reject(
        order.order_id,
        {"reason": "seed rejection"},
        actor_id=admin.staff_id,
        occurred_at=reject_time,
    )

    assert _latest_operation_time(db_session, "void.request") == request_time
    assert _latest_operation_time(db_session, "void.reject") == reject_time
    db_session.refresh(order)
    assert order.order_status == int(OrderStatus.VOID_REJECTED)
