"""Reporting, alerts, traceability, and exports."""

from __future__ import annotations

from flask import Blueprint, jsonify, redirect, render_template, request, send_file, url_for

from app.models.enums import OrderStatus, StaffRole
from app.policies.rbac import roles_required
from app.repositories.product_repository import ProductRepository
from app.repositories.supplier_repository import SupplierRepository
from app.services.alert_service import AlertService
from app.services.export_service import ExportService
from app.services.report_service import ReportService
from app.services.traceability_service import TraceabilityService
from app.utils.db import get_session

reports_bp = Blueprint("reports", __name__)


def _wants_json() -> bool:
    return request.is_json or "application/json" in request.headers.get("Accept", "")


def _inventory_filter_query(filters: dict[str, object]) -> dict[str, object]:
    query: dict[str, object] = {}
    mappings = (
        ("product_id", "productId"),
        ("supplier_id", "supplierId"),
        ("batch_id", "batchId"),
        ("expiring_before", "expiringBefore"),
        ("state", "state"),
        ("include_archived", "includeArchived"),
    )
    for query_key, filter_key in mappings:
        value = filters.get(filter_key)
        if value not in (None, ""):
            query[query_key] = value
    return query


def _sales_filter_query(filters: dict[str, object]) -> dict[str, object]:
    query: dict[str, object] = {}
    mappings = (
        ("status", "status"),
        ("staff_id", "staffId"),
        ("product_id", "productId"),
        ("supplier_id", "supplierId"),
        ("batch_id", "batchId"),
        ("start", "start"),
        ("end", "end"),
        ("granularity", "granularity"),
    )
    for query_key, filter_key in mappings:
        value = filters.get(filter_key)
        if value not in (None, ""):
            query[query_key] = value
    return query


@reports_bp.get("/alerts")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def alerts():
    payload = AlertService(get_session()).list_alerts(request.args)
    if _wants_json():
        return jsonify(payload)
    payload["export_url"] = url_for("reports.export_alerts")
    return render_template("reports/alerts.html", page_title="库存预警", **payload)


@reports_bp.get("/alerts/export")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def export_alerts():
    stream, filename = ExportService(get_session()).export_alerts(request.args)
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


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
    session = get_session()
    payload = ReportService(session).sales_report(request.args)
    if _wants_json():
        return jsonify(payload)
    filter_query = _sales_filter_query(payload["filters"])
    page = payload["filters"]["page"]
    previous_query = {**filter_query, "page": page - 1}
    next_query = {**filter_query, "page": page + 1}
    export_query = {"report": "sales", **filter_query}
    suppliers, _supplier_total = SupplierRepository(session).list_filtered(
        keywords=(),
        status="all",
        page=1,
        page_size=1000,
    )
    payload.update(
        {
            "order_statuses": OrderStatus,
            "OrderStatus": OrderStatus,
            "products": ProductRepository(session).list_all(),
            "suppliers": suppliers,
            "previous_url": url_for("reports.sales_report", **previous_query),
            "next_url": url_for("reports.sales_report", **next_query),
            "export_url": url_for("reports.export_report", **export_query),
        }
    )
    # Expose granularity at top level for the filter form's selected state
    if "chartData" in payload:
        payload["granularity"] = payload["chartData"]["granularity"]

    return render_template("reports/sales.html", page_title="销售报表", **payload)


@reports_bp.get("/reports/inventory")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE, StaffRole.WAREHOUSE)
def inventory_report():
    session = get_session()
    payload = ReportService(session).inventory_report(request.args)
    if _wants_json():
        return jsonify(payload)

    filter_query = _inventory_filter_query(payload["filters"])
    page = payload["filters"]["page"]
    previous_query = {**filter_query, "page": page - 1}
    next_query = {**filter_query, "page": page + 1}
    export_query = {"report": "inventory", **filter_query}
    suppliers, _supplier_total = SupplierRepository(session).list_filtered(
        keywords=(),
        status="all",
        page=1,
        page_size=1000,
    )
    payload.update(
        {
            "products": ProductRepository(session).list_all(),
            "suppliers": suppliers,
            "StaffRole": StaffRole,
            "total": payload["total"],
            "page": page,
            "page_size": payload["filters"]["pageSize"],
            "total_pages": payload["totalPages"],
            "has_previous": payload["hasPrevious"],
            "has_next": payload["hasNext"],
            "previous_url": url_for("reports.inventory_report", **previous_query),
            "next_url": url_for("reports.inventory_report", **next_query),
            "export_url": url_for("reports.export_report", **export_query),
        }
    )
    return render_template("reports/inventory.html", page_title="库存报表", **payload)


@reports_bp.get("/reports/export")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def export_report():
    report_type = str(request.args.get("report") or "sales")
    stream, filename = ExportService(get_session()).export(report_type, request.args)
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
