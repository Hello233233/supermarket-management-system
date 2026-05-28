"""Supplier routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.models.enums import BusinessStatus, StaffRole
from app.policies.rbac import roles_required
from app.services.supplier_service import SupplierService
from app.utils.db import get_session
from app.utils.errors import ValidationError

suppliers_bp = Blueprint("suppliers", __name__, url_prefix="/suppliers")


def _normalize_business_status(raw_value: object) -> int:
    try:
        status = int(raw_value)
    except (TypeError, ValueError) as exc:
        raise ValidationError("供应商状态不正确。") from exc
    if status not in {int(item) for item in BusinessStatus}:
        raise ValidationError("供应商状态不正确。")
    return status


def _payload() -> dict[str, object]:
    if request.is_json:
        payload = request.get_json(silent=True) or {}
    else:
        payload = request.form.to_dict()
        if payload.get("_method", "").upper() == "PATCH":
            payload.pop("_method", None)
        if "business_status" in request.form:
            payload["business_status"] = request.form.getlist("business_status")[-1]
    if "business_status" in payload and payload.get("business_status") is not None:
        payload["business_status"] = _normalize_business_status(payload["business_status"])
    return payload


def _supplier_to_dict(supplier) -> dict[str, object]:
    return {
        "supplierId": supplier.supplier_id,
        "companyName": supplier.company_name,
        "contactPerson": supplier.contact_person,
        "contactPhone": supplier.contact_phone,
        "businessStatus": supplier.business_status,
        "address": supplier.address,
        "active": supplier.is_active,
    }


@suppliers_bp.get("")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE)
def list_suppliers():
    service = SupplierService(get_session())
    result = service.list_suppliers(request.args)
    if request.is_json or "application/json" in request.headers.get("Accept", ""):
        return jsonify({"suppliers": [_supplier_to_dict(item) for item in result.items]})
    return render_template(
        "suppliers/list.html",
        page_title="供应商管理",
        suppliers=result.items,
        filters=result.filters,
        total=result.total,
        total_pages=result.total_pages,
        has_previous=result.has_previous,
        has_next=result.has_next,
        BusinessStatus=BusinessStatus,
    )


@suppliers_bp.get("/new")
@roles_required(StaffRole.ADMIN)
def new_supplier():
    return render_template(
        "suppliers/form.html",
        page_title="新增供应商",
        supplier=None,
        next_supplier_id=SupplierService(get_session()).get_next_supplier_id(),
        BusinessStatus=BusinessStatus,
    )


@suppliers_bp.get("/<supplier_id>/edit")
@roles_required(StaffRole.ADMIN)
def edit_supplier(supplier_id: str):
    supplier = SupplierService(get_session()).get_supplier(supplier_id)
    return render_template(
        "suppliers/form.html",
        page_title="编辑供应商",
        supplier=supplier,
        BusinessStatus=BusinessStatus,
    )


@suppliers_bp.post("")
@roles_required(StaffRole.ADMIN)
def create_supplier():
    supplier = SupplierService(get_session()).create_supplier(
        _payload(), actor_id=g.current_staff.staff_id
    )
    if request.is_json:
        return jsonify({"supplierId": supplier.supplier_id, "status": "created"}), 201
    flash(f"已创建供应商 {supplier.supplier_id}。", "success")
    return redirect(url_for("suppliers.list_suppliers"))


@suppliers_bp.route("/<supplier_id>", methods=["PATCH", "POST"])
@roles_required(StaffRole.ADMIN)
def update_supplier(supplier_id: str):
    payload = _payload()
    service = SupplierService(get_session())
    status = "updated"
    if str(payload.get("action", "")).strip() == "disable":
        supplier = service.disable_supplier(supplier_id, actor_id=g.current_staff.staff_id)
        status = "disabled"
    elif (
        payload.get("business_status") == int(BusinessStatus.DISABLED)
        and service.get_supplier(supplier_id).business_status != int(BusinessStatus.DISABLED)
    ):
        update_payload = {
            key: value
            for key, value in payload.items()
            if key not in {"action", "business_status"}
        }
        if update_payload:
            service.update_supplier(supplier_id, update_payload, actor_id=g.current_staff.staff_id)
        supplier = service.disable_supplier(supplier_id, actor_id=g.current_staff.staff_id)
        status = "disabled"
    else:
        supplier = service.update_supplier(supplier_id, payload, actor_id=g.current_staff.staff_id)
    if request.is_json or request.method == "PATCH":
        return jsonify({"supplierId": supplier.supplier_id, "status": status})
    flash(f"已更新供应商 {supplier.supplier_id}。", "success")
    return redirect(url_for("suppliers.list_suppliers"))
