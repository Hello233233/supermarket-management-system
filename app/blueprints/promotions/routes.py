"""Promotion routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.repositories.product_repository import ProductRepository
from app.repositories.promotion_repository import PromotionRepository
from app.services.member_level_service import MemberLevelService
from app.services.promotion_admin_service import PromotionAdminService
from app.services.promotion_engine import PromotionEngine
from app.utils.db import get_session
from app.utils.errors import AppError, NotFoundError

promotions_bp = Blueprint("promotions", __name__, url_prefix="/promotions")


def _payload() -> dict[str, object]:
    if request.is_json:
        return request.get_json(silent=True) or {}
    payload = request.form.to_dict()
    payload.pop("_method", None)
    return payload


def _wants_json() -> bool:
    return request.is_json or "application/json" in request.headers.get("Accept", "")


def _serialize_strategy(item) -> dict[str, object]:
    return {
        "strategyId": item.strategy_id,
        "strategyName": item.strategy_name,
        "discountType": item.discount_type,
        "discountValue": str(item.discount_value) if item.discount_value is not None else None,
        "thresholdAmount": str(item.threshold_amount)
        if item.threshold_amount is not None
        else None,
        "memberLevelReq": item.member_level_req,
        "productId": item.product_id,
        "startTime": item.start_time.isoformat(),
        "endTime": item.end_time.isoformat(),
        "status": item.status,
    }


def _render_promotions_page(
    session,
    *,
    form_strategy=None,
    form_values: dict[str, object] | None = None,
    form_error: str | None = None,
    status_code: int = 200,
):
    strategies = PromotionAdminService(session).list_strategies()
    products = ProductRepository(session).list_all()
    if form_strategy is None:
        form_title = "新增促销策略"
        submit_label = "创建策略"
        form_action = url_for("promotions.create_promotion")
    else:
        form_title = f"编辑促销策略 {form_strategy.strategy_id}"
        submit_label = "保存修改"
        form_action = url_for(
            "promotions.update_promotion",
            strategy_id=form_strategy.strategy_id,
        )

    return (
        render_template(
            "promotions/list.html",
            page_title="促销策略",
            strategies=strategies,
            products=products,
            member_level_rules=MemberLevelService.rules(),
            form_strategy=form_strategy,
            form_values=form_values or {},
            form_error=form_error,
            form_title=form_title,
            submit_label=submit_label,
            form_action=form_action,
        ),
        status_code,
    )


@promotions_bp.get("")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def list_promotions():
    session = get_session()
    strategies = PromotionAdminService(session).list_strategies()
    if _wants_json():
        return jsonify({"strategies": [_serialize_strategy(item) for item in strategies]})
    return _render_promotions_page(session)


@promotions_bp.get("/<strategy_id>/edit")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def edit_promotion(strategy_id: str):
    session = get_session()
    strategy = PromotionRepository(session).get_by_id(strategy_id)
    if strategy is None:
        raise NotFoundError(f"未找到促销策略 {strategy_id}。")
    return _render_promotions_page(session, form_strategy=strategy)


@promotions_bp.post("")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def create_promotion():
    session = get_session()
    payload = _payload()
    try:
        strategy = PromotionAdminService(session).create_strategy(
            payload,
            actor_id=g.current_staff.staff_id,
        )
    except AppError as error:
        if _wants_json():
            raise
        return _render_promotions_page(
            session,
            form_values=payload,
            form_error=error.message,
            status_code=int(error.status_code),
        )
    if _wants_json():
        return jsonify({"strategyId": strategy.strategy_id, "status": "created"}), 201
    flash(f"已创建促销策略 {strategy.strategy_id}。", "success")
    return redirect(url_for("promotions.list_promotions"))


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
        return _render_promotions_page(
            session,
            form_strategy=strategy,
            form_values={"strategy_id": strategy_id, **payload},
            form_error=error.message,
            status_code=int(error.status_code),
        )
    if _wants_json() or request.method == "PATCH":
        return jsonify({"strategyId": strategy.strategy_id, "status": "updated"})
    flash(f"已更新促销策略 {strategy.strategy_id}。", "success")
    return redirect(url_for("promotions.list_promotions"))


@promotions_bp.get("/active")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER, StaffRole.FINANCE)
def active_promotions():
    promotions = PromotionEngine(PromotionRepository(get_session())).list_active_promotions()
    return jsonify({"promotions": [_serialize_strategy(item) for item in promotions]})
