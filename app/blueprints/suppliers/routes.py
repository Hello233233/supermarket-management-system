"""Supplier routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.models.enums import BusinessStatus, StaffRole
from app.policies.rbac import roles_required
from app.services.supplier_service import SupplierService
from app.utils.db import get_session

suppliers_bp = Blueprint("suppliers", __name__, url_prefix="/suppliers")


def _payload() -> dict[str, object]:
    if request.is_json:
        return request.get_json(silent=True) or {}
    payload = request.form.to_dict()
    if payload.get("_method", "").upper() == "PATCH":
        payload.pop("_method", None)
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
    suppliers = SupplierService(get_session()).list_suppliers()
    if request.is_json or "application/json" in request.headers.get("Accept", ""):
        return jsonify({"suppliers": [_supplier_to_dict(item) for item in suppliers]})
    return render_template(
        "suppliers/list.html",
        page_title="Suppliers",
        suppliers=suppliers,
        BusinessStatus=BusinessStatus,
    )


@suppliers_bp.get("/new")
@roles_required(StaffRole.ADMIN)
def new_supplier():
    return render_template("suppliers/form.html", page_title="Create Supplier", supplier=None)


@suppliers_bp.get("/<supplier_id>/edit")
@roles_required(StaffRole.ADMIN)
def edit_supplier(supplier_id: str):
    supplier = SupplierService(get_session()).get_supplier(supplier_id)
    return render_template("suppliers/form.html", page_title="Edit Supplier", supplier=supplier)


@suppliers_bp.post("")
@roles_required(StaffRole.ADMIN)
def create_supplier():
    supplier = SupplierService(get_session()).create_supplier(
        _payload(), actor_id=g.current_staff.staff_id
    )
    if request.is_json:
        return jsonify({"supplierId": supplier.supplier_id, "status": "created"}), 201
    flash(f"Created supplier {supplier.supplier_id}.", "success")
    return redirect(url_for("suppliers.list_suppliers"))


@suppliers_bp.route("/<supplier_id>", methods=["PATCH", "POST"])
@roles_required(StaffRole.ADMIN)
def update_supplier(supplier_id: str):
    payload = _payload()
    service = SupplierService(get_session())
    if str(payload.get("action", "")).strip() == "disable":
        supplier = service.disable_supplier(supplier_id, actor_id=g.current_staff.staff_id)
    else:
        supplier = service.update_supplier(supplier_id, payload, actor_id=g.current_staff.staff_id)
    if request.is_json or request.method == "PATCH":
        return jsonify({"supplierId": supplier.supplier_id, "status": "updated"})
    flash(f"Updated supplier {supplier.supplier_id}.", "success")
    return redirect(url_for("suppliers.list_suppliers"))
