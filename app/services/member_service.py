"""Member management service."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from math import ceil
from typing import Any

from sqlalchemy.orm import Session

from app.models.member import Member
from app.repositories.member_repository import MemberRepository
from app.repositories.system_repository import SystemRepository
from app.services.member_level_service import MemberLevelService
from app.utils.errors import ConflictError, NotFoundError, ValidationError


@dataclass(slots=True)
class MemberListFilters:
    query: str = ""
    keywords: tuple[str, ...] = ()
    page: int = 1
    page_size: int = 20
    level: str | None = None


@dataclass(slots=True)
class MemberListResult:
    items: list[Member]
    filters: MemberListFilters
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


class MemberService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.members = MemberRepository(session)
        self.system = SystemRepository(session)

    def list_members(self, payload: Mapping[str, object] | None = None) -> MemberListResult:
        filters = self._parse_list_filters(payload or {})
        items, total = self.members.list_filtered(
            keywords=filters.keywords,
            page=filters.page,
            page_size=filters.page_size,
            level=filters.level,
        )

        if total and filters.page > max(1, ceil(total / filters.page_size)):
            filters.page = max(1, ceil(total / filters.page_size))
            items, total = self.members.list_filtered(
                keywords=filters.keywords,
                page=filters.page,
                page_size=filters.page_size,
                level=filters.level,
            )

        return MemberListResult(items=items, filters=filters, total=total)

    def get_member(self, member_id: str) -> Member:
        member = self.members.get_by_id(member_id)
        if member is None:
            raise NotFoundError(f"未找到会员 {member_id}。")
        return member

    def get_next_member_id(self, *, today: date | None = None) -> str:
        current_day = today or date.today()
        prefix = f"VIP{current_day.strftime('%Y%m%d')}"
        max_sequence = 0

        for member_id in self.members.list_member_ids():
            match = re.fullmatch(rf"{prefix}(\d{{4}})", member_id)
            if not match:
                continue
            max_sequence = max(max_sequence, int(match.group(1)))

        return f"{prefix}{max_sequence + 1:04d}"

    def find_by_phone(self, member_phone: str) -> Member:
        phone = member_phone.strip()
        if not phone:
            raise ValidationError("手机号不能为空。")
        member = self.members.get_by_phone(phone)
        if member is None:
            raise NotFoundError(f"未找到手机号为 {phone} 的会员。")
        return member

    def create_member(self, payload: Mapping[str, object], *, actor_id: str) -> Member:
        member_id = self.get_next_member_id()
        if self.members.get_by_id(member_id):
            raise ConflictError(f"会员 {member_id} 已存在。")

        member_phone = str(payload.get("member_phone", "")).strip()
        if not member_phone:
            raise ValidationError("手机号不能为空。")
        if self.members.phone_exists(member_phone):
            raise ConflictError(f"手机号 {member_phone} 已存在。")

        points = self._parse_points(payload.get("points", "0.00"))
        if "member_level" in payload:
            MemberLevelService.validate_optional_level_key(payload.get("member_level"))
        member = Member(
            member_id=member_id,
            member_name=str(payload.get("member_name", "")).strip(),
            birthday=self._parse_date(payload.get("birthday")),
            member_phone=member_phone,
            points=points,
            member_level=MemberLevelService.resolve_level(points),
        )
        self._validate_member(member)
        self.members.add(member)
        self.system.add_log(
            staff_id=actor_id,
            operation_type="member.create",
            operation_description=f"已创建会员 {member.member_id}",
        )
        self.session.commit()
        return member

    def update_member(
        self, member_id: str, payload: Mapping[str, object], *, actor_id: str
    ) -> Member:
        member = self.get_member(member_id)

        # Never allow member_id to be changed via update
        safe_payload = dict(payload)
        safe_payload.pop("member_id", None)
        safe_payload.pop("memberId", None)

        if "member_name" in safe_payload:
            member.member_name = str(safe_payload.get("member_name", "")).strip()
        if "birthday" in safe_payload:
            member.birthday = self._parse_date(safe_payload.get("birthday"))
        if "member_phone" in safe_payload:
            member_phone = str(safe_payload.get("member_phone", "")).strip()
            if not member_phone:
                raise ValidationError("手机号不能为空。")
            if self.members.phone_exists(member_phone, exclude_member_id=member_id):
                raise ConflictError(f"手机号 {member_phone} 已存在。")
            member.member_phone = member_phone
        if "points" in safe_payload and safe_payload.get("points") not in (None, ""):
            member.points = self._parse_points(safe_payload.get("points"))
        if "member_level" in safe_payload:
            MemberLevelService.validate_optional_level_key(safe_payload.get("member_level"))
        MemberLevelService.apply_to_member(member)

        self._validate_member(member)
        self.system.add_log(
            staff_id=actor_id,
            operation_type="member.update",
            operation_description=f"已更新会员 {member.member_id}",
        )
        self.session.commit()
        return member

    def delete_member(self, member_id: str, *, actor_id: str) -> None:
        member = self.get_member(member_id)
        if self.members.has_order_history(member_id):
            raise ConflictError("存在订单历史的会员不可删除。")
        self.session.delete(member)
        self.system.add_log(
            staff_id=actor_id,
            operation_type="member.delete",
            operation_description=f"已删除会员 {member.member_id}",
        )
        self.session.commit()

    @staticmethod
    def _parse_date(raw: object) -> date | None:
        if raw in (None, ""):
            return None
        normalized = str(raw).strip()
        normalized = (
            normalized.replace("年", "/")
            .replace("月", "/")
            .replace("日", "")
            .replace("-", "/")
            .replace(".", "/")
        )
        try:
            year_text, month_text, day_text = normalized.split("/")
            return date(int(year_text), int(month_text), int(day_text))
        except (TypeError, ValueError) as exc:
            raise ValidationError("生日必须使用 YYYY-MM-DD 或 YYYY/MM/DD 格式。") from exc

    @staticmethod
    def _parse_points(raw: object) -> Decimal:
        try:
            points = Decimal(str(raw))
        except Exception as exc:  # pragma: no cover
            raise ValidationError("积分格式不正确。") from exc
        if points < 0:
            raise ValidationError("积分不能为负数。")
        return points

    @staticmethod
    def _validate_member(member: Member) -> None:
        if not member.member_name:
            raise ValidationError("会员姓名不能为空。")
        if not member.member_phone:
            raise ValidationError("手机号不能为空。")
        if not member.member_level:
            raise ValidationError("会员等级不能为空。")
        MemberLevelService.validate_level_key(member.member_level)

    def _parse_list_filters(self, payload: Mapping[str, object]) -> MemberListFilters:
        query = str(payload.get("q", "") or "").strip()
        raw_level = str(payload.get("level", "") or "").strip()
        level: str | None = None
        if raw_level:
            if raw_level not in MemberLevelService.rule_keys():
                raise ValidationError("会员等级不正确。")
            level = raw_level
        return MemberListFilters(
            query=query,
            keywords=tuple(self._split_keywords(query)),
            page=self._parse_positive_int(payload.get("page"), default=1),
            level=level,
        )

    @staticmethod
    def _split_keywords(query: str) -> list[str]:
        return [keyword for keyword in re.split(r"\s+", query) if keyword]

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
