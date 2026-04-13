"""Product and batch maintenance service."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.enums import BusinessStatus, ProductStatus
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.repositories.product_batch_repository import ProductBatchRepository
from app.repositories.product_repository import ProductRepository
from app.repositories.supplier_repository import SupplierRepository
from app.repositories.system_repository import SystemRepository
from app.services.batch_label_service import BatchLabelService
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class ProductService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.products = ProductRepository(session)
        self.batches = ProductBatchRepository(session)
        self.suppliers = SupplierRepository(session)
        self.system = SystemRepository(session)
        self.batch_labels = BatchLabelService()

    def list_products(self) -> list[Product]:
        return self.products.list_all()

    def get_product(self, product_id: str) -> Product:
        product = self.products.get_by_id(product_id)
        if product is None:
            raise NotFoundError(f"Product '{product_id}' was not found.")
        return product

    def create_product(
        self, payload: Mapping[str, object], *, actor_id: str
    ) -> tuple[Product, ProductBatch | None]:
        product_id = str(payload.get("product_id", "")).strip()
        if not product_id:
            raise ValidationError("Product ID is required.")
        if self.products.get_by_id(product_id):
            raise ConflictError(f"Product '{product_id}' already exists.")

        supplier_id = str(payload.get("supplier_id", "")).strip()
        supplier = self.suppliers.get_by_id(supplier_id)
        if supplier is None:
            raise NotFoundError(f"Supplier '{supplier_id}' was not found.")
        if supplier.business_status != int(BusinessStatus.ACTIVE):
            raise ConflictError("Disabled suppliers cannot be used for new products.")

        product = Product(
            product_id=product_id,
            supplier_id=supplier_id,
            product_name=str(payload.get("product_name", "")).strip(),
            unit=str(payload.get("unit", "")).strip(),
            retail_price=self._decimal(payload.get("retail_price"), field_name="Retail price"),
            product_status=int(payload.get("product_status", ProductStatus.ACTIVE.value)),
            category=str(payload.get("category", "")).strip(),
        )
        self._validate_product(product)
        self.products.add(product)

        batch = self._build_batch_from_payload(product_id=product.product_id, payload=payload)
        if batch is not None:
            self.batches.add(batch)

        self.system.add_log(
            staff_id=actor_id,
            operation_type="product.create",
            operation_description=f"Created product {product.product_id}",
        )
        self.session.commit()
        return product, batch

    def update_product(
        self, product_id: str, payload: Mapping[str, object], *, actor_id: str
    ) -> tuple[Product, ProductBatch | None]:
        product = self.get_product(product_id)

        if "supplier_id" in payload and payload.get("supplier_id"):
            supplier = self.suppliers.get_by_id(str(payload["supplier_id"]).strip())
            if supplier is None:
                raise NotFoundError(f"Supplier '{payload['supplier_id']}' was not found.")
            if supplier.business_status != int(BusinessStatus.ACTIVE):
                raise ConflictError("Disabled suppliers cannot be assigned to products.")
            product.supplier_id = supplier.supplier_id
        if "product_name" in payload:
            product.product_name = str(payload.get("product_name", "")).strip()
        if "unit" in payload:
            product.unit = str(payload.get("unit", "")).strip()
        if "retail_price" in payload and payload.get("retail_price") not in (None, ""):
            product.retail_price = self._decimal(
                payload.get("retail_price"), field_name="Retail price"
            )
        if "product_status" in payload and payload.get("product_status") is not None:
            product.product_status = int(payload.get("product_status"))
        if "category" in payload:
            product.category = str(payload.get("category", "")).strip()
        self._validate_product(product)

        batch = None
        if payload.get("batch_id"):
            existing_batch = self.batches.get_by_id(str(payload["batch_id"]).strip())
            if existing_batch is None:
                batch = self._build_batch_from_payload(
                    product_id=product.product_id,
                    payload=payload,
                )
                if batch is not None:
                    self.batches.add(batch)
            else:
                if existing_batch.product_id != product.product_id:
                    raise ConflictError("Batch already belongs to another product.")
                batch = existing_batch
                if payload.get("manufacture_date"):
                    batch.manufacture_date = self._date(
                        payload.get("manufacture_date"), field_name="Manufacture date"
                    )
                if payload.get("expiry_date"):
                    batch.expiry_date = self._date(
                        payload.get("expiry_date"), field_name="Expiry date"
                    )
                if payload.get("purchase_price") not in (None, ""):
                    batch.purchase_price = self._decimal(
                        payload.get("purchase_price"), field_name="Purchase price"
                    )
                if "shelf_location" in payload:
                    batch.shelf_location = str(payload.get("shelf_location", "")).strip() or None
                self._validate_batch(batch)

        self.system.add_log(
            staff_id=actor_id,
            operation_type="product.update",
            operation_description=f"Updated product {product.product_id}",
        )
        self.session.commit()
        return product, batch

    def build_qr_label(self, batch_id: str) -> str:
        return self.batch_labels.build_data_uri(batch_id)

    def _build_batch_from_payload(
        self, *, product_id: str, payload: Mapping[str, object]
    ) -> ProductBatch | None:
        batch_id = str(payload.get("batch_id", "")).strip()
        if not batch_id:
            return None
        if self.batches.get_by_id(batch_id):
            raise ConflictError(f"Batch '{batch_id}' already exists.")
        batch = ProductBatch(
            batch_id=batch_id,
            product_id=product_id,
            manufacture_date=self._date(
                payload.get("manufacture_date"), field_name="Manufacture date"
            ),
            expiry_date=self._date(payload.get("expiry_date"), field_name="Expiry date"),
            purchase_price=self._decimal(
                payload.get("purchase_price"),
                field_name="Purchase price",
            ),
            warehouse_stock=self._decimal(
                payload.get("warehouse_stock", "0.000"), field_name="Warehouse stock"
            ),
            shelf_stock=self._decimal(
                payload.get("shelf_stock", "0.000"),
                field_name="Shelf stock",
            ),
            shelf_location=str(payload.get("shelf_location", "")).strip() or None,
        )
        self._validate_batch(batch)
        return batch

    def _validate_product(self, product: Product) -> None:
        if not product.product_name:
            raise ValidationError("Product name is required.")
        if not product.unit:
            raise ValidationError("Unit is required.")
        if not product.category:
            raise ValidationError("Category is required.")
        if product.retail_price < 0:
            raise ValidationError("Retail price must not be negative.")

    def _validate_batch(self, batch: ProductBatch) -> None:
        if batch.purchase_price < 0:
            raise ValidationError("Purchase price must not be negative.")
        if batch.warehouse_stock < 0 or batch.shelf_stock < 0:
            raise ValidationError("Batch stock must not be negative.")
        if batch.manufacture_date > batch.expiry_date:
            raise ValidationError("Manufacture date must not be later than expiry date.")

    @staticmethod
    def _decimal(raw: object, *, field_name: str) -> Decimal:
        if raw in (None, ""):
            raise ValidationError(f"{field_name} is required.")
        try:
            return Decimal(str(raw))
        except Exception as exc:  # pragma: no cover
            raise ValidationError(f"{field_name} is invalid.") from exc

    @staticmethod
    def _date(raw: object, *, field_name: str) -> date:
        if raw in (None, ""):
            raise ValidationError(f"{field_name} is required.")
        try:
            return date.fromisoformat(str(raw))
        except ValueError as exc:
            raise ValidationError(f"{field_name} must use YYYY-MM-DD format.") from exc
