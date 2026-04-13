"""POS catalog lookup service."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.repositories.product_batch_repository import ProductBatchRepository
from app.repositories.product_repository import ProductRepository
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class PosCatalogService:
    def __init__(self, session: Session) -> None:
        self.products = ProductRepository(session)
        self.batches = ProductBatchRepository(session)

    def lookup_product(self, product_id: str) -> dict[str, object]:
        product_key = product_id.strip()
        if not product_key:
            raise ValidationError("Product ID is required.")
        product = self.products.get_by_id(product_key)
        if product is None:
            raise NotFoundError(f"Product '{product_key}' was not found.")
        if not product.is_active:
            raise ConflictError("Inactive products cannot be sold.")

        sellable_batches = self.batches.list_sellable_batches(product.product_id)
        if not sellable_batches:
            raise ConflictError("No sellable batches are available for this product.")

        return {
            "productId": product.product_id,
            "productName": product.product_name,
            "unit": product.unit,
            "retailPrice": f"{product.retail_price:.2f}",
            "defaultBatchId": sellable_batches[0].batch_id,
            "batches": [
                {
                    "batchId": batch.batch_id,
                    "expiryDate": batch.expiry_date.isoformat(),
                    "shelfStock": f"{batch.shelf_stock:.3f}",
                    "shelfLocation": batch.shelf_location,
                }
                for batch in sellable_batches
            ],
        }

    def lookup_batch(self, batch_id: str) -> dict[str, object]:
        batch_key = batch_id.strip()
        if not batch_key:
            raise ValidationError("Batch ID is required.")
        batch = self.batches.get_by_id(batch_key)
        if batch is None:
            raise NotFoundError(f"Batch '{batch_key}' was not found.")
        if batch.product is None or not batch.product.is_active or not batch.is_sellable():
            raise ConflictError("This batch is not sellable.")

        return {
            "batchId": batch.batch_id,
            "productId": batch.product_id,
            "productName": batch.product.product_name,
            "unit": batch.product.unit,
            "retailPrice": f"{batch.product.retail_price:.2f}",
            "expiryDate": batch.expiry_date.isoformat(),
            "shelfStock": f"{batch.shelf_stock:.3f}",
            "shelfLocation": batch.shelf_location,
            "sellable": True,
        }
