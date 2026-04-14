"""System supervision routes."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, render_template, request

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.services.system_service import SystemService
from app.utils.db import get_session

system_bp = Blueprint("system", __name__, url_prefix="/system")


def _payload() -> dict[str, object]:
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form.to_dict()


def _wants_json() -> bool:
    return request.is_json or "application/json" in request.headers.get("Accept", "")


@system_bp.get("/logs")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def system_logs():
    payload = SystemService(get_session()).list_logs(request.args)
    if _wants_json():
        return jsonify(payload)
    return render_template("system/logs.html", page_title="System Logs", **payload)


@system_bp.post("/backup")
@roles_required(StaffRole.ADMIN)
def create_backup():
    payload = SystemService(get_session()).create_backup(
        _payload(),
        actor_id=g.current_staff.staff_id,
    )
    return jsonify(payload), 201


@system_bp.post("/restore")
@roles_required(StaffRole.ADMIN)
def restore_backup():
    payload = SystemService(get_session()).restore_backup(
        _payload(),
        actor_id=g.current_staff.staff_id,
    )
    return jsonify(payload)
