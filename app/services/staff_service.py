"""Staff administration service."""

from __future__ import annotations

from collections.abc import Mapping

from sqlalchemy.orm import Session

from app.models.staff import Staff
from app.repositories.staff_repository import StaffRepository
from app.repositories.system_repository import SystemRepository
from app.utils.errors import ConflictError, NotFoundError, ValidationError
from app.utils.security import hash_password


class StaffService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.staff_repository = StaffRepository(session)
        self.system_repository = SystemRepository(session)

    def list_staff(self) -> list[Staff]:
        return self.staff_repository.list_all()

    def get_staff(self, staff_id: str) -> Staff:
        staff = self.staff_repository.get_by_id(staff_id)
        if staff is None:
            raise NotFoundError(f"Staff '{staff_id}' was not found.")
        return staff

    def create_staff(self, payload: Mapping[str, object], *, actor_id: str) -> Staff:
        staff_id = str(payload["staff_id"])
        account = str(payload["account"])
        phone = str(payload["staff_phone"]) if payload.get("staff_phone") else None

        if self.staff_repository.get_by_id(staff_id):
            raise ConflictError(f"Staff ID '{staff_id}' already exists.")
        if self.staff_repository.account_exists(account):
            raise ConflictError(f"Account '{account}' already exists.")
        if phone and self.staff_repository.phone_exists(phone):
            raise ConflictError(f"Phone number '{phone}' already exists.")

        password = str(payload["password"])
        if len(password) < 8:
            raise ValidationError("Passwords must be at least 8 characters long.")

        staff = Staff(
            staff_id=staff_id,
            staff_name=str(payload["staff_name"]),
            account=account,
            password=hash_password(password),
            staff_auth=int(payload["role"]),
            employment_status=int(payload["employment_status"]),
            staff_phone=phone,
        )
        self.staff_repository.add(staff)
        self.system_repository.add_log(
            staff_id=actor_id,
            operation_type="staff.create",
            operation_description=f"Created staff {staff.staff_id}",
        )
        self.session.commit()
        return staff

    def update_staff(self, staff_id: str, payload: Mapping[str, object], *, actor_id: str) -> Staff:
        staff = self.staff_repository.get_by_id(staff_id)
        if staff is None:
            raise NotFoundError(f"Staff '{staff_id}' was not found.")

        if "staff_name" in payload and payload["staff_name"]:
            staff.staff_name = str(payload["staff_name"])
        if "role" in payload and payload["role"] is not None:
            staff.staff_auth = int(payload["role"])
        if "employment_status" in payload and payload["employment_status"] is not None:
            staff.employment_status = int(payload["employment_status"])
        if "staff_phone" in payload:
            phone = str(payload["staff_phone"]) if payload["staff_phone"] else None
            if phone and self.staff_repository.phone_exists(phone, exclude_staff_id=staff_id):
                raise ConflictError(f"Phone number '{phone}' already exists.")
            staff.staff_phone = phone
        if "password" in payload and payload["password"]:
            password = str(payload["password"])
            if len(password) < 8:
                raise ValidationError("Passwords must be at least 8 characters long.")
            staff.password = hash_password(password)

        self.system_repository.add_log(
            staff_id=actor_id,
            operation_type="staff.update",
            operation_description=f"Updated staff {staff.staff_id}",
        )
        self.session.commit()
        return staff
