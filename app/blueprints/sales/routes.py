"""Sales routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.models.enums import OrderStatus, StaffRole
from app.policies.rbac import roles_required
from app.services.common import format_quantity
from app.services.sales_query_service import SalesQueryService
from app.services.void_approval_service import VoidApprovalService
from app.services.void_rejection_service import VoidRejectionService
from app.services.void_request_service import VoidRequestService
from app.utils.db import get_session
from app.utils.formatting import format_display, format_filter_datetime

sales_bp = Blueprint("sales", __name__, url_prefix="/sales")


def _payload() -> dict[str, object]:
    if request.is_json:
        return request.get_json(silent=True) or {}
    payload = request.form.to_dict()
    payload.pop("_method", None)
    return payload


def _wants_json() -> bool:
    return request.is_json or "application/json" in request.headers.get("Accept", "")


def _serialize_status(status_code: int) -> dict[str, object]:
    status = OrderStatus(status_code)
    return {"code": int(status), "key": status.key, "label": status.label}


def _serialize_order_summary(order) -> dict[str, object]:
    return {
        "orderId": order.order_id,
        "transactionTime": format_display(order.transaction_time),
        "staffId": order.staff_id,
        "staffName": order.staff.staff_name if order.staff else None,
        "memberId": order.member_id,
        "memberName": order.member.member_name if order.member else None,
        "totalAmount": f"{order.total_amount:.2f}",
        "actualAmount": f"{order.actual_amount:.2f}",
        "orderStatus": _serialize_status(order.order_status),
        "countedInSales": SalesQueryService.counts_toward_sales(order),
        "canRequestVoid": SalesQueryService.can_request_void(order),
    }


def _serialize_order_detail(order) -> dict[str, object]:
    return {
        **_serialize_order_summary(order),
        "items": [
            {
                "orderDetailId": detail.order_detail_id,
                "batchId": detail.batch_id,
                "productId": detail.batch.product_id if detail.batch else None,
                "productName": detail.batch.product.product_name
                if detail.batch and detail.batch.product
                else None,
                "quantity": format_quantity(detail.quantity),
                "salesPrice": f"{detail.sales_price:.2f}",
                "lineTotal": f"{detail.quantity * detail.sales_price:.2f}",
            }
            for detail in sorted(order.order_details, key=lambda item: item.order_detail_id)
        ],
        "promotions": [
            {
                "strategyId": relation.strategy_id,
                "strategyName": relation.strategy.strategy_name if relation.strategy else None,
                "discountAmount": f"{relation.discount_amount:.2f}",
            }
            for relation in sorted(order.promotion_relations, key=lambda item: item.strategy_id)
        ],
        "voidActions": {
            "canRequest": SalesQueryService.can_request_void(order),
            "canApprove": SalesQueryService.can_review_void(order),
            "canReject": SalesQueryService.can_review_void(order),
        },
    }


@sales_bp.get("")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER, StaffRole.FINANCE)
def list_sales():
    service = SalesQueryService(get_session())
    result = service.list_orders(request.args)
    filter_values = {
        "start": format_filter_datetime(result.filters.start, is_end=False),
        "end": format_filter_datetime(result.filters.end, is_end=True),
    }
    if _wants_json():
        return jsonify(
            {
                "filters": {
                    "status": result.filters.status,
                    "staffId": result.filters.staff_id,
                    "name": result.filters.name,
                    "start": filter_values["start"],
                    "end": filter_values["end"],
                    "page": result.filters.page,
                    "pageSize": result.filters.page_size,
                },
                "total": result.total,
                "totalPages": result.total_pages,
                "orders": [_serialize_order_summary(order) for order in result.items],
            }
        )
    return render_template(
        "sales/list.html",
        page_title="销售订单",
        orders=result.items,
        filters=result.filters,
        filter_values=filter_values,
        total=result.total,
        total_pages=result.total_pages,
        has_previous=result.has_previous,
        has_next=result.has_next,
        OrderStatus=OrderStatus,
    )


@sales_bp.get("/<order_id>")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER, StaffRole.FINANCE)
def sales_detail(order_id: str):
    order = SalesQueryService(get_session()).get_order(order_id)
    if _wants_json():
        return jsonify(_serialize_order_detail(order))
    return render_template(
        "sales/detail.html",
        page_title=f"订单 {order.order_id}",
        order=order,
        OrderStatus=OrderStatus,
        StaffRole=StaffRole,
        can_request_void=SalesQueryService.can_request_void(order),
        can_review_void=SalesQueryService.can_review_void(order),
        counted_in_sales=SalesQueryService.counts_toward_sales(order),
    )


@sales_bp.post("/<order_id>/void-request")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def request_void(order_id: str):
    result = VoidRequestService(get_session()).submit(
        order_id,
        _payload(),
        actor_id=g.current_staff.staff_id,
    )
    if _wants_json():
        return jsonify(result)
    flash(f"订单 {order_id} 已提交作废审批。", "warning")
    return redirect(url_for("sales.sales_detail", order_id=order_id))


@sales_bp.post("/<order_id>/void-approve")
@roles_required(StaffRole.ADMIN)
def approve_void(order_id: str):
    result = VoidApprovalService(get_session()).approve(
        order_id,
        _payload(),
        actor_id=g.current_staff.staff_id,
    )
    if _wants_json():
        return jsonify(result)
    flash(f"已批准订单 {order_id} 作废。", "success")
    return redirect(url_for("sales.sales_detail", order_id=order_id))


@sales_bp.post("/<order_id>/void-reject")
@roles_required(StaffRole.ADMIN)
def reject_void(order_id: str):
    result = VoidRejectionService(get_session()).reject(
        order_id,
        _payload(),
        actor_id=g.current_staff.staff_id,
    )
    if _wants_json():
        return jsonify(result)
    flash(f"已驳回订单 {order_id} 的作废申请。", "success")
    return redirect(url_for("sales.sales_detail", order_id=order_id))
