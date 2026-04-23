from __future__ import annotations

from flask import render_template

from app.models.enums import StaffRole
from app.services.member_level_service import MemberLevelService
from tests.conftest import seed_promotion, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


def test_promotion_form_uses_member_level_rule_options(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    new_page = client.get("/promotions")
    new_html = new_page.get_data(as_text=True)

    assert new_page.status_code == 200
    assert 'id="member_level_req" name="member_level_req"' in new_html
    assert "不限会员等级" in new_html
    assert 'value="standard"' in new_html
    assert "普通会员" in new_html
    assert 'value="gold"' in new_html
    assert "高级会员" in new_html
    assert "1000.00 分起" in new_html

    strategy = seed_promotion(
        db_session,
        strategy_id="PROMO-GOLD",
        strategy_name="Gold Members",
        member_level_req="gold",
    )
    with app.test_request_context():
        edit_html = render_template(
            "promotions/form.html",
            strategy=strategy,
            products=[],
            member_level_rules=MemberLevelService.rules(),
            form_action="/promotions/PROMO-GOLD",
        )

    gold_option_start = edit_html.index('value="gold"')
    assert "selected" in edit_html[gold_option_start : gold_option_start + 120]
