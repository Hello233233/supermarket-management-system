from __future__ import annotations

from app.models import SystemLog
from app.models.enums import StaffRole
from tests.conftest import seed_member, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


def test_member_form_displays_centralized_level_rules(client, db_session) -> None:
    seed_staff(db_session, staff_id="C001", account="cashier", role=StaffRole.CASHIER.value)
    seed_member(
        db_session,
        member_id="M-GOLD",
        member_phone="13900009999",
        member_level="gold",
        points="1200.00",
    )

    _login(client, account="cashier")

    new_page = client.get("/members/new")
    new_html = new_page.get_data(as_text=True)
    assert new_page.status_code == 200
    assert '<select' in new_html
    assert 'id="member_level"' in new_html
    assert "disabled" in new_html
    assert 'value="standard"' in new_html
    assert "普通会员" in new_html
    assert "0.00 分起" in new_html
    assert 'value="bronze"' in new_html
    assert "铜卡会员" in new_html
    assert "200.00 分起" in new_html
    assert 'value="silver"' in new_html
    assert "银卡会员" in new_html
    assert "500.00 分起" in new_html
    assert 'value="gold"' in new_html
    assert "金卡会员" in new_html
    assert "1000.00 分起" in new_html
    assert 'value="platinum"' in new_html
    assert "白金会员" in new_html
    assert "3000.00 分起" in new_html
    assert 'value="diamond"' in new_html
    assert "钻石会员" in new_html
    assert "6000.00 分起" in new_html
    assert 'name="member_level" value="standard"' in new_html

    edit_page = client.get("/members/M-GOLD/edit")
    edit_html = edit_page.get_data(as_text=True)
    assert edit_page.status_code == 200
    assert 'name="member_level" value="gold"' in edit_html
    assert '<input class="form-control" id="points" name="points"' in edit_html


def test_member_phone_search_throttles_repeated_lookup_without_enumeration(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="C244", account="cashier244", role=StaffRole.CASHIER.value)
    seed_member(
        db_session,
        member_id="M-T244",
        member_phone="13924440000",
        member_level="gold",
    )

    _login(client, account="cashier244")

    low_frequency_lookup = client.get(
        "/api/members/search",
        query_string={"phone": "13924440000"},
    )
    assert low_frequency_lookup.status_code == 200
    assert low_frequency_lookup.get_json()["memberId"] == "M-T244"

    throttled_existing = None
    for _ in range(8):
        throttled_existing = client.get(
            "/api/members/search",
            query_string={"phone": "13924440000"},
        )

    assert throttled_existing is not None
    assert throttled_existing.status_code in {400, 409, 429}
    existing_payload = throttled_existing.get_json()
    assert set(existing_payload) == {"error"}
    assert "M-T244" not in existing_payload["error"]
    assert "13924440000" not in existing_payload["error"]

    throttled_missing = client.get(
        "/api/members/search",
        query_string={"phone": "13924449999"},
    )
    assert throttled_missing.status_code == throttled_existing.status_code
    missing_payload = throttled_missing.get_json()
    assert set(missing_payload) == {"error"}
    assert "13924449999" not in missing_payload["error"]

    throttle_logs = (
        db_session.query(SystemLog)
        .filter(
            SystemLog.operation_type.in_(
                ("member.search_throttled", "member.search.throttled")
            )
        )
        .all()
    )
    if throttle_logs:
        assert throttle_logs[-1].staff_id == "C244"

    client.post("/logout")
    seed_staff(
        db_session,
        staff_id="W244",
        account="warehouse244",
        role=StaffRole.WAREHOUSE.value,
    )
    _login(client, account="warehouse244")
    forbidden = client.get(
        "/api/members/search",
        query_string={"phone": "13924440000"},
    )
    assert forbidden.status_code == 403
