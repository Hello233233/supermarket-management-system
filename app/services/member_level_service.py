"""Centralized member-level rules and point-based resolver."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from app.models.member import Member
from app.utils.errors import ValidationError


@dataclass(frozen=True, slots=True)
class MemberLevelRule:
    level: str
    display_name: str
    min_points: Decimal
    description: str = ""


DEFAULT_MEMBER_LEVEL_RULES: tuple[MemberLevelRule, ...] = (
    MemberLevelRule(
        level="standard",
        display_name="普通会员",
        min_points=Decimal("0.00"),
        description="默认会员等级。",
    ),
    MemberLevelRule(
        level="bronze",
        display_name="铜卡会员",
        min_points=Decimal("200.00"),
        description="累计积分达到 200 后自动升级。",
    ),
    MemberLevelRule(
        level="silver",
        display_name="银卡会员",
        min_points=Decimal("500.00"),
        description="累计积分达到 500 后自动升级。",
    ),
    MemberLevelRule(
        level="gold",
        display_name="金卡会员",
        min_points=Decimal("1000.00"),
        description="累计积分达到 1000 后自动升级。",
    ),
    MemberLevelRule(
        level="platinum",
        display_name="白金会员",
        min_points=Decimal("3000.00"),
        description="累计积分达到 3000 后自动升级。",
    ),
    MemberLevelRule(
        level="diamond",
        display_name="钻石会员",
        min_points=Decimal("6000.00"),
        description="累计积分达到 6000 后自动升级。",
    ),
)


class MemberLevelService:
    """Resolve and validate member levels from one application-owned ruleset."""

    _rules: tuple[MemberLevelRule, ...] = tuple(
        sorted(DEFAULT_MEMBER_LEVEL_RULES, key=lambda rule: rule.min_points)
    )
    _aliases: dict[str, str] = {
        rule.level.lower(): rule.level for rule in _rules
    } | {rule.display_name.lower(): rule.level for rule in _rules}

    @classmethod
    def rules(cls) -> tuple[MemberLevelRule, ...]:
        return cls._rules

    @classmethod
    def rule_keys(cls) -> set[str]:
        return {rule.level for rule in cls._rules}

    @classmethod
    def is_defined_level(cls, raw_level: object) -> bool:
        try:
            cls.validate_level_key(raw_level)
        except ValidationError:
            return False
        return True

    @classmethod
    def validate_optional_level_key(cls, raw_level: object) -> str | None:
        if raw_level in (None, ""):
            return None
        return cls.validate_level_key(raw_level)

    @classmethod
    def validate_level_key(cls, raw_level: object) -> str:
        key = cls._normalize_key(raw_level)
        if key in cls._aliases:
            return cls._aliases[key]
        raise ValidationError(f"会员等级 {raw_level} 未定义。")

    @classmethod
    def resolve_level(cls, points: Decimal | int | float | str) -> str:
        amount = cls._normalize_points(points)
        matched = cls._rules[0]
        for rule in cls._rules:
            if amount >= rule.min_points:
                matched = rule
            else:
                break
        return matched.level

    @classmethod
    def apply_to_member(cls, member: Member) -> str:
        member.member_level = cls.resolve_level(member.points)
        return member.member_level

    @staticmethod
    def _normalize_points(points: Decimal | int | float | str) -> Decimal:
        try:
            amount = Decimal(str(points))
        except Exception as exc:  # pragma: no cover
            raise ValidationError("积分格式不正确。") from exc
        if amount < 0:
            raise ValidationError("积分不能为负数。")
        return amount

    @staticmethod
    def _normalize_key(raw_level: object) -> str:
        key = str(raw_level or "").strip().lower()
        if not key:
            raise ValidationError("会员等级不能为空。")
        return key


def iter_member_level_rules() -> Iterable[MemberLevelRule]:
    return MemberLevelService.rules()
