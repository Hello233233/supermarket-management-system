from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.models.member import Member
from app.services.member_level_service import MemberLevelService
from app.services.member_service import MemberService
from app.services.points_service import PointsService


class StubMemberRepository:
    def __init__(self, member: Member) -> None:
        self.member = member

    def get_by_id(self, member_id: str) -> Member | None:
        return self.member if self.member.member_id == member_id else None


class StubAuditLogs:
    def __init__(self) -> None:
        self.records: list[dict[str, object]] = []

    def record(self, **payload: object) -> None:
        self.records.append(payload)


class StubUnitOfWork:
    def __init__(self, member: Member) -> None:
        self.members = StubMemberRepository(member)
        self.audit_logs = StubAuditLogs()


def test_member_level_resolver_uses_central_thresholds() -> None:
    assert MemberLevelService.resolve_level(Decimal("0.00")) == "standard"
    assert MemberLevelService.resolve_level(Decimal("199.99")) == "standard"
    assert MemberLevelService.resolve_level(Decimal("200.00")) == "bronze"
    assert MemberLevelService.resolve_level(Decimal("499.99")) == "bronze"
    assert MemberLevelService.resolve_level(Decimal("500.00")) == "silver"
    assert MemberLevelService.resolve_level(Decimal("999.99")) == "silver"
    assert MemberLevelService.resolve_level(Decimal("1000.00")) == "gold"
    assert MemberLevelService.resolve_level(Decimal("2999.99")) == "gold"
    assert MemberLevelService.resolve_level(Decimal("3000.00")) == "platinum"
    assert MemberLevelService.resolve_level(Decimal("5999.99")) == "platinum"
    assert MemberLevelService.resolve_level(Decimal("6000.00")) == "diamond"
    assert MemberLevelService.validate_level_key("金卡会员") == "gold"
    assert MemberLevelService.validate_level_key("钻石会员") == "diamond"


def test_member_search_supports_and_keywords(db_session):
    db_session.add_all(
        [
            Member(
                member_id="VIP202604160001",
                member_name="Alice Zhang",
                birthday=date(1995, 1, 1),
                member_phone="13900000001",
                points="10.00",
                member_level="gold",
            ),
            Member(
                member_id="VIP202604160002",
                member_name="Alice Wang",
                birthday=date(1996, 1, 1),
                member_phone="13800000002",
                points="20.00",
                member_level="gold",
            ),
        ]
    )
    db_session.commit()

    result = MemberService(db_session).list_members({"q": "Alice 0001"})

    assert result.total == 1
    assert [member.member_id for member in result.items] == ["VIP202604160001"]
    assert result.filters.keywords == ("Alice", "0001")


def test_get_next_member_id_uses_today_sequence(db_session):
    db_session.add_all(
        [
            Member(
                member_id="VIP202604160001",
                member_name="Alice Zhang",
                birthday=None,
                member_phone="13900000001",
                points="10.00",
                member_level="gold",
            ),
            Member(
                member_id="VIP202604160002",
                member_name="Bob Li",
                birthday=None,
                member_phone="13900000002",
                points="0.00",
                member_level="standard",
            ),
        ]
    )
    db_session.commit()

    next_member_id = MemberService(db_session).get_next_member_id(today=date(2026, 4, 16))

    assert next_member_id == "VIP202604160003"


def test_create_member_accepts_slash_date_format(db_session):
    member = MemberService(db_session).create_member(
        {
            "member_name": "New Member",
            "birthday": "2020/03/14",
            "member_phone": "13900000003",
            "points": "12.50",
            "member_level": "gold",
        },
        actor_id="M1001",
    )

    assert member.birthday == date(2020, 3, 14)
    assert member.member_level == "standard"


def test_member_service_recalculates_level_after_manual_point_edit(db_session):
    db_session.add(
        Member(
            member_id="VIP202604160004",
            member_name="Manual Points",
            birthday=None,
            member_phone="13900000004",
            points=Decimal("995.00"),
            member_level="silver",
        )
    )
    db_session.commit()

    member = MemberService(db_session).update_member(
        "VIP202604160004",
        {"points": "1000.00", "member_level": "standard"},
        actor_id="M1001",
    )

    assert member.points == Decimal("1000.00")
    assert member.member_level == "gold"


def test_points_service_recalculates_level_on_accrual_and_rollback() -> None:
    member = Member(
        member_id="VIP202604160005",
        member_name="Checkout Points",
        birthday=None,
        member_phone="13900000005",
        points=Decimal("990.00"),
        member_level="silver",
    )
    uow = StubUnitOfWork(member)
    points = PointsService(uow)

    points.accrue(member.member_id, Decimal("15.00"), actor_id="A001", source="ORD1")

    assert member.points == Decimal("1005.00")
    assert member.member_level == "gold"

    points.rollback(member.member_id, Decimal("10.00"), actor_id="A001", source="ORD1")

    assert member.points == Decimal("995.00")
    assert member.member_level == "silver"
