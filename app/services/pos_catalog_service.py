"""POS catalog lookup service."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.repositories.product_batch_repository import ProductBatchRepository
from app.repositories.product_repository import ProductRepository
from app.services.common import format_quantity
from app.utils.errors import ConflictError, NotFoundError, ValidationError


class PosCatalogService:
    def __init__(self, session: Session) -> None:
        self.products = ProductRepository(session)
        self.batches = ProductBatchRepository(session)

    def lookup_product(self, product_id: str) -> dict[str, object]:
        product_key = product_id.strip()
        if not product_key:
            raise ValidationError("商品编号不能为空。")
        product = None
        for candidate in _lookup_id_candidates(product_key, prefix="PRD"):
            product = self.products.get_by_id(candidate)
            if product is not None:
                break
        if product is None:
            raise NotFoundError(f"未找到商品 {product_key}。")
        if not product.is_active:
            raise ConflictError("已停用商品不可销售。")

        sellable_batches = self.batches.list_sellable_batches(product.product_id)
        if not sellable_batches:
            raise ConflictError("该商品当前没有可售批次。")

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
                    "shelfStock": format_quantity(batch.shelf_stock),
                    "shelfLocation": batch.shelf_location,
                }
                for batch in sellable_batches
            ],
        }

    def lookup_batch(self, batch_id: str) -> dict[str, object]:
        batch_key = batch_id.strip()
        if not batch_key:
            raise ValidationError("批次号不能为空。")
        batch = None
        for candidate in _lookup_id_candidates(batch_key, prefix="BAT"):
            batch = self.batches.get_by_id(candidate)
            if batch is not None:
                break
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_key}。")
        if batch.product is None or not batch.product.is_active or not batch.is_sellable():
            raise ConflictError("该批次当前不可售。")

        return {
            "batchId": batch.batch_id,
            "productId": batch.product_id,
            "productName": batch.product.product_name,
            "unit": batch.product.unit,
            "retailPrice": f"{batch.product.retail_price:.2f}",
            "expiryDate": batch.expiry_date.isoformat(),
            "shelfStock": format_quantity(batch.shelf_stock),
            "shelfLocation": batch.shelf_location,
            "sellable": True,
        }


def _lookup_id_candidates(raw_key: str, *, prefix: str) -> list[str]:
    key = raw_key.strip()
    if not key:
        return []

    candidates = [key]
    upper_key = key.upper()
    if upper_key not in candidates:
        candidates.append(upper_key)

    if key.isdigit():
        prefixed = f"{prefix}{key}"
        if prefixed not in candidates:
            candidates.append(prefixed)

    return candidates
