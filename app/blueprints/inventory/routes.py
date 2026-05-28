"""Inventory routes for inbound, scrap, and shelf flows."""

from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, g, jsonify, render_template, request

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
from app.repositories.product_batch_repository import ProductBatchRepository
from app.services.common import format_quantity
from app.services.inbound_service import InboundService
from app.services.product_service import ProductService
from app.services.scrap_service import ScrapService
from app.services.shelf_service import ShelfService
from app.services.stock_service import SHELF_AREAS, SHELF_LEVELS, SHELF_NUMBERS
from app.utils.db import get_session

inventory_bp = Blueprint("inventory", __name__)


def _payload() -> dict[str, object]:
    return request.get_json(silent=True) or request.form.to_dict()


@inventory_bp.get("/inventory/inbound")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def inbound_page():
    session = get_session()
    products = ProductService(session).list_products_with_active_batches()
    return render_template("inventory/inbound.html", page_title="入库登记", products=products)


@inventory_bp.get("/inventory/inbound/batch-preview")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def preview_inbound_batch():
    batch_id = str(request.args.get("batch_id", "")).strip()
    if not batch_id:
        return jsonify({"error": "批次号不能为空。"}), 400
    session = get_session()
    batch = ProductBatchRepository(session).get_by_id(batch_id)
    if batch is None:
        return jsonify({"error": f"未找到批次 {batch_id}。"}), 404
    if batch.batch_status != 1:
        return jsonify({"error": f"批次 {batch_id} 不存在或已归档，无法入库预览。"}), 409
    product = batch.product
    today = date.today()
    return jsonify({
        "batchId": batch.batch_id,
        "productId": product.product_id if product else "",
        "productName": product.product_name if product else "",
        "category": product.category if product else "",
        "unit": product.unit if product else "",
        "supplierId": product.supplier_id if product else "",
        "retailPrice": str(product.retail_price) if product else "0",
        "productStatus": product.product_status if product else 0,
        "manufactureDate": batch.manufacture_date.isoformat(),
        "expiryDate": batch.expiry_date.isoformat(),
        "purchasePrice": str(batch.purchase_price),
        "warehouseStock": format_quantity(batch.warehouse_stock),
        "shelfStock": format_quantity(batch.shelf_stock),
        "shelfLocation": batch.shelf_location or "",
        "expired": batch.expiry_date < today,
        "nearExpiry": (
            not batch.expiry_date < today
            and batch.expiry_date <= today + timedelta(days=30)
        ),
    })


@inventory_bp.post("/inventory/inbound")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def create_inbound():
    payload = InboundService(get_session()).create_inbound(
        _payload(),
        actor_id=g.current_staff.staff_id,
    )
    return jsonify(payload), 201


@inventory_bp.post("/inventory/inbound/<record_id>/revert")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def revert_inbound(record_id: str):
    payload = InboundService(get_session()).revert_inbound(
        record_id,
        actor_id=g.current_staff.staff_id,
    )
    return jsonify(payload)


@inventory_bp.get("/inventory/scrap")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def scrap_page():
    session = get_session()
    products = ProductService(session).list_products_with_active_batches()
    requested_batch_id = str(request.args.get("batch_id", "")).strip()
    selected_batch_id = ""
    selected_product_id = ""
    selected_preview = None
    preselect_error = ""
    if requested_batch_id:
        batch = ProductBatchRepository(session).get_by_id(requested_batch_id)
        if batch is None or batch.batch_status != 1:
            preselect_error = f"批次 {requested_batch_id} 不存在或已归档，无法预选。"
        else:
            selected_batch_id = batch.batch_id
            selected_product_id = batch.product_id
            selected_preview = ScrapService(session).preview_batch(batch.batch_id)
    return render_template(
        "inventory/scrap.html",
        page_title="库存报废",
        products=products,
        selected_batch_id=selected_batch_id,
        selected_product_id=selected_product_id,
        selected_preview=selected_preview,
        preselect_error=preselect_error,
    )


@inventory_bp.get("/inventory/scrap/preview")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def preview_scrap_batch():
    payload = ScrapService(get_session()).preview_batch(str(request.args.get("batch_id", "")))
    return jsonify(payload)


@inventory_bp.post("/inventory/scrap")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def scrap_inventory():
    payload = ScrapService(get_session()).scrap(_payload(), actor_id=g.current_staff.staff_id)
    return jsonify(payload)


@inventory_bp.get("/shelf")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def shelf_page():
    products = ProductService(get_session()).list_all_products()
    workbench = ShelfService(get_session()).workbench(request.args)
    return render_template(
        "inventory/shelf.html",
        page_title="货架管理",
        products=products,
        batches=workbench["batches"],
        filters=workbench["filters"],
        include_archived=workbench["filters"]["includeArchived"],
        only_shelved=workbench["filters"]["onlyShelved"],
        sort_by=workbench["filters"]["sortBy"],
        return_query=workbench["returnQuery"],
        total=workbench["total"],
        total_pages=workbench["totalPages"],
        has_previous=workbench["hasPrevious"],
        has_next=workbench["hasNext"],
        previous_query=workbench["previousQuery"],
        next_query=workbench["nextQuery"],
        current_query=workbench["currentQuery"],
        state_options=workbench["stateOptions"],
        shelf_areas=SHELF_AREAS,
        shelf_numbers=SHELF_NUMBERS,
        shelf_levels=SHELF_LEVELS,
    )


@inventory_bp.get("/shelf/<batch_id>/edit")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def edit_shelf_batch(batch_id: str):
    batch = ShelfService(get_session()).get_batch_context(batch_id)
    return render_template(
        "inventory/shelf_edit.html",
        page_title=f"批次 {batch['batchId']} 货架作业",
        batch=batch,
        shelf_areas=SHELF_AREAS,
        shelf_numbers=SHELF_NUMBERS,
        shelf_levels=SHELF_LEVELS,
    )


@inventory_bp.post("/shelf/putaway")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def putaway():
    payload = ShelfService(get_session()).putaway(_payload(), actor_id=g.current_staff.staff_id)
    return jsonify(payload)


@inventory_bp.post("/shelf/transfer")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def transfer():
    payload = ShelfService(get_session()).transfer(_payload(), actor_id=g.current_staff.staff_id)
    return jsonify(payload)


@inventory_bp.post("/shelf/remove")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def remove_from_shelf():
    payload = ShelfService(get_session()).remove(_payload(), actor_id=g.current_staff.staff_id)
    return jsonify(payload)
