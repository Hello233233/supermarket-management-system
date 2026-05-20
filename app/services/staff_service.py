"""Staff administration service."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from math import ceil
from typing import Any

from sqlalchemy.orm import Session

from app.models.enums import EmploymentStatus, StaffRole
from app.models.staff import Staff
from app.repositories.staff_repository import StaffRepository
from app.repositories.system_repository import SystemRepository
from app.utils.errors import ConflictError, NotFoundError, ValidationError
from app.utils.security import hash_password


@dataclass(slots=True)
class StaffListFilters:
    employment_status: int | None = None
    status_key: str = "all"
    page: int = 1
    page_size: int = 20


@dataclass(slots=True)
class StaffListResult:
    items: list[Staff]
    filters: StaffListFilters
    total: int

    @property
    def total_pages(self) -> int:
        return max(1, ceil(self.total / self.filters.page_size)) if self.total else 1

    @property
    def has_previous(self) -> bool:
        return self.filters.page > 1

    @property
    def has_next(self) -> bool:
        return self.filters.page < self.total_pages


class StaffService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.staff_repository = StaffRepository(session)
        self.system_repository = SystemRepository(session)

    def list_staff(self, payload: Mapping[str, object] | None = None) -> StaffListResult:
        filters = self._parse_list_filters(payload or {})
        items, total = self.staff_repository.list_filtered(
            employment_status=filters.employment_status,
            page=filters.page,
            page_size=filters.page_size,
        )

        if total and filters.page > max(1, ceil(total / filters.page_size)):
            filters.page = max(1, ceil(total / filters.page_size))
            items, total = self.staff_repository.list_filtered(
                employment_status=filters.employment_status,
                page=filters.page,
                page_size=filters.page_size,
            )

        return StaffListResult(items=items, filters=filters, total=total)

    def get_staff(self, staff_id: str) -> Staff:
        staff = self.staff_repository.get_by_id(staff_id)
        if staff is None:
            raise NotFoundError(f"未找到员工 {staff_id}。")
        return staff

    def get_next_staff_id(self) -> str:
        max_number = 1000
        for staff_id in self.staff_repository.list_staff_ids():
            match = re.fullmatch(r"M(\d+)", staff_id)
            if not match:
                continue
            max_number = max(max_number, int(match.group(1)))
        return f"M{max_number + 1:04d}"

    def create_staff(self, payload: Mapping[str, object], *, actor_id: str) -> Staff:
        staff_id = self.get_next_staff_id()
        account = self._required_text(payload, "account", "账号", max_length=50)
        staff_name = self._required_text(payload, "staff_name", "员工姓名", max_length=100)
        phone = self._optional_phone(payload.get("staff_phone"))
        role = self._parse_role(payload.get("role"))
        employment_status = self._parse_employment_status(payload.get("employment_status"))

        if self.staff_repository.get_by_id(staff_id):
            raise ConflictError(f"员工编号 {staff_id} 已存在。")
        if self.staff_repository.account_exists(account):
            raise ConflictError(f"账号 {account} 已存在。")
        if phone and self.staff_repository.phone_exists(phone):
            raise ConflictError(f"手机号 {phone} 已存在。")

        password = self._required_password(payload.get("password"))

        staff = Staff(
            staff_id=staff_id,
            staff_name=staff_name,
            account=account,
            password=hash_password(password),
            staff_auth=role,
            employment_status=employment_status,
            staff_phone=phone,
        )
        self.staff_repository.add(staff)
        self.system_repository.add_log(
            staff_id=actor_id,
            operation_type="staff.create",
            operation_description=f"已创建员工 {staff.staff_id}",
        )
        self.session.commit()
        return staff

    def update_staff(self, staff_id: str, payload: Mapping[str, object], *, actor_id: str) -> Staff:
        staff = self.staff_repository.get_by_id(staff_id)
        if staff is None:
            raise NotFoundError(f"未找到员工 {staff_id}。")

        changes: dict[str, object] = {}
        current_role = int(staff.staff_auth)
        current_employment_status = int(staff.employment_status)
        current_phone = staff.staff_phone
        next_role = current_role
        next_employment_status = current_employment_status

        if "role" in payload and payload["role"] is not None:
            next_role = self._parse_role(payload.get("role"))
        if "employment_status" in payload and payload["employment_status"] is not None:
            next_employment_status = self._parse_employment_status(payload.get("employment_status"))

        if actor_id == staff_id:
            if next_role != current_role:
                raise ValidationError("不能修改自己的角色。")
            if next_employment_status != current_employment_status:
                raise ValidationError("不能修改自己的在职状态。")

        is_current_active_admin = (
            current_role == int(StaffRole.ADMIN)
            and current_employment_status == int(EmploymentStatus.ACTIVE)
        )
        will_remain_active_admin = (
            next_role == int(StaffRole.ADMIN)
            and next_employment_status == int(EmploymentStatus.ACTIVE)
        )
        if (
            is_current_active_admin
            and not will_remain_active_admin
            and self.staff_repository.count_active_admins(exclude_staff_id=staff_id) == 0
        ):
            raise ValidationError("系统必须至少保留一名在职管理员。")

        if "staff_name" in payload and payload["staff_name"]:
            staff.staff_name = self._required_text(
                payload,
                "staff_name",
                "员工姓名",
                max_length=100,
            )
        if "role" in payload and payload["role"] is not None:
            staff.staff_auth = next_role
            if current_role != next_role:
                changes["role"] = {"before": current_role, "after": next_role}
        if "employment_status" in payload and payload["employment_status"] is not None:
            staff.employment_status = next_employment_status
            if current_employment_status != next_employment_status:
                changes["employment_status"] = {
                    "before": current_employment_status,
                    "after": next_employment_status,
                }
        if "staff_phone" in payload:
            phone = self._optional_phone(payload["staff_phone"])
            if phone and self.staff_repository.phone_exists(phone, exclude_staff_id=staff_id):
                raise ConflictError(f"手机号 {phone} 已存在。")
            staff.staff_phone = phone
            if current_phone != phone:
                changes["staff_phone"] = {"before": current_phone, "after": phone}
        if "password" in payload and payload["password"]:
            staff.password = hash_password(self._required_password(payload.get("password")))
            changes["password"] = {"changed": True}

        audit_payload = {
            "message": f"已更新员工 {staff.staff_id}",
            "metadata": {
                "staff_id": staff.staff_id,
                "changed_fields": list(changes),
                "changes": changes,
            },
        }
        self.system_repository.add_log(
            staff_id=actor_id,
            operation_type="staff.update",
            operation_description=json.dumps(audit_payload, ensure_ascii=True, default=str),
        )
        self.session.commit()
        return staff

    @staticmethod
    def _as_text(value: Any) -> str:
        return str(value).strip() if value is not None else ""

    def _required_text(
        self,
        payload: Mapping[str, object],
        key: str,
        label: str,
        *,
        max_length: int,
    ) -> str:
        value = self._as_text(payload.get(key))
        if not value:
            raise ValidationError(f"{label}不能为空。")
        if len(value) > max_length:
            raise ValidationError(f"{label}长度不能超过 {max_length} 个字符。")
        return value

    def _required_password(self, raw_value: Any) -> str:
        password = str(raw_value) if raw_value is not None else ""
        if not password.strip():
            raise ValidationError("密码不能为空。")
        if len(password) < 8:
            raise ValidationError("密码长度至少为 8 位。")
        if len(password) > 128:
            raise ValidationError("密码长度不能超过 128 位。")
        return password

    def _optional_phone(self, raw_value: Any) -> str | None:
        phone = self._as_text(raw_value)
        if not phone:
            return None
        if len(phone) > 20:
            raise ValidationError("手机号长度不能超过 20 个字符。")
        allowed = set("0123456789+-() ")
        if any(character not in allowed for character in phone):
            raise ValidationError("手机号只能包含数字和常见分隔符。")
        return phone

    def _parse_role(self, raw_value: Any) -> int:
        try:
            role = int(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValidationError("角色不正确。") from exc
        if role not in {int(item) for item in StaffRole}:
            raise ValidationError("角色不正确。")
        return role

    def _parse_employment_status(self, raw_value: Any) -> int:
        try:
            employment_status = int(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValidationError("在职状态不正确。") from exc
        if employment_status not in {int(item) for item in EmploymentStatus}:
            raise ValidationError("在职状态不正确。")
        return employment_status

    def _parse_list_filters(self, payload: Mapping[str, object]) -> StaffListFilters:
        status_key = self._as_text(payload.get("status")).lower() or "all"
        page = self._parse_positive_int(payload.get("page"), default=1)

        status_map = {
            "all": None,
            "active": int(EmploymentStatus.ACTIVE),
            "inactive": int(EmploymentStatus.INACTIVE),
        }
        if status_key not in status_map:
            raise ValidationError("员工状态筛选条件不正确。")

        return StaffListFilters(
            employment_status=status_map[status_key],
            status_key=status_key,
            page=page,
        )

    @staticmethod
    def _parse_positive_int(raw_value: Any, *, default: int) -> int:
        if raw_value in (None, ""):
            return default
        try:
            parsed = int(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValidationError("分页参数不正确。") from exc
        if parsed < 1:
            raise ValidationError("分页参数不正确。")
        return parsed
