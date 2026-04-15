"""Reporting, alerts, traceability, and exports."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, jsonify, redirect, render_template, request, send_file, url_for

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.services.alert_service import AlertService
from app.services.export_service import ExportService
from app.services.report_service import ReportService
from app.services.traceability_service import TraceabilityService
from app.utils.db import get_session

reports_bp = Blueprint("reports", __name__)


def _wants_json() -> bool:
    return request.is_json or "application/json" in request.headers.get("Accept", "")


@reports_bp.get("/alerts")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def alerts():
    payload = AlertService(get_session()).list_alerts(request.args)
    if _wants_json():
        return jsonify(payload)
    return render_template("reports/alerts.html", page_title="库存预警", **payload)


@reports_bp.get("/traceability/<batch_id>")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE)
def traceability(batch_id: str):
    payload = TraceabilityService(get_session()).get_traceability(batch_id)
    if _wants_json():
        return jsonify(payload)
    return render_template(
        "reports/traceability.html",
        page_title=f"批次追溯 {batch_id}",
        **payload,
    )


@reports_bp.get("/traceability")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE)
def traceability_lookup():
    batch_id = str(request.args.get("batch_id") or request.args.get("batchId") or "").strip()
    if batch_id:
        return redirect(url_for("reports.traceability", batch_id=batch_id))
    return render_template(
        "reports/traceability_lookup.html",
        page_title="批次追溯查询",
    )


@reports_bp.get("/reports/sales")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def sales_report():
    payload = ReportService(get_session()).sales_report(request.args)
    if _wants_json():
        return jsonify(payload)
    return render_template("reports/sales.html", page_title="销售报表", **payload)


@reports_bp.get("/reports/inventory")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE, StaffRole.WAREHOUSE)
def inventory_report():
    payload = ReportService(get_session()).inventory_report(request.args)
    if _wants_json():
        return jsonify(payload)
    return render_template("reports/inventory.html", page_title="库存报表", **payload)


@reports_bp.get("/reports/export")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def export_report():
    report_type = str(request.args.get("report") or "sales")
    path = ExportService(get_session()).export(report_type, request.args)
    filename = Path(path).name
    return send_file(
        path,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
