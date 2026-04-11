"""Staff administration routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.services.staff_service import StaffService
from app.utils.db import get_session
from app.utils.forms import StaffCreateForm, StaffUpdateForm

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")


def _staff_payload() -> dict[str, object]:
    if request.is_json:
        payload = request.get_json(silent=True) or {}
    else:
        payload = request.form.to_dict()
        if payload.get("_method", "").upper() == "PATCH":
            payload.pop("_method", None)
    return payload


@staff_bp.get("")
@roles_required(StaffRole.ADMIN)
def list_staff():
    service = StaffService(get_session())
    return render_template(
        "staff/list.html",
        page_title="Staff Administration",
        staff_members=service.list_staff(),
    )


@staff_bp.get("/new")
@roles_required(StaffRole.ADMIN)
def new_staff():
    return render_template(
        "staff/form.html",
        page_title="Create Staff",
        form_mode="create",
        form=StaffCreateForm(),
        staff_member=None,
    )


@staff_bp.get("/<staff_id>/edit")
@roles_required(StaffRole.ADMIN)
def edit_staff(staff_id: str):
    service = StaffService(get_session())
    staff_member = service.get_staff(staff_id)
    return render_template(
        "staff/form.html",
        page_title=f"Edit {staff_id}",
        form_mode="edit",
        form=StaffUpdateForm(),
        staff_member=staff_member,
    )


@staff_bp.post("")
@roles_required(StaffRole.ADMIN)
def create_staff():
    payload = _staff_payload()
    service = StaffService(get_session())
    staff = service.create_staff(payload, actor_id=g.current_staff.staff_id)
    if request.is_json:
        return jsonify({"staffId": staff.staff_id, "status": "created"}), 201
    flash(f"Created staff member {staff.staff_id}.", "success")
    return redirect(url_for("staff.list_staff"))


@staff_bp.route("/<staff_id>", methods=["PATCH", "POST"])
@roles_required(StaffRole.ADMIN)
def update_staff(staff_id: str):
    payload = _staff_payload()
    service = StaffService(get_session())
    staff = service.update_staff(staff_id, payload, actor_id=g.current_staff.staff_id)
    if request.is_json or request.method == "PATCH":
        return jsonify({"staffId": staff.staff_id, "status": "updated"})
    flash(f"Updated staff member {staff.staff_id}.", "success")
    return redirect(url_for("staff.list_staff"))
