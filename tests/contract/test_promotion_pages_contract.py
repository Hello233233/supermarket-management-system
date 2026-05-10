from __future__ import annotations

from flask import render_template

from app.models.enums import PromotionType, StaffRole
from app.services.member_level_service import MemberLevelService
from tests.conftest import seed_product_graph, seed_promotion, seed_staff


def _login(client, *, account: str, password: str = "password123") -> None:
    response = client.post("/login", json={"account": account, "password": password})
    assert response.status_code == 200


def test_promotion_form_uses_member_level_rule_options(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    new_page = client.get("/promotions/new")
    new_html = new_page.get_data(as_text=True)

    assert new_page.status_code == 200
    assert 'data-help-module="promotions.form"' in new_html
    assert 'action="/promotions"' in new_html
    assert 'class="d-flex justify-content-between align-items-center mt-4"' in new_html
    assert 'href="/promotions">返回</a>' in new_html
    assert 'id="member_level_req" name="member_level_req"' in new_html
    assert "不限会员等级" in new_html
    assert 'value="standard"' in new_html
    assert "普通会员" in new_html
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


def test_promotion_list_search_and_split_page_navigation(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_promotion(
        db_session,
        strategy_id="PROMO-MILK",
        strategy_name="Milk Product Discount",
        discount_type=PromotionType.DISCOUNT.value,
        product_id="PRD1",
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-GOLD",
        strategy_name="Gold Member Reduction",
        discount_type=PromotionType.REDUCTION.value,
        threshold_amount="100.00",
        member_level_req="gold",
        product_id=None,
    )

    _login(client, account="finance")

    product_search = client.get("/promotions", query_string={"q": "PRD1"})
    product_html = product_search.get_data(as_text=True)
    assert product_search.status_code == 200
    assert 'id="promotion-search" name="q"' in product_html
    assert 'value="PRD1"' in product_html
    assert 'href="/promotions/new"' in product_html
    assert 'href="/promotions/PROMO-MILK"' in product_html
    assert "Milk Product Discount" in product_html
    assert "Gold Member Reduction" not in product_html
    assert 'id="discount_type" name="discount_type"' not in product_html

    type_search = client.get("/promotions", query_string={"q": "reduction"})
    type_html = type_search.get_data(as_text=True)
    assert type_search.status_code == 200
    assert "Gold Member Reduction" in type_html
    assert "Milk Product Discount" not in type_html

    detail_page = client.get("/promotions/PROMO-MILK")
    detail_html = detail_page.get_data(as_text=True)
    assert detail_page.status_code == 200
    assert 'data-help-module="promotions.detail"' in detail_html
    assert 'href="/promotions/PROMO-MILK/edit"' in detail_html
    assert "Milk Product Discount" in detail_html
    assert "PRD1" in detail_html

    edit_page = client.get("/promotions/PROMO-MILK/edit")
    edit_html = edit_page.get_data(as_text=True)
    assert edit_page.status_code == 200
    assert 'data-help-module="promotions.form"' in edit_html
    assert 'action="/promotions/PROMO-MILK"' in edit_html
    assert 'name="_method" value="PATCH"' in edit_html
