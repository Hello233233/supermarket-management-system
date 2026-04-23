"""System supervision routes."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, render_template, request, send_file, url_for

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.services.system_service import OPERATION_TYPE_LABELS, SystemService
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
    filter_query = payload["filterQuery"]
    page = payload["filters"]["page"]
    payload.update(
        {
            "operation_types": OPERATION_TYPE_LABELS,
            "previous_url": url_for("system.system_logs", **filter_query, page=page - 1),
            "next_url": url_for("system.system_logs", **filter_query, page=page + 1),
            "export_url": url_for("system.export_logs", **filter_query),
        }
    )
    return render_template("system/logs.html", page_title="系统日志", **payload)


@system_bp.get("/logs/export")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def export_logs():
    stream, filename = SystemService(get_session()).export_logs(request.args)
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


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
