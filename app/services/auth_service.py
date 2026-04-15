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
                    operation_description=f"登录失败，来源 {actor_ip or 'unknown'}",
                )
                self.session.commit()
            raise AuthenticationError("账号或密码错误。")

        if staff.employment_status != int(EmploymentStatus.ACTIVE):
            self.system_repository.add_log(
                staff_id=staff.staff_id,
                operation_type="auth.login_blocked",
                operation_description="离职员工尝试登录。",
            )
            self.session.commit()
            raise AuthenticationError("该账号已停用，无法登录。")

        self.system_repository.add_log(
            staff_id=staff.staff_id,
            operation_type="auth.login",
            operation_description=f"登录成功，来源 {actor_ip or 'unknown'}",
        )
        self.session.commit()
        return staff

    def logout(self, staff: Staff | None) -> None:
        if staff is None:
            return
        self.system_repository.add_log(
            staff_id=staff.staff_id,
            operation_type="auth.logout",
            operation_description="用户已退出登录。",
        )
        self.session.commit()
