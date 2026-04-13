"""Promotion routes."""

from __future__ import annotations

from flask import Blueprint, jsonify

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.repositories.promotion_repository import PromotionRepository
from app.services.promotion_engine import PromotionEngine
from app.utils.db import get_session

promotions_bp = Blueprint("promotions", __name__, url_prefix="/promotions")


@promotions_bp.get("/active")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER, StaffRole.FINANCE)
def active_promotions():
    promotions = PromotionEngine(PromotionRepository(get_session())).list_active_promotions()
    return jsonify(
        {
            "promotions": [
                {
                    "strategyId": item.strategy_id,
                    "strategyName": item.strategy_name,
                    "discountType": item.discount_type,
                    "discountValue": str(item.discount_value)
                    if item.discount_value is not None
                    else None,
                    "thresholdAmount": str(item.threshold_amount)
                    if item.threshold_amount is not None
                    else None,
                    "memberLevelReq": item.member_level_req,
                    "productId": item.product_id,
                }
                for item in promotions
            ]
        }
    )
