"""Member management service."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.member import Member
from app.repositories.member_repository import MemberRepository
from app.repositories.system_repository import SystemRepository
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class MemberService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.members = MemberRepository(session)
        self.system = SystemRepository(session)

    def list_members(self) -> list[Member]:
        return self.members.list_all()

    def get_member(self, member_id: str) -> Member:
        member = self.members.get_by_id(member_id)
        if member is None:
            raise NotFoundError(f"Member '{member_id}' was not found.")
        return member

    def find_by_phone(self, member_phone: str) -> Member:
        phone = member_phone.strip()
        if not phone:
            raise ValidationError("Phone number is required.")
        member = self.members.get_by_phone(phone)
        if member is None:
            raise NotFoundError(f"Member with phone '{phone}' was not found.")
        return member

    def create_member(self, payload: Mapping[str, object], *, actor_id: str) -> Member:
        member_id = str(payload.get("member_id", "")).strip()
        if not member_id:
            raise ValidationError("Member ID is required.")
        if self.members.get_by_id(member_id):
            raise ConflictError(f"Member '{member_id}' already exists.")

        member_phone = str(payload.get("member_phone", "")).strip()
        if not member_phone:
            raise ValidationError("Phone number is required.")
        if self.members.phone_exists(member_phone):
            raise ConflictError(f"Phone number '{member_phone}' already exists.")

        member = Member(
            member_id=member_id,
            member_name=str(payload.get("member_name", "")).strip(),
            birthday=self._parse_date(payload.get("birthday")),
            member_phone=member_phone,
            points=self._parse_points(payload.get("points", "0.00")),
            member_level=str(payload.get("member_level", "standard")).strip() or "standard",
        )
        self._validate_member(member)
        self.members.add(member)
        self.system.add_log(
            staff_id=actor_id,
            operation_type="member.create",
            operation_description=f"Created member {member.member_id}",
        )
        self.session.commit()
        return member

    def update_member(
        self, member_id: str, payload: Mapping[str, object], *, actor_id: str
    ) -> Member:
        member = self.get_member(member_id)

        if "member_name" in payload:
            member.member_name = str(payload.get("member_name", "")).strip()
        if "birthday" in payload:
            member.birthday = self._parse_date(payload.get("birthday"))
        if "member_phone" in payload:
            member_phone = str(payload.get("member_phone", "")).strip()
            if not member_phone:
                raise ValidationError("Phone number is required.")
            if self.members.phone_exists(member_phone, exclude_member_id=member_id):
                raise ConflictError(f"Phone number '{member_phone}' already exists.")
            member.member_phone = member_phone
        if "points" in payload and payload.get("points") not in (None, ""):
            member.points = self._parse_points(payload.get("points"))
        if "member_level" in payload:
            member.member_level = str(payload.get("member_level", "")).strip() or "standard"

        self._validate_member(member)
        self.system.add_log(
            staff_id=actor_id,
            operation_type="member.update",
            operation_description=f"Updated member {member.member_id}",
        )
        self.session.commit()
        return member

    def delete_member(self, member_id: str, *, actor_id: str) -> None:
        member = self.get_member(member_id)
        if self.members.has_order_history(member_id):
            raise ConflictError("Members with order history cannot be deleted.")
        self.session.delete(member)
        self.system.add_log(
            staff_id=actor_id,
            operation_type="member.delete",
            operation_description=f"Deleted member {member.member_id}",
        )
        self.session.commit()

    @staticmethod
    def _parse_date(raw: object) -> date | None:
        if raw in (None, ""):
            return None
        try:
            return date.fromisoformat(str(raw))
        except ValueError as exc:
            raise ValidationError("Birthday must use YYYY-MM-DD format.") from exc

    @staticmethod
    def _parse_points(raw: object) -> Decimal:
        try:
            points = Decimal(str(raw))
        except Exception as exc:  # pragma: no cover
            raise ValidationError("Points value is invalid.") from exc
        if points < 0:
            raise ValidationError("Points must not be negative.")
        return points

    @staticmethod
    def _validate_member(member: Member) -> None:
        if not member.member_name:
            raise ValidationError("Member name is required.")
        if not member.member_phone:
            raise ValidationError("Phone number is required.")
        if not member.member_level:
            raise ValidationError("Member level is required.")
