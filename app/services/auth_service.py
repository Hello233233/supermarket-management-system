"""Authentication service."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.enums import EmploymentStatus
from app.models.staff import Staff
from app.repositories.staff_repository import StaffRepository
from app.repositories.system_repository import SystemRepository
from app.utils.errors import AuthenticationError
from app.utils.security import verify_password


class AuthService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.staff_repository = StaffRepository(session)
        self.system_repository = SystemRepository(session)

    def authenticate(self, *, account: str, password: str, actor_ip: str | None = None) -> Staff:
        staff = self.staff_repository.get_by_account(account)
        if staff is None or not verify_password(password, staff.password):
            if staff is not None:
                self.system_repository.add_log(
                    staff_id=staff.staff_id,
                    operation_type="auth.login_failed",
                    operation_description=f"Login failed from {actor_ip or 'unknown'}",
                )
                self.session.commit()
            raise AuthenticationError("Invalid account or password.")

        if staff.employment_status != int(EmploymentStatus.ACTIVE):
            self.system_repository.add_log(
                staff_id=staff.staff_id,
                operation_type="auth.login_blocked",
                operation_description="Attempted login by inactive staff.",
            )
            self.session.commit()
            raise AuthenticationError("This account is inactive and cannot sign in.")

        self.system_repository.add_log(
            staff_id=staff.staff_id,
            operation_type="auth.login",
            operation_description=f"Successful login from {actor_ip or 'unknown'}",
        )
        self.session.commit()
        return staff

    def logout(self, staff: Staff | None) -> None:
        if staff is None:
            return
        self.system_repository.add_log(
            staff_id=staff.staff_id,
            operation_type="auth.logout",
            operation_description="User signed out.",
        )
        self.session.commit()
