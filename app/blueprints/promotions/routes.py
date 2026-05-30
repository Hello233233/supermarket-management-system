"""Promotion routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.models.enums import PromotionType, RecordStatus, StaffRole
from app.policies.rbac import roles_required
from app.repositories.product_repository import ProductRepository
from app.repositories.promotion_repository import PromotionRepository
from app.services.member_level_service import MemberLevelService
from app.services.promotion_admin_service import PromotionAdminService
from app.services.promotion_engine import PromotionEngine
from app.utils.db import get_session
from app.utils.errors import AppError, NotFoundError

promotions_bp = Blueprint("promotions", __name__, url_prefix="/promotions")

BUSINESS_STATUS_LABELS = {
    "active": "启用",
    "permanent-active": "永久生效",
    "inactive": "停用",
    "expired": "已过期",
    "not_started": "未生效",
}

BUSINESS_STATUS_BADGES = {
    "active": "text-bg-success",
    "permanent-active": "text-bg-info",
    "inactive": "text-bg-secondary",
    "expired": "text-bg-danger",
    "not_started": "text-bg-warning",
}


def _payload() -> dict[str, object]:
    if request.is_json:
        return request.get_json(silent=True) or {}
    payload = request.form.to_dict()
    payload.pop("_method", None)
    return payload


def _wants_json() -> bool:
    return request.is_json or "application/json" in request.headers.get("Accept", "")


def _format_json_datetime(value) -> str | None:
    if value is None:
        return None
    return value.replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")


def _serialize_strategy(item) -> dict[str, object]:
    business_status = PromotionAdminService.derive_business_status(item)
    return {
        "strategyId": item.strategy_id,
        "strategyName": item.strategy_name,
        "discountType": item.discount_type,
        "discountTypeLabel": PromotionType(item.discount_type).label,
        "discountValue": str(item.discount_value) if item.discount_value is not None else None,
        "thresholdAmount": str(item.threshold_amount)
        if item.threshold_amount is not None
        else None,
        "memberLevelReq": item.member_level_req,
        "productId": item.product_id,
        "startTime": _format_json_datetime(item.start_time),
        "endTime": _format_json_datetime(item.end_time),
        "isPermanent": bool(item.is_permanent_flag),
        "endTimeDisplay": (
            "永久生效"
            if item.is_permanent_flag
            else (_format_json_datetime(item.end_time) if item.end_time else "")
        ),
        "businessStatus": business_status,
        "businessStatusLabel": BUSINESS_STATUS_LABELS[business_status],
        "status": item.status,
    }


def _business_status(item) -> str:
    return PromotionAdminService.derive_business_status(item)


def _business_status_label(item) -> str:
    return BUSINESS_STATUS_LABELS[_business_status(item)]


def _business_status_badge(item) -> str:
    return BUSINESS_STATUS_BADGES[_business_status(item)]


def _search_query() -> str:
    return str(request.args.get("q") or "").strip()


def _search_filters() -> dict[str, object]:
    return {
        "query": _search_query(),
        "status": request.args.get("status") or "all",
        "start": str(request.args.get("start") or "").strip() or None,
        "end": str(request.args.get("end") or "").strip() or None,
        "permanent": request.args.get("permanent") or None,
        "page": PromotionAdminService._parse_positive_int(request.args.get("page"), default=1),
        "pageSize": 20,
    }


def _promotion_list_result(session):
    filters = _search_filters()
    start_date = PromotionAdminService._parse_date(filters["start"])  # type: ignore[arg-type]
    end_date = PromotionAdminService._parse_date(filters["end"])  # type: ignore[arg-type]
    result = PromotionAdminService(session).list_strategy_page(
        query=_search_query(),
        status=str(filters["status"]) if filters["status"] != "all" else None,
        start_date=start_date,
        end_date=end_date,
        permanent=str(filters["permanent"]) if filters["permanent"] else None,
        page=int(filters["page"]),
        page_size=int(filters["pageSize"]),
    )
    filters["page"] = result.filters.page
    filters["pageSize"] = result.filters.page_size
    return filters, result


def _promotion_filter_query(filters: dict[str, object]) -> dict[str, object]:
    query: dict[str, object] = {}
    mappings = (
        ("q", "query"),
        ("status", "status"),
        ("start", "start"),
        ("end", "end"),
        ("permanent", "permanent"),
    )
    for query_key, filter_key in mappings:
        value = filters.get(filter_key)
        if value not in (None, "", "all"):
            query[query_key] = value
    return query


def _render_promotions_list(session, *, status_code: int = 200):
    filters, result = _promotion_list_result(session)
    filter_query = _promotion_filter_query(filters)
    page = int(filters["page"])
    return (
        render_template(
            "promotions/list.html",
            page_title="促销策略",
            strategies=result.items,
            filters=filters,
            total=result.total,
            total_pages=result.total_pages,
            has_previous=result.has_previous,
            has_next=result.has_next,
            previous_url=url_for(
                "promotions.list_promotions",
                **{**filter_query, "page": page - 1},
            ),
            next_url=url_for(
                "promotions.list_promotions",
                **{**filter_query, "page": page + 1},
            ),
            business_status=_business_status,
            business_status_label=_business_status_label,
            business_status_badge=_business_status_badge,
            PromotionType=PromotionType,
        ),
        status_code,
    )


def _render_promotion_form(
    session,
    *,
    strategy=None,
    form_values: dict[str, object] | None = None,
    form_error: str | None = None,
    status_code: int = 200,
):
    products = ProductRepository(session).list_all()
    from datetime import date as date_type

    if strategy is None:
        form_title = "新增促销策略"
        submit_label = "创建策略"
        form_action = url_for("promotions.create_promotion")
        back_url = url_for("promotions.list_promotions")
        if form_values is None:
            next_id = PromotionAdminService(session).generate_next_strategy_id()
            form_values = {
                "strategy_id": next_id,
                "start_time": date_type.today().strftime("%Y/%m/%d"),
            }
    else:
        form_title = f"编辑促销策略 {strategy.strategy_id}"
        submit_label = "保存修改"
        form_action = url_for(
            "promotions.update_promotion",
            strategy_id=strategy.strategy_id,
        )
        back_url = url_for("promotions.promotion_detail", strategy_id=strategy.strategy_id)

    return (
        render_template(
            "promotions/form.html",
            page_title=form_title,
            products=products,
            member_level_rules=MemberLevelService.rules(),
            strategy=strategy,
            form_values=form_values or {},
            form_error=form_error,
            form_title=form_title,
            submit_label=submit_label,
            form_action=form_action,
            back_url=back_url,
            PromotionType=PromotionType,
            RecordStatus=RecordStatus,
        ),
        status_code,
    )


@promotions_bp.get("")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def list_promotions():
    session = get_session()
    if _wants_json():
        filters, result = _promotion_list_result(session)
        return jsonify(
            {
                "query": filters["query"],
                "status": filters["status"],
                "start": filters["start"],
                "end": filters["end"],
                "permanent": filters["permanent"],
                "filters": filters,
                "total": result.total,
                "totalPages": result.total_pages,
                "hasPrevious": result.has_previous,
                "hasNext": result.has_next,
                "strategies": [_serialize_strategy(item) for item in result.items],
            }
        )
    return _render_promotions_list(session)


@promotions_bp.get("/new")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def new_promotion():
    return _render_promotion_form(get_session())


@promotions_bp.get("/<strategy_id>")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def promotion_detail(strategy_id: str):
    session = get_session()
    strategy = PromotionRepository(session).get_by_id(strategy_id)
    if strategy is None:
        raise NotFoundError(f"未找到促销策略 {strategy_id}。")
    if _wants_json():
        return jsonify(_serialize_strategy(strategy))
    return render_template(
        "promotions/detail.html",
        page_title=f"促销策略 {strategy.strategy_id}",
        strategy=strategy,
        business_status=_business_status(strategy),
        business_status_label=_business_status_label(strategy),
        business_status_badge=_business_status_badge(strategy),
        PromotionType=PromotionType,
    )


@promotions_bp.get("/<strategy_id>/edit")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def edit_promotion(strategy_id: str):
    session = get_session()
    strategy = PromotionRepository(session).get_by_id(strategy_id)
    if strategy is None:
        raise NotFoundError(f"未找到促销策略 {strategy_id}。")
    return _render_promotion_form(session, strategy=strategy)


@promotions_bp.post("")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def create_promotion():
    session = get_session()
    payload = _payload()
    next_id = PromotionAdminService(session).generate_next_strategy_id()
    payload["strategy_id"] = next_id
    payload["strategyId"] = next_id
    try:
        strategy = PromotionAdminService(session).create_strategy(
            payload,
            actor_id=g.current_staff.staff_id,
        )
    except AppError as error:
        if _wants_json():
            raise
        return _render_promotion_form(
            session,
            form_values=payload,
            form_error=error.message,
            status_code=int(error.status_code),
        )
    if _wants_json():
        return jsonify({"strategyId": strategy.strategy_id, "status": "created"}), 201
    flash(f"已创建促销策略 {strategy.strategy_id}。", "success")
    return redirect(url_for("promotions.promotion_detail", strategy_id=strategy.strategy_id))


@promotions_bp.route("/<strategy_id>", methods=["PATCH", "POST"])
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def update_promotion(strategy_id: str):
    session = get_session()
    payload = _payload()
    try:
        strategy = PromotionAdminService(session).update_strategy(
            strategy_id,
            payload,
            actor_id=g.current_staff.staff_id,
        )
    except AppError as error:
        if _wants_json() or request.method == "PATCH":
            raise
        strategy = PromotionRepository(session).get_by_id(strategy_id)
        if strategy is None:
            raise
        return _render_promotion_form(
            session,
            strategy=strategy,
            form_values={"strategy_id": strategy_id, **payload},
            form_error=error.message,
            status_code=int(error.status_code),
        )
    if _wants_json() or request.method == "PATCH":
        return jsonify({"strategyId": strategy.strategy_id, "status": "updated"})
    flash(f"已更新促销策略 {strategy.strategy_id}。", "success")
    return redirect(url_for("promotions.promotion_detail", strategy_id=strategy.strategy_id))


@promotions_bp.get("/active")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER, StaffRole.FINANCE)
def active_promotions():
    promotions = PromotionEngine(PromotionRepository(get_session())).list_active_promotions()
    return jsonify({"promotions": [_serialize_strategy(item) for item in promotions]})
