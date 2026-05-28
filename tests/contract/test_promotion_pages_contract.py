from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from flask import render_template

from app.models.enums import PromotionType, RecordStatus, StaffRole
from app.models.promotion import PromotionStrategy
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
    assert 'id="promotion-search"' in product_html
    assert 'name="q"' in product_html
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


def test_promotion_list_paginates_twenty_per_page_and_preserves_filters(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    for index in range(1, 22):
        seed_promotion(
            db_session,
            strategy_id=f"PROMO-PAGE-{index:02d}",
            strategy_name=f"Page Promotion {index:02d}",
        )

    _login(client, account="finance")

    first = client.get("/promotions", query_string={"q": "Page", "page": "1"})
    first_html = first.get_data(as_text=True)
    assert first.status_code == 200
    assert "当前共 21 条策略记录，每页 20 条。" in first_html
    assert "Page Promotion 21" in first_html
    assert "Page Promotion 01" not in first_html
    assert "第 1 / 2 页" in first_html
    assert "跳至" in first_html
    assert "q=Page" in first_html

    second = client.get("/promotions", query_string={"q": "Page", "page": "2"})
    second_html = second.get_data(as_text=True)
    assert second.status_code == 200
    assert "Page Promotion 01" in second_html
    assert "Page Promotion 21" not in second_html
    assert "第 2 / 2 页" in second_html

    json_response = client.get(
        "/promotions",
        query_string={"q": "Page", "page": "2"},
        headers={"Accept": "application/json"},
    )
    payload = json_response.get_json()
    assert json_response.status_code == 200
    assert payload["total"] == 21
    assert payload["totalPages"] == 2
    assert payload["hasPrevious"] is True
    assert payload["hasNext"] is False
    assert payload["filters"]["page"] == 2
    assert payload["filters"]["pageSize"] == 20
    assert len(payload["strategies"]) == 1


def test_promotion_list_status_filter_active(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_promotion(
        db_session,
        strategy_id="PROMO-ACTIVE",
        strategy_name="Active Promotion",
        status=1,
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-INACTIVE",
        strategy_name="Inactive Promotion",
        status=0,
    )

    _login(client, account="finance")
    active_page = client.get("/promotions", query_string={"status": "active"})
    active_html = active_page.get_data(as_text=True)
    assert active_page.status_code == 200
    assert "Active Promotion" in active_html
    assert "Inactive Promotion" not in active_html


def test_promotion_list_status_filter_inactive(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_promotion(
        db_session,
        strategy_id="PROMO-ACTIVE2",
        strategy_name="Active Two",
        status=1,
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-INACTIVE2",
        strategy_name="Inactive Two",
        status=0,
    )

    _login(client, account="finance")
    inactive_page = client.get("/promotions", query_string={"status": "inactive"})
    inactive_html = inactive_page.get_data(as_text=True)
    assert inactive_page.status_code == 200
    assert "Inactive Two" in inactive_html
    assert "Active Two" not in inactive_html


def test_promotion_list_status_all_shows_both(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_promotion(
        db_session,
        strategy_id="PROMO-ALL-A",
        strategy_name="All Active",
        status=1,
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-ALL-I",
        strategy_name="All Inactive",
        status=0,
    )

    _login(client, account="finance")
    all_page = client.get("/promotions", query_string={"status": "all"})
    all_html = all_page.get_data(as_text=True)
    assert all_page.status_code == 200
    assert "All Active" in all_html
    assert "All Inactive" in all_html


def test_promotion_list_status_badges_have_color_classes(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_promotion(
        db_session,
        strategy_id="PROMO-BADGE-A",
        strategy_name="Badge Active",
        status=1,
    )
    seed_promotion(
        db_session,
        strategy_id="PROMO-BADGE-I",
        strategy_name="Badge Inactive",
        status=0,
    )

    _login(client, account="finance")
    page = client.get("/promotions")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "text-bg-success" in html
    assert "text-bg-secondary" in html


def test_promotion_list_has_status_filter_control(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    page = client.get("/promotions")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert 'id="promotion-status"' in html or 'name="status"' in html


def test_promotion_form_has_permanent_effect_control(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    new_page = client.get("/promotions/new")
    new_html = new_page.get_data(as_text=True)
    assert new_page.status_code == 200
    assert "永久生效" in new_html

    seed_product_graph(db_session)
    strategy = seed_promotion(
        db_session,
        strategy_id="PROMO-PERM-TEST",
        strategy_name="Permanent Test",
    )
    with app.test_request_context():
        edit_html = render_template(
            "promotions/form.html",
            strategy=strategy,
            products=[],
            member_level_rules=MemberLevelService.rules(),
            form_action="/promotions/PROMO-PERM-TEST",
        )
    assert "永久生效" in edit_html


def test_promotion_form_error_echo_preserves_permanent_state(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)

    _login(client, account="finance")
    invalid_create = client.post(
        "/promotions",
        data={
            "strategy_id": "PROMO-ERR-PERM",
            "strategy_name": "",
            "discount_type": "discount",
            "discount_value": "10",
            "start_time": "2026/04/01",
            "end_time": "2026/04/30",
            "status": "1",
            "permanent": "1",
        },
    )
    invalid_html = invalid_create.get_data(as_text=True)
    assert invalid_create.status_code == 400
    assert "策略名称不能为空" in invalid_html
    assert 'data-promotion-form-error' in invalid_html


def test_promotion_form_permanent_hint_text(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    page = client.get("/promotions/new")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "非永久生效促销必须填写结束时间" in html
    assert "默认给30天" not in html
    assert "9999/12/31" not in html


def test_promotion_json_serializes_permanent_null_end_and_business_status(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    now = datetime.utcnow()
    strategy = PromotionStrategy(
        strategy_id="PROMO-PERM-JSON",
        strategy_name="Permanent JSON",
        discount_type=PromotionType.DISCOUNT.value,
        discount_value=Decimal("0.10"),
        threshold_amount=Decimal("100.00"),
        start_time=now - timedelta(days=1),
        end_time=None,
        is_permanent_flag=True,
        status=RecordStatus.ACTIVE.value,
    )
    db_session.add(strategy)
    db_session.commit()

    _login(client, account="finance")
    response = client.get("/promotions", headers={"Accept": "application/json"})

    assert response.status_code == 200
    payload = response.get_json()
    item = next(
        entry for entry in payload["strategies"] if entry["strategyId"] == strategy.strategy_id
    )
    assert item["isPermanent"] is True
    assert item["endTime"] is None
    assert item["endTimeDisplay"] == "永久生效"
    assert item["businessStatus"] == "permanent-active"
    assert item["businessStatusLabel"] == "永久生效"


def test_promotion_json_strips_fractional_seconds_from_datetime_fields(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="F241", account="finance241", role=StaffRole.FINANCE.value)
    strategy = PromotionStrategy(
        strategy_id="PROMO-MICRO-JSON",
        strategy_name="Microsecond JSON",
        discount_type=PromotionType.DISCOUNT.value,
        discount_value=Decimal("0.10"),
        threshold_amount=Decimal("100.00"),
        start_time=datetime(2026, 6, 1, 8, 30, 45, 123456),
        end_time=datetime(2026, 6, 15, 23, 59, 59, 987654),
        is_permanent_flag=False,
        status=RecordStatus.ACTIVE.value,
    )
    db_session.add(strategy)
    db_session.commit()

    _login(client, account="finance241")
    response = client.get("/promotions", headers={"Accept": "application/json"})

    assert response.status_code == 200
    payload = response.get_json()
    item = next(
        entry for entry in payload["strategies"] if entry["strategyId"] == strategy.strategy_id
    )
    assert item["startTime"] == "2026-06-01 08:30:45"
    assert item["endTime"] == "2026-06-15 23:59:59"
    assert item["endTimeDisplay"] == item["endTime"]
    assert "." not in item["startTime"]
    assert "." not in item["endTime"]
    assert "." not in item["endTimeDisplay"]


def test_promotion_list_has_derived_status_controls_and_permanent_instant_filter(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    page = client.get("/promotions")
    html = page.get_data(as_text=True)

    assert page.status_code == 200
    assert 'name="status" value="expired"' in html
    assert 'name="status" value="not_started"' in html
    assert 'data-permanent-filter' in html
    assert "URLSearchParams" in html
    assert "permanentToggle.addEventListener" in html


def test_promotion_list_and_detail_show_derived_status_labels(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    now = datetime.utcnow()
    strategies = [
        PromotionStrategy(
            strategy_id="PROMO-STATUS-PERM",
            strategy_name="Permanent Active",
            discount_type=PromotionType.DISCOUNT.value,
            discount_value=Decimal("0.10"),
            threshold_amount=Decimal("100.00"),
            start_time=now - timedelta(days=1),
            end_time=None,
            is_permanent_flag=True,
            status=RecordStatus.ACTIVE.value,
        ),
        PromotionStrategy(
            strategy_id="PROMO-STATUS-FUTURE",
            strategy_name="Future Permanent",
            discount_type=PromotionType.DISCOUNT.value,
            discount_value=Decimal("0.10"),
            threshold_amount=Decimal("100.00"),
            start_time=now + timedelta(days=1),
            end_time=None,
            is_permanent_flag=True,
            status=RecordStatus.ACTIVE.value,
        ),
        PromotionStrategy(
            strategy_id="PROMO-STATUS-EXPIRED",
            strategy_name="Expired Normal",
            discount_type=PromotionType.DISCOUNT.value,
            discount_value=Decimal("0.10"),
            threshold_amount=Decimal("100.00"),
            start_time=now - timedelta(days=4),
            end_time=now - timedelta(days=1),
            is_permanent_flag=False,
            status=RecordStatus.ACTIVE.value,
        ),
        PromotionStrategy(
            strategy_id="PROMO-STATUS-INACTIVE",
            strategy_name="Inactive Normal",
            discount_type=PromotionType.DISCOUNT.value,
            discount_value=Decimal("0.10"),
            threshold_amount=Decimal("100.00"),
            start_time=now - timedelta(days=1),
            end_time=now + timedelta(days=1),
            is_permanent_flag=False,
            status=RecordStatus.INACTIVE.value,
        ),
    ]
    db_session.add_all(strategies)
    db_session.commit()

    _login(client, account="finance")
    list_html = client.get("/promotions").get_data(as_text=True)
    detail_html = client.get("/promotions/PROMO-STATUS-PERM").get_data(as_text=True)
    future_json = client.get(
        "/promotions",
        query_string={"status": "not_started"},
        headers={"Accept": "application/json"},
    ).get_json()

    assert "永久生效" in list_html
    assert "未生效" in list_html
    assert "已过期" in list_html
    assert "停用" in list_html
    assert "永久生效" in detail_html
    future = next(
        item for item in future_json["strategies"] if item["strategyId"] == "PROMO-STATUS-FUTURE"
    )
    assert future["businessStatus"] == "not_started"
    assert future["businessStatusLabel"] == "未生效"


def test_promotion_edit_form_for_permanent_strategy_disables_blank_end_time(
    client,
    db_session,
) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    strategy = PromotionStrategy(
        strategy_id="PROMO-PERM-FORM",
        strategy_name="Permanent Form",
        discount_type=PromotionType.DISCOUNT.value,
        discount_value=Decimal("0.10"),
        threshold_amount=Decimal("100.00"),
        start_time=datetime.utcnow() - timedelta(days=1),
        end_time=None,
        is_permanent_flag=True,
        status=RecordStatus.ACTIVE.value,
    )
    db_session.add(strategy)
    db_session.commit()

    _login(client, account="finance")
    page = client.get("/promotions/PROMO-PERM-FORM/edit")
    html = page.get_data(as_text=True)

    assert page.status_code == 200
    assert 'id="permanent" name="permanent" value="1"' in html
    permanent_input_start = html.index('id="permanent"')
    assert "checked" in html[permanent_input_start : permanent_input_start + 160]
    end_input_start = html.index('id="end_time"')
    assert 'value=""' in html[end_input_start : end_input_start + 260]
    assert "disabled" in html[end_input_start : end_input_start + 260]


# ── Phase 17 T164: Promotion form percentage echo & switch contract tests ──


def test_discount_form_echo_multiplies_by_100(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    strategy = seed_promotion(
        db_session,
        strategy_id="PROMO-ECHO",
        strategy_name="Echo Test",
        discount_type=PromotionType.DISCOUNT.value,
        discount_value="0.03",
        product_id="PRD1",
    )
    _login(client, account="finance")
    edit_page = client.get(f"/promotions/{strategy.strategy_id}/edit")
    html = edit_page.get_data(as_text=True)
    assert edit_page.status_code == 200
    assert 'data-db-discount-value="0.03"' in html
    assert (
        'id="discount_value" name="discount_value" type="number" min="0" '
        'step="0.01" value="3" data-db-discount-value="0.03"'
    ) in html


def test_discount_form_percent_unit_shown(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    new_page = client.get("/promotions/new")
    html = new_page.get_data(as_text=True)
    assert new_page.status_code == 200
    assert 'id="discount_value_hint"' in html
    assert "1-100" in html


def test_reduction_edit_does_not_hydrate_amount_as_discount_percent(
    app, client, db_session
) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_promotion(
        db_session,
        strategy_id="PROMO-RED-EDIT",
        strategy_name="Reduction Edit",
        discount_type=PromotionType.REDUCTION.value,
        discount_value="10.00",
        threshold_amount="100.00",
    )

    _login(client, account="finance")
    edit_page = client.get("/promotions/PROMO-RED-EDIT/edit")
    html = edit_page.get_data(as_text=True)

    assert edit_page.status_code == 200
    assert 'value="10.00" data-db-discount-value=""' in html


def test_discount_type_change_resets_value_from_disabled_state(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    new_page = client.get("/promotions/new")
    html = new_page.get_data(as_text=True)

    assert new_page.status_code == 200
    assert "prevType && prevType !== newType && discountValue)" in html
    assert "!discountValue.disabled" not in html


def test_bogo_form_threshold_disabled(app, client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    strategy = seed_promotion(
        db_session,
        strategy_id="PROMO-BOGO-FORM",
        strategy_name="BOGO Form Test",
        discount_type=PromotionType.BOGO.value,
        discount_value=None,
        threshold_amount="0.00",
        product_id="PRD1",
    )
    _login(client, account="finance")
    edit_page = client.get(f"/promotions/{strategy.strategy_id}/edit")
    html = edit_page.get_data(as_text=True)
    assert edit_page.status_code == 200
    assert 'id="threshold_amount_hint"' in html
    assert "买赠无需门槛金额" in html


def test_reduction_submit_without_threshold_fails(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)

    _login(client, account="finance")
    response = client.post(
        "/promotions",
        data={
            "strategy_id": "PROMO-RED-FAIL",
            "strategy_name": "Reduction No Threshold",
            "discount_type": "reduction",
            "discount_value": "10.00",
            "start_time": "2026/05/15",
            "end_time": "2026/06/15",
            "status": "1",
        },
    )
    html = response.get_data(as_text=True)
    assert "必须填写门槛金额" in html


def test_discount_submit_value_35_creates_strategy(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)

    _login(client, account="finance")
    response = client.post(
        "/promotions",
        data={
            "strategy_id": "PROMO-DISC-35-FORM",
            "strategy_name": "35 Percent Off Form",
            "discount_type": "discount",
            "discount_value": "35",
            "product_id": "PRD1",
            "start_time": "2026/05/15",
            "end_time": "2026/06/15",
            "status": "1",
        },
        follow_redirects=True,
    )
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "优惠 35%" in html
