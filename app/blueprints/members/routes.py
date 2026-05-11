"""Member routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.services.member_level_service import MemberLevelService
from app.services.member_service import MemberService
from app.utils.db import get_session
from app.utils.errors import ValidationError

members_bp = Blueprint("members", __name__)


def _payload() -> dict[str, object]:
    if request.is_json:
        return request.get_json(silent=True) or {}
    payload = request.form.to_dict()
    method_override = str(payload.get("_method", "")).upper()
    if method_override in {"PATCH", "DELETE"}:
        payload.pop("_method", None)
    return payload


def _member_to_dict(member) -> dict[str, object]:
    return {
        "memberId": member.member_id,
        "memberName": member.member_name,
        "birthday": member.birthday.isoformat() if member.birthday else None,
        "memberPhone": member.member_phone,
        "points": f"{member.points:.2f}",
        "memberLevel": member.member_level,
    }


@members_bp.get("/members")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def list_members():
    service = MemberService(get_session())
    result = service.list_members(request.args)
    if request.is_json or "application/json" in request.headers.get("Accept", ""):
        return jsonify({"members": [_member_to_dict(item) for item in result.items]})
    return render_template(
        "members/list.html",
        page_title="会员管理",
        members=result.items,
        filters=result.filters,
        total=result.total,
        total_pages=result.total_pages,
        has_previous=result.has_previous,
        has_next=result.has_next,
        member_level_rules=MemberLevelService.rules(),
    )


@members_bp.get("/members/new")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def new_member():
    return render_template(
        "members/form.html",
        page_title="新增会员",
        member=None,
        next_member_id=MemberService(get_session()).get_next_member_id(),
        member_level_rules=MemberLevelService.rules(),
    )


@members_bp.get("/members/<member_id>/edit")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def edit_member(member_id: str):
    member = MemberService(get_session()).get_member(member_id)
    return render_template(
        "members/form.html",
        page_title="编辑会员",
        member=member,
        member_level_rules=MemberLevelService.rules(),
    )


@members_bp.get("/api/members/search")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def search_member():
    phone = str(request.args.get("phone", "")).strip()
    if not phone:
        raise ValidationError("请输入会员手机号。")
    member = MemberService(get_session()).find_by_phone(phone)
    return jsonify(_member_to_dict(member))


@members_bp.post("/members")
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def create_member():
    member = MemberService(get_session()).create_member(
        _payload(), actor_id=g.current_staff.staff_id
    )
    if request.is_json:
        return jsonify({"memberId": member.member_id, "status": "created"}), 201
    flash(f"已创建会员 {member.member_id}。", "success")
    return redirect(url_for("members.list_members"))


@members_bp.route("/members/<member_id>", methods=["PATCH", "POST", "DELETE"])
@roles_required(StaffRole.ADMIN, StaffRole.CASHIER)
def update_member(member_id: str):
    payload = _payload()
    service = MemberService(get_session())
    wants_delete = request.method == "DELETE" or str(payload.get("action", "")).strip() == "delete"
    if wants_delete:
        service.delete_member(member_id, actor_id=g.current_staff.staff_id)
        if request.is_json or request.method == "DELETE":
            return jsonify({"memberId": member_id, "status": "deleted"})
        flash(f"已删除会员 {member_id}。", "success")
        return redirect(url_for("members.list_members"))

    member = service.update_member(member_id, payload, actor_id=g.current_staff.staff_id)
    if request.is_json or request.method == "PATCH":
        return jsonify({"memberId": member.member_id, "status": "updated"})
    flash(f"已更新会员 {member.member_id}。", "success")
    return redirect(url_for("members.list_members"))
