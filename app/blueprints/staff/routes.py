"""Staff administration routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for
from werkzeug.datastructures import MultiDict

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.services.staff_service import StaffService
from app.utils.db import get_session
from app.utils.errors import AppError, ConflictError, ValidationError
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


def _staff_formdata():
    if request.method == "GET":
        return None
    formdata = MultiDict(request.form)
    if "employment_status" in request.form:
        formdata.setlist("employment_status", [request.form.getlist("employment_status")[-1]])
    return formdata


def _create_form() -> StaffCreateForm:
    return StaffCreateForm(formdata=_staff_formdata())


def _update_form(staff_member=None) -> StaffUpdateForm:
    if request.method == "GET" and staff_member is not None:
        return StaffUpdateForm(
            data={
                "staff_name": staff_member.staff_name,
                "role": staff_member.staff_auth,
                "employment_status": staff_member.employment_status,
                "staff_phone": staff_member.staff_phone,
            }
        )
    return StaffUpdateForm(formdata=_staff_formdata())


def _apply_form_error(form, error: AppError) -> None:
    message = error.message
    if "员工编号" in message and hasattr(form, "staff_id"):
        form.staff_id.errors.append(message)
        return
    if "账号" in message and hasattr(form, "account"):
        form.account.errors.append(message)
        return
    if "员工姓名" in message and hasattr(form, "staff_name"):
        form.staff_name.errors.append(message)
        return
    if "密码" in message and hasattr(form, "password"):
        form.password.errors.append(message)
        return
    if "手机号" in message and hasattr(form, "staff_phone"):
        form.staff_phone.errors.append(message)
        return
    if "角色" in message and hasattr(form, "role"):
        form.role.errors.append(message)
        return
    if "在职状态" in message and hasattr(form, "employment_status"):
        form.employment_status.errors.append(message)
        return
    form.form_errors = getattr(form, "form_errors", [])
    form.form_errors.append(message)


@staff_bp.get("")
@roles_required(StaffRole.ADMIN)
def list_staff():
    service = StaffService(get_session())
    result = service.list_staff(request.args)
    return render_template(
        "staff/list.html",
        page_title="员工管理",
        staff_members=result.items,
        filters=result.filters,
        total=result.total,
        total_pages=result.total_pages,
        has_previous=result.has_previous,
        has_next=result.has_next,
    )


@staff_bp.get("/new")
@roles_required(StaffRole.ADMIN)
def new_staff():
    service = StaffService(get_session())
    form = _create_form()
    form.staff_id.data = service.get_next_staff_id()
    return render_template(
        "staff/form.html",
        page_title="新增员工",
        form_mode="create",
        form=form,
        staff_member=None,
    )


@staff_bp.get("/<staff_id>/edit")
@roles_required(StaffRole.ADMIN)
def edit_staff(staff_id: str):
    service = StaffService(get_session())
    staff_member = service.get_staff(staff_id)
    return render_template(
        "staff/form.html",
        page_title=f"编辑员工 {staff_id}",
        form_mode="edit",
        form=_update_form(staff_member),
        staff_member=staff_member,
    )


@staff_bp.post("")
@roles_required(StaffRole.ADMIN)
def create_staff():
    payload = _staff_payload()
    service = StaffService(get_session())
    form = _create_form()
    form.staff_id.data = service.get_next_staff_id()

    if not request.is_json and not form.validate_on_submit():
        return (
            render_template(
                "staff/form.html",
                page_title="新增员工",
                form_mode="create",
                form=form,
                staff_member=None,
            ),
            400,
        )

    try:
        staff = service.create_staff(
            form.data if not request.is_json else payload,
            actor_id=g.current_staff.staff_id,
        )
    except (ValidationError, ConflictError) as error:
        if request.is_json:
            raise
        _apply_form_error(form, error)
        return (
            render_template(
                "staff/form.html",
                page_title="新增员工",
                form_mode="create",
                form=form,
                staff_member=None,
            ),
            int(error.status_code),
        )

    if request.is_json:
        return jsonify({"staffId": staff.staff_id, "status": "created"}), 201
    flash(f"已创建员工 {staff.staff_id}。", "success")
    return redirect(url_for("staff.list_staff"))


@staff_bp.route("/<staff_id>", methods=["PATCH", "POST"])
@roles_required(StaffRole.ADMIN)
def update_staff(staff_id: str):
    payload = _staff_payload()
    service = StaffService(get_session())
    staff_member = service.get_staff(staff_id)
    form = _update_form(staff_member)

    if not request.is_json and request.method == "POST" and not form.validate():
        return (
            render_template(
                "staff/form.html",
                page_title=f"编辑员工 {staff_id}",
                form_mode="edit",
                form=form,
                staff_member=staff_member,
            ),
            400,
        )

    try:
        staff = service.update_staff(
            staff_id,
            form.data if not request.is_json else payload,
            actor_id=g.current_staff.staff_id,
        )
    except (ValidationError, ConflictError) as error:
        if request.is_json or request.method == "PATCH":
            raise
        _apply_form_error(form, error)
        return (
            render_template(
                "staff/form.html",
                page_title=f"编辑员工 {staff_id}",
                form_mode="edit",
                form=form,
                staff_member=staff_member,
            ),
            int(error.status_code),
        )

    if request.is_json or request.method == "PATCH":
        return jsonify({"staffId": staff.staff_id, "status": "updated"})
    flash(f"已更新员工 {staff.staff_id}。", "success")
    return redirect(url_for("staff.list_staff"))
