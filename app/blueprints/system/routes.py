"""System supervision routes."""

from __future__ import annotations

from flask import (
    Blueprint,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.services.system_service import OPERATION_TYPE_LABELS, SystemService
from app.utils.db import get_session
from app.utils.errors import AppError

system_bp = Blueprint("system", __name__, url_prefix="/system")

_RESTORE_RESULT_SESSION_KEY = "system_restore_result"


def _payload() -> dict[str, object]:
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form.to_dict()


def _restore_payload() -> dict[str, object]:
    payload = _payload()
    backup_file = request.files.get("backup_file")
    if backup_file is not None and backup_file.filename:
        payload["backup_file"] = backup_file
    return payload


def _wants_json() -> bool:
    return request.is_json or "application/json" in request.headers.get("Accept", "")


def _compact_restore_result(payload: dict[str, object]) -> dict[str, object]:
    safety_backup = payload.get("safetyBackup")
    if isinstance(safety_backup, dict):
        safety_backup = {
            "backupFileName": safety_backup.get("backupFileName"),
            "backupPath": safety_backup.get("backupPath"),
        }

    connection_rebuild = payload.get("connectionRebuild")
    if isinstance(connection_rebuild, dict):
        connection_rebuild = {
            "status": connection_rebuild.get("status"),
            "message": connection_rebuild.get("message"),
        }

    return {
        "status": payload.get("status"),
        "restoredAt": payload.get("restoredAt"),
        "backupPath": payload.get("backupPath"),
        "reason": payload.get("reason"),
        "message": payload.get("message"),
        "safetyBackup": safety_backup,
        "connectionRebuild": connection_rebuild,
    }


def _pop_restore_result() -> dict[str, object] | None:
    payload = session.pop(_RESTORE_RESULT_SESSION_KEY, None)
    return payload if isinstance(payload, dict) else None


def _logs_view_payload() -> dict[str, object]:
    service = SystemService(get_session())
    payload = service.list_logs(request.args)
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
    return payload


def _database_maintenance_payload(
    *,
    backup_result: dict[str, object] | None = None,
    restore_result: dict[str, object] | None = None,
) -> dict[str, object]:
    return {
        "databaseMaintenanceAudit": SystemService(get_session()).database_maintenance_audit(),
        "backup_result": backup_result,
        "restore_result": restore_result,
    }


def _render_database_maintenance_page(
    *,
    status_code: int = 200,
    backup_result: dict[str, object] | None = None,
    restore_result: dict[str, object] | None = None,
):
    return (
        render_template(
            "system/database_maintenance.html",
            page_title="数据库维护",
            **_database_maintenance_payload(
                backup_result=backup_result,
                restore_result=restore_result,
            ),
        ),
        status_code,
    )


@system_bp.get("/logs")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def system_logs():
    payload = _logs_view_payload()
    if _wants_json():
        return jsonify(payload)
    return render_template("system/logs.html", page_title="系统日志", **payload)


@system_bp.get("/database-maintenance")
@roles_required(StaffRole.ADMIN)
def database_maintenance():
    payload = _database_maintenance_payload(restore_result=_pop_restore_result())
    if _wants_json():
        return jsonify(payload)
    return render_template("system/database_maintenance.html", page_title="数据库维护", **payload)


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
    request_payload = _payload()
    try:
        payload = SystemService(get_session()).create_backup(
            request_payload,
            actor_id=g.current_staff.staff_id,
        )
    except AppError as error:
        if _wants_json():
            raise
        return _render_database_maintenance_page(
            status_code=int(error.status_code),
            backup_result={
                "status": "failed",
                "reason": str(request_payload.get("reason") or "").strip(),
                "message": error.message,
            },
        )
    if _wants_json():
        return jsonify(payload), 201
    return _render_database_maintenance_page(status_code=201, backup_result=payload)


@system_bp.post("/restore")
@roles_required(StaffRole.ADMIN)
def restore_backup():
    request_payload = _restore_payload()
    try:
        payload = SystemService(get_session()).restore_backup(
            request_payload,
            actor_id=g.current_staff.staff_id,
        )
    except AppError as error:
        if _wants_json():
            raise
        session[_RESTORE_RESULT_SESSION_KEY] = {
            "status": "failed",
            "reason": str(request_payload.get("reason") or "").strip(),
            "backupPath": str(
                request_payload.get("backup_path")
                or request_payload.get("backupPath")
                or request_payload.get("server_backup_path")
                or ""
            ).strip(),
            "message": error.message,
        }
        return redirect(url_for("system.database_maintenance"), code=303)
    if _wants_json():
        return jsonify(payload)
    session[_RESTORE_RESULT_SESSION_KEY] = _compact_restore_result(payload)
    return redirect(url_for("system.database_maintenance"), code=303)
