from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from app.models.enums import BusinessStatus, ProductStatus
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.models.supplier import Supplier
from app.services.product_batch_service import ProductBatchService
from app.services.product_service import ProductService


def _seed_supplier(db_session, supplier_id: str = "SUP-GEN") -> Supplier:
    supplier = Supplier(
        supplier_id=supplier_id,
        company_name="Generated ID Supplier",
        contact_person="Li",
        contact_phone="021-10000000",
        business_status=BusinessStatus.ACTIVE.value,
        address="Shanghai",
    )
    db_session.add(supplier)
    db_session.commit()
    return supplier


def test_get_next_product_id_uses_today_sequence(db_session) -> None:
    supplier = _seed_supplier(db_session)
    db_session.add_all(
        [
            Product(
                product_id="PRD202604160001",
                supplier_id=supplier.supplier_id,
                product_name="Milk",
                unit="盒",
                retail_price=Decimal("12.50"),
                product_status=ProductStatus.ACTIVE.value,
                category="Dairy",
            ),
            Product(
                product_id="PRD202604160002",
                supplier_id=supplier.supplier_id,
                product_name="Bread",
                unit="袋",
                retail_price=Decimal("8.50"),
                product_status=ProductStatus.ACTIVE.value,
                category="Bakery",
            ),
            Product(
                product_id="PRD202604150099",
                supplier_id=supplier.supplier_id,
                product_name="Yesterday",
                unit="瓶",
                retail_price=Decimal("3.50"),
                product_status=ProductStatus.ACTIVE.value,
                category="Drinks",
            ),
        ]
    )
    db_session.commit()

    next_product_id = ProductService(db_session).get_next_product_id(
        today=date(2026, 4, 16)
    )

    assert next_product_id == "PRD202604160003"


def test_create_product_ignores_submitted_product_id(db_session) -> None:
    supplier = _seed_supplier(db_session)
    today = date.today()

    product = ProductService(db_session).create_product(
        {
            "product_id": "MANUAL-PRODUCT-ID",
            "supplier_id": supplier.supplier_id,
            "product_name": "System Numbered Product",
            "unit": "盒",
            "retail_price": "12.50",
            "product_status": ProductStatus.ACTIVE.value,
            "category": "Dairy",
        },
        actor_id="A001",
    )

    assert product.product_id == f"PRD{today:%Y%m%d}0001"
    assert db_session.get(Product, "MANUAL-PRODUCT-ID") is None


def test_get_next_batch_id_uses_today_sequence(db_session) -> None:
    supplier = _seed_supplier(db_session)
    product = Product(
        product_id="PRD-GEN-BATCH",
        supplier_id=supplier.supplier_id,
        product_name="Batch Product",
        unit="盒",
        retail_price=Decimal("12.50"),
        product_status=ProductStatus.ACTIVE.value,
        category="Dairy",
    )
    db_session.add(product)
    db_session.add_all(
        [
            ProductBatch(
                batch_id="BAT202604160001",
                product_id=product.product_id,
                manufacture_date=date(2026, 4, 1),
                expiry_date=date(2026, 5, 1),
                purchase_price=Decimal("8.00"),
                warehouse_stock=Decimal("0.000"),
                shelf_stock=Decimal("0.000"),
            ),
            ProductBatch(
                batch_id="BAT202604160002",
                product_id=product.product_id,
                manufacture_date=date(2026, 4, 2),
                expiry_date=date(2026, 5, 2),
                purchase_price=Decimal("8.00"),
                warehouse_stock=Decimal("0.000"),
                shelf_stock=Decimal("0.000"),
            ),
            ProductBatch(
                batch_id="BAT202604150099",
                product_id=product.product_id,
                manufacture_date=date(2026, 4, 3),
                expiry_date=date(2026, 5, 3),
                purchase_price=Decimal("8.00"),
                warehouse_stock=Decimal("0.000"),
                shelf_stock=Decimal("0.000"),
            ),
        ]
    )
    db_session.commit()

    next_batch_id = ProductBatchService(db_session).get_next_batch_id(
        today=date(2026, 4, 16)
    )

    assert next_batch_id == "BAT202604160003"


def test_create_batch_ignores_submitted_batch_id(db_session) -> None:
    supplier = _seed_supplier(db_session)
    product = Product(
        product_id="PRD-GEN-BATCH-CREATE",
        supplier_id=supplier.supplier_id,
        product_name="Batch Product",
        unit="盒",
        retail_price=Decimal("12.50"),
        product_status=ProductStatus.ACTIVE.value,
        category="Dairy",
    )
    db_session.add(product)
    db_session.commit()

    today = date.today()
    batch, _qr_label = ProductBatchService(db_session).create_batch(
        product.product_id,
        {
            "batch_id": "MANUAL-BATCH-ID",
            "manufacture_date": today.isoformat(),
            "expiry_date": (today + timedelta(days=30)).isoformat(),
            "purchase_price": "8.00",
        },
        actor_id="A001",
    )

    assert batch.batch_id == f"BAT{today:%Y%m%d}0001"
    assert db_session.get(ProductBatch, "MANUAL-BATCH-ID") is None
