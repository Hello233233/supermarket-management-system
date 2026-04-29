"""Product and batch routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from app.models.enums import ProductStatus, StaffRole
from app.policies.rbac import roles_required
from app.repositories.supplier_repository import SupplierRepository
from app.services.product_service import ProductService
from app.services.stock_service import SHELF_AREAS, SHELF_LEVELS, SHELF_NUMBERS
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
    }


def _product_to_dict(product) -> dict[str, object]:
    return {
        "productId": product.product_id,
        "supplierId": product.supplier_id,
        "productName": product.product_name,
        "unit": product.unit,
        "retailPrice": str(product.retail_price),
        "productStatus": product.product_status,
        "category": product.category,
        "batches": [_batch_to_dict(batch) for batch in product.batches],
    }


def _supplier_form_options(session, product=None):
    repository = SupplierRepository(session)
    suppliers, _total = repository.list_filtered(
        keywords=(),
        active_only=True,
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
    result = ProductService(get_session()).list_products(request.args)
    if request.is_json or "application/json" in request.headers.get("Accept", ""):
        return jsonify(
            {
                "products": [_product_to_dict(product) for product in result.items],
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
    )


@products_bp.get("/new")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def new_product():
    session = get_session()
    suppliers, current_supplier_disabled = _supplier_form_options(session)
    return render_template(
        "products/form.html",
        page_title="新增商品",
        product=None,
        suppliers=suppliers,
        current_supplier_disabled=current_supplier_disabled,
        shelf_areas=SHELF_AREAS,
        shelf_numbers=SHELF_NUMBERS,
        shelf_levels=SHELF_LEVELS,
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
        shelf_areas=SHELF_AREAS,
        shelf_numbers=SHELF_NUMBERS,
        shelf_levels=SHELF_LEVELS,
    )


@products_bp.post("")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def create_product():
    service = ProductService(get_session())
    product, batch = service.create_product(_payload(), actor_id=g.current_staff.staff_id)
    if request.is_json:
        response = {"productId": product.product_id, "status": "created"}
        if batch is not None:
            response["batchId"] = batch.batch_id
            response["qrLabel"] = service.build_qr_label(batch.batch_id)
        return jsonify(response), 201
    flash(f"已创建商品 {product.product_id}。", "success")
    return redirect(url_for("products.list_products"))


@products_bp.route("/<product_id>", methods=["PATCH", "POST"])
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)
def update_product(product_id: str):
    service = ProductService(get_session())
    product, batch = service.update_product(
        product_id,
        _payload(),
        actor_id=g.current_staff.staff_id,
    )
    if request.is_json or request.method == "PATCH":
        response = {"productId": product.product_id, "status": "updated"}
        if batch is not None:
            response["batchId"] = batch.batch_id
            response["qrLabel"] = service.build_qr_label(batch.batch_id)
        return jsonify(response)
    flash(f"已更新商品 {product.product_id}。", "success")
    return redirect(url_for("products.list_products"))
