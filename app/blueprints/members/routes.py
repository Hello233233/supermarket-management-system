"""Member routes."""

from __future__ import annotations

from time import time

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, session, url_for

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.repositories.system_repository import SystemRepository
from app.services.audit_log_service import AuditLogService
from app.services.member_level_service import MemberLevelService
from app.services.member_service import MemberService
from app.utils.db import get_session
from app.utils.errors import AppError, ValidationError

members_bp = Blueprint("members", __name__)

_MEMBER_SEARCH_WINDOW_KEY = "member_phone_search_window"
_MEMBER_SEARCH_THROTTLE_LIMIT = 6
_MEMBER_SEARCH_WINDOW_SECONDS = 60


def _payload() -> dict[str, object]:
    if request.is_json:
        return request.get_json(silent=True) or {}
    payload = request.form.to_dict()
    method_override = str(payload.get("_method", "")).upper()
    if method_override in {"PATCH", "DELETE"}:
        payload.pop("_method", None)
    return payload


_MEMBER_LEVEL_DISPLAY: dict[str, str] = {
    rule.level: rule.display_name for rule in MemberLevelService.rules()
}


def _level_display(level_key: str) -> str:
    return _MEMBER_LEVEL_DISPLAY.get(level_key, level_key)


def _member_to_dict(member) -> dict[str, object]:
    return {
        "memberId": member.member_id,
        "memberName": member.member_name,
        "birthday": member.birthday.isoformat() if member.birthday else None,
        "memberPhone": member.member_phone,
        "points": f"{member.points:.2f}",
        "memberLevel": member.member_level,
        "memberLevelDisplay": _level_display(member.member_level),
    }


def _enforce_member_search_throttle(db_session) -> None:
    now = int(time())
    window = session.get(_MEMBER_SEARCH_WINDOW_KEY)
    if not isinstance(window, dict):
        window = {"started_at": now, "count": 0}
    started_at = int(window.get("started_at", now))
    if now - started_at >= _MEMBER_SEARCH_WINDOW_SECONDS:
        started_at = now
        window = {"started_at": started_at, "count": 0}

    search_count = int(window.get("count", 0)) + 1
    session[_MEMBER_SEARCH_WINDOW_KEY] = {"started_at": started_at, "count": search_count}
    if search_count <= _MEMBER_SEARCH_THROTTLE_LIMIT:
        return

    actor_id = g.current_staff.staff_id
    AuditLogService(SystemRepository(db_session)).record(
        actor_id=actor_id,
        operation_type="member.search_throttled",
        message="会员手机号搜索触发限流保护。",
        metadata={
            "actor_id": actor_id,
            "source_ip": request.remote_addr or "",
            "window_seconds": _MEMBER_SEARCH_WINDOW_SECONDS,
            "attempt_count": search_count,
        },
    )
    db_session.commit()
    raise AppError("会员查询过于频繁，请稍后再试。", status_code=429)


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
    db_session = get_session()
    _enforce_member_search_throttle(db_session)
    member = MemberService(db_session).find_by_phone(phone)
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
