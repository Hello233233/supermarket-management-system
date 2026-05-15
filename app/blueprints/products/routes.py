"""Product and batch routes."""

from __future__ import annotations

from flask import (
    Blueprint,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from app.models.enums import ProductStatus, StaffRole
from app.policies.rbac import roles_required
from app.repositories.supplier_repository import SupplierRepository
from app.services.product_batch_service import ProductBatchService
from app.services.product_service import ProductService
from app.services.stock_service import (
    SHELF_AREAS,
    SHELF_LEVELS,
    SHELF_LOCATION_PATTERN,
    SHELF_NUMBERS,
)
from app.utils.db import get_session

products_bp = Blueprint("products", __name__, url_prefix="/products")


def _payload() -> dict[str, object]:
    if request.is_json:
        return request.get_json(silent=True) or {}
    payload = request.form.to_dict()
    if payload.get("_method", "").upper() == "PATCH":
        payload.pop("_method", None)
    return payload


def _batch_to_dict(batch) -> dict[str, object]:
    return {
        "batchId": batch.batch_id,
        "manufactureDate": batch.manufacture_date.isoformat(),
        "expiryDate": batch.expiry_date.isoformat(),
        "purchasePrice": str(batch.purchase_price),
        "warehouseStock": str(batch.warehouse_stock),
        "shelfStock": str(batch.shelf_stock),
        "shelfLocation": batch.shelf_location,
        "batchStatus": batch.batch_status,
        "isArchived": batch.is_archived,
    }


def _product_to_dict(product, *, show_archived: bool = False) -> dict[str, object]:
    return {
        "productId": product.product_id,
        "supplierId": product.supplier_id,
        "productName": product.product_name,
        "unit": product.unit,
        "retailPrice": str(product.retail_price),
        "productStatus": product.product_status,
        "category": product.category,
        "batches": [
            _batch_to_dict(batch)
            for batch in product.batches
            if show_archived or batch.batch_status == 1
        ],
    }


def _supplier_form_options(session, product=None):
    repository = SupplierRepository(session)
    suppliers, _total = repository.list_filtered(
        keywords=(),
        status="enabled",
        page=1,
        page_size=1000,
    )
    if product is None:
        return suppliers, False

    current_supplier = repository.get_by_id(product.supplier_id)
    current_supplier_disabled = False
    if current_supplier is not None and all(
        supplier.supplier_id != current_supplier.supplier_id for supplier in suppliers
    ):
        suppliers.append(current_supplier)
        current_supplier_disabled = True
    return suppliers, current_supplier_disabled


@products_bp.get("")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def list_products():
    show_archived = str(request.args.get("show_archived") or "").strip() == "1"
    result = ProductService(get_session()).list_products(request.args)
    if request.is_json or "application/json" in request.headers.get("Accept", ""):
        return jsonify(
            {
                "products": [
                    _product_to_dict(product, show_archived=show_archived)
                    for product in result.items
                ],
                "pagination": {
                    "page": result.filters.page,
                    "pageSize": result.filters.page_size,
                    "total": result.total,
                    "totalPages": result.total_pages,
                },
            }
        )
    return render_template(
        "products/list.html",
        page_title="商品与批次",
        products=result.items,
        filters=result.filters,
        total=result.total,
        total_pages=result.total_pages,
        has_previous=result.has_previous,
        has_next=result.has_next,
        ProductStatus=ProductStatus,
        show_archived=show_archived,
    )


@products_bp.get("/new")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def new_product():
    session = get_session()
    suppliers, current_supplier_disabled = _supplier_form_options(session)
    service = ProductService(session)
    return render_template(
        "products/form.html",
        page_title="新增商品",
        product=None,
        next_product_id=service.get_next_product_id(),
        suppliers=suppliers,
        current_supplier_disabled=current_supplier_disabled,
    )


@products_bp.get("/<product_id>/edit")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def edit_product(product_id: str):
    session = get_session()
    product = ProductService(session).get_product(product_id)
    suppliers, current_supplier_disabled = _supplier_form_options(session, product)
    return render_template(
        "products/form.html",
        page_title="编辑商品",
        product=product,
        suppliers=suppliers,
        current_supplier_disabled=current_supplier_disabled,
    )


@products_bp.post("")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def create_product():
    product = ProductService(get_session()).create_product(
        _payload(),
        actor_id=g.current_staff.staff_id,
    )
    if request.is_json:
        return jsonify({"productId": product.product_id, "status": "created"}), 201
    flash(f"已创建商品 {product.product_id}。", "success")
    return redirect(url_for("products.list_products"))


@products_bp.route("/<product_id>", methods=["PATCH", "POST"])
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def update_product(product_id: str):
    product = ProductService(get_session()).update_product(
        product_id,
        _payload(),
        actor_id=g.current_staff.staff_id,
    )
    if request.is_json or request.method == "PATCH":
        return jsonify({"productId": product.product_id, "status": "updated"})
    flash(f"已更新商品 {product.product_id}。", "success")
    return redirect(url_for("products.list_products"))


# ── batch master data routes ──


@products_bp.get("/<product_id>/batches/new")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def new_batch(product_id: str):
    session = get_session()
    product = ProductService(session).get_product(product_id)
    batch_service = ProductBatchService(session)
    return render_template(
        "products/batch_form.html",
        page_title=f"新增批次 - {product.product_name}",
        product=product,
        batch=None,
        next_batch_id=batch_service.get_next_batch_id(),
        shelf_areas=SHELF_AREAS,
        shelf_numbers=SHELF_NUMBERS,
        shelf_levels=SHELF_LEVELS,
    )


@products_bp.post("/<product_id>/batches")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def create_batch(product_id: str):
    session = get_session()
    ProductService(session).get_product(product_id)
    batch, qr_label = ProductBatchService(session).create_batch(
        product_id, _payload(), actor_id=g.current_staff.staff_id,
    )
    if request.is_json:
        return jsonify({
            "batchId": batch.batch_id,
            "productId": product_id,
            "status": "created",
            "qrLabel": qr_label,
        }), 201
    flash(f"已为商品 {product_id} 新增批次 {batch.batch_id}。", "success")
    return redirect(url_for("products.list_products"))


@products_bp.get("/<product_id>/batches/<batch_id>/edit")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def edit_batch(product_id: str, batch_id: str):
    session = get_session()
    ProductService(session).get_product(product_id)
    batch_ctx = ProductBatchService(session).get_batch_context(product_id, batch_id)
    current_area = ""
    current_shelf = ""
    current_level = ""
    raw_location = str(batch_ctx.get("shelfLocation") or "").strip()
    if raw_location:
        loc_match = SHELF_LOCATION_PATTERN.match(raw_location)
        if loc_match:
            current_area = loc_match.group("area")
            current_shelf = loc_match.group("shelf")
            current_level = loc_match.group("level")
    return render_template(
        "products/batch_form.html",
        page_title=f"编辑批次 {batch_id}",
        product=None,
        batch=batch_ctx,
        shelf_areas=SHELF_AREAS,
        shelf_numbers=SHELF_NUMBERS,
        shelf_levels=SHELF_LEVELS,
        current_shelf_area=current_area,
        current_shelf_number=current_shelf,
        current_shelf_level=current_level,
    )


@products_bp.route("/<product_id>/batches/<batch_id>", methods=["PATCH", "POST"])
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def update_batch(product_id: str, batch_id: str):
    batch, qr_label = ProductBatchService(get_session()).update_batch(
        product_id, batch_id, _payload(), actor_id=g.current_staff.staff_id,
    )
    if request.is_json or request.method == "PATCH":
        return jsonify({
            "batchId": batch.batch_id,
            "productId": product_id,
            "status": "updated",
            "qrLabel": qr_label,
        })
    flash(f"已更新批次 {batch_id}。", "success")
    return redirect(url_for("products.list_products"))


@products_bp.post("/<product_id>/batches/<batch_id>/archive")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def archive_batch(product_id: str, batch_id: str):
    batch = ProductBatchService(get_session()).archive_batch(
        product_id,
        batch_id,
        actor_id=g.current_staff.staff_id,
    )
    if request.is_json:
        return jsonify({
            "batchId": batch.batch_id,
            "productId": product_id,
            "status": "archived",
        })
    flash(f"已归档批次 {batch_id}。", "success")
    return redirect(url_for("products.list_products"))


@products_bp.post("/<product_id>/batches/<batch_id>/restore")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def restore_batch(product_id: str, batch_id: str):
    batch = ProductBatchService(get_session()).restore_batch(
        product_id,
        batch_id,
        actor_id=g.current_staff.staff_id,
    )
    if request.is_json:
        return jsonify({
            "batchId": batch.batch_id,
            "productId": product_id,
            "status": "active",
        })
    flash(f"已恢复批次 {batch_id}。", "success")
    return redirect(url_for("products.list_products", show_archived=1))


@products_bp.get("/<product_id>/batches/<batch_id>/qr")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def get_batch_qr(product_id: str, batch_id: str):
    session = get_session()
    ProductService(session).get_product(product_id)
    ProductBatchService(session).get_batch_context(product_id, batch_id)
    qr_label = ProductBatchService(session).build_qr_label(batch_id)
    return jsonify({
        "batchId": batch_id,
        "productId": product_id,
        "qrLabel": qr_label,
    })
