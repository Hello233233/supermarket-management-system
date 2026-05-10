from __future__ import annotations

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
