"""POS routes."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, render_template, request

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.services.checkout_service import CheckoutService
from app.services.pos_catalog_service import PosCatalogService
from app.utils.db import get_session
from app.utils.errors import ValidationError
from app.utils.formatting import format_display

pos_bp = Blueprint("pos", __name__)


@pos_bp.get("/pos")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def pos_page():
    return render_template("pos/index.html", page_title="收银台")


@pos_bp.get("/api/pos/products")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def lookup_product():
    product_id = str(request.args.get("product_id") or request.args.get("productId") or "").strip()
    if not product_id:
        raise ValidationError("商品编号不能为空。")
    return jsonify(PosCatalogService(get_session()).lookup_product(product_id))


@pos_bp.get("/api/pos/batches/<batch_id>")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def lookup_batch(batch_id: str):
    return jsonify(PosCatalogService(get_session()).lookup_batch(batch_id))


@pos_bp.post("/api/pos/checkout")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def checkout():
    payload = request.get_json(silent=True) or {}
    result = CheckoutService(get_session()).checkout(payload, actor_id=g.current_staff.staff_id)
    return jsonify(result), 201


@pos_bp.post("/api/pos/preview")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def preview():
    payload = request.get_json(silent=True) or {}
    result = CheckoutService(get_session()).preview(payload)
    return jsonify(result)


@pos_bp.get("/pos/checkout-result/<order_id>")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def checkout_result(order_id: str):
    order = CheckoutService(get_session()).get_order(order_id)
    points_earned = order.actual_amount if order.member_id else 0
    return render_template(
        "pos/checkout_result.html",
        page_title="小票摘要",
        order=order,
        points_earned=points_earned,
        format_display=format_display,
    )
