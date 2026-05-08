"""Inventory routes for inbound, scrap, and shelf flows."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, render_template, request

from app.models.enums import StaffRole
from app.policies.rbac import roles_required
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
    products = ProductService(get_session()).list_all_products()
    return render_template("inventory/inbound.html", page_title="入库登记", products=products)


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
    products = ProductService(get_session()).list_all_products()
    return render_template("inventory/scrap.html", page_title="库存报废", products=products)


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
        return_query=workbench["returnQuery"],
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
