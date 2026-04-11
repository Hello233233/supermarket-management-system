"""Transactional unit-of-work wrapper."""

from __future__ import annotations

from sqlalchemy.orm import Session, sessionmaker

from app.repositories.member_repository import MemberRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.product_batch_repository import ProductBatchRepository
from app.repositories.product_repository import ProductRepository
from app.repositories.promotion_repository import PromotionRepository
from app.repositories.staff_repository import StaffRepository
from app.repositories.supplier_repository import SupplierRepository
from app.repositories.system_repository import SystemRepository
from app.services.audit_log_service import AuditLogService


class UnitOfWork:
    def __init__(
        self, session_factory: sessionmaker | None = None, *, session: Session | None = None
    ) -> None:
        self._session_factory = session_factory
        self.session = session
        self._owns_session = session is None

    @classmethod
    def from_session(cls, session: Session) -> UnitOfWork:
        return cls(session=session)

    def __enter__(self) -> UnitOfWork:
        if self.session is None:
            if self._session_factory is None:
                raise RuntimeError("A session or session factory is required.")
            self.session = self._session_factory()

        self.staffs = StaffRepository(self.session)
        self.members = MemberRepository(self.session)
        self.suppliers = SupplierRepository(self.session)
        self.products = ProductRepository(self.session)
        self.product_batches = ProductBatchRepository(self.session)
        self.orders = OrderRepository(self.session)
        self.promotions = PromotionRepository(self.session)
        self.system = SystemRepository(self.session)
        self.audit_logs = AuditLogService(self.system)
        return self

    def commit(self) -> None:
        if self.session is None:
            raise RuntimeError("UnitOfWork session is not initialized.")
        self.session.commit()

    def rollback(self) -> None:
        if self.session is None:
            return
        self.session.rollback()

    def __exit__(self, exc_type, exc, _tb) -> None:
        if exc_type is None:
            self.commit()
        else:
            self.rollback()

        if self._owns_session and self.session is not None:
            self.session.close()
