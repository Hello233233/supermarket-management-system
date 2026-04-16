from __future__ import annotations

from datetime import date

from app.models.member import Member
from app.services.member_service import MemberService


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
            "member_level": "standard",
        },
        actor_id="M1001",
    )

    assert member.birthday == date(2020, 3, 14)
