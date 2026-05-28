"""Reporting, alerts, traceability, and exports."""

from __future__ import annotations

from flask import Blueprint, jsonify, redirect, render_template, request, send_file, url_for
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.models.enums import OrderStatus, StaffRole
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.policies.rbac import roles_required
from app.repositories.product_repository import ProductRepository
from app.repositories.supplier_repository import SupplierRepository
from app.services.alert_service import AlertService
from app.services.export_service import ExportService
from app.services.report_chart_service import ChartFilters, ReportChartService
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


def _sales_chart_filters(session) -> ChartFilters:
    filters = ReportService(session).parse_sales_filters(request.args)
    return ChartFilters(
        status=filters.status,
        staff_id=filters.staff_id,
        product_id=filters.product_id,
        supplier_id=filters.supplier_id,
        batch_id=filters.batch_id,
        start=filters.start,
        end=filters.end,
    )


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
    page = int(request.args.get("page", 1))
    payload = TraceabilityService(get_session()).get_traceability(batch_id, page=page)
    if _wants_json():
        return jsonify(payload)
    previous_url = url_for("reports.traceability", batch_id=batch_id, page=page - 1)
    next_url = url_for("reports.traceability", batch_id=batch_id, page=page + 1)
    return render_template(
        "reports/traceability.html",
        page_title=f"批次追溯 {batch_id}",
        previous_url=previous_url,
        next_url=next_url,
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
    products = ProductRepository(session).list_all()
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
            "products": products,
            "suppliers": suppliers,
            "previous_url": url_for("reports.sales_report", **previous_query),
            "next_url": url_for("reports.sales_report", **next_query),
            "export_url": url_for("reports.export_report", **export_query),
        }
    )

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


@reports_bp.get("/reports/sales/trend")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def sales_trend_json():
    """Return trend data as JSON for granularity changes without page reload."""
    session = get_session()
    filters = ReportService(session).parse_sales_filters(request.args)
    granularity = str(request.args.get("granularity") or "day").strip().lower()
    if granularity not in {"day", "week", "month", "year"}:
        granularity = "day"
    cf = ChartFilters(
        status=filters.status,
        staff_id=filters.staff_id,
        product_id=filters.product_id,
        supplier_id=filters.supplier_id,
        batch_id=filters.batch_id,
        start=filters.start,
        end=filters.end,
    )
    data = ReportChartService(session).trend_data(cf, granularity)
    return jsonify({"trend": data, "granularity": granularity})


@reports_bp.get("/reports/sales/category")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def sales_category_json():
    """Return category chart data without rendering it into the initial page."""
    session = get_session()
    data = ReportChartService(session).category_data(_sales_chart_filters(session))
    return jsonify({"category": data})


@reports_bp.get("/reports/sales/member-level")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def sales_member_level_json():
    """Return member-level chart data without rendering it into the initial page."""
    session = get_session()
    filters = _sales_chart_filters(session)
    chart = ReportChartService(session)
    return jsonify(
        {
            "memberLevel": chart.member_level_data(filters),
            "memberRatio": chart.member_ratio(filters),
        }
    )


@reports_bp.get("/reports/sales/lookup")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def sales_lookup_json():
    """Return capped product/batch candidates for comparison chart search."""
    query = str(request.args.get("q") or "").strip()
    if not query:
        return jsonify({"results": []})

    session = get_session()
    pattern = f"%{query}%"
    product_rows = list(
        session.scalars(
            select(Product)
            .where(
                Product.product_id.ilike(pattern)
                | Product.product_name.ilike(pattern)
                | Product.category.ilike(pattern)
            )
            .order_by(Product.product_id)
            .limit(10)
        )
    )
    results = [
        {
            "type": "product",
            "id": product.product_id,
            "label": f"{product.product_name} ({product.product_id})",
        }
        for product in product_rows
    ]

    remaining = max(0, 10 - len(results))
    if remaining:
        batch_rows = list(
            session.scalars(
                select(ProductBatch)
                .options(joinedload(ProductBatch.product))
                .where(ProductBatch.batch_status == 1)
                .where(
                    ProductBatch.batch_id.ilike(pattern)
                    | ProductBatch.product.has(Product.product_name.ilike(pattern))
                    | ProductBatch.product.has(Product.product_id.ilike(pattern))
                )
                .order_by(ProductBatch.batch_id)
                .limit(remaining)
            )
        )
        results.extend(
            {
                "type": "batch",
                "id": batch.batch_id,
                "label": (
                    f"{batch.product.product_name} - {batch.batch_id}"
                    if batch.product
                    else batch.batch_id
                ),
                "productId": batch.product_id,
            }
            for batch in batch_rows
        )

    return jsonify({"results": results})


@reports_bp.get("/reports/sales/compare")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def sales_compare_json():
    """Return multi-series comparison data for selected products/batches."""
    session = get_session()
    svc = ReportService(session)
    filters = svc.parse_sales_filters(request.args)
    granularity = str(request.args.get("granularity") or "day").strip().lower()
    if granularity not in {"day", "week", "month", "year"}:
        granularity = "day"
    raw_items = request.args.getlist("items")
    items = []
    for raw in raw_items:
        raw = raw.strip()
        if raw.startswith("p:"):
            items.append(("product", raw[2:]))
        elif raw.startswith("b:"):
            items.append(("batch", raw[2:]))
    cf = ChartFilters(
        status=filters.status,
        staff_id=filters.staff_id,
        start=filters.start,
        end=filters.end,
    )
    data = ReportChartService(session).compare_trend_data(cf, items, granularity)
    return jsonify({"series": data, "granularity": granularity})
