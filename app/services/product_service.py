"""Product and batch maintenance service."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from math import ceil
from typing import Any

from sqlalchemy.orm import Session

from app.models.enums import BusinessStatus, ProductStatus
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.repositories.product_batch_repository import ProductBatchRepository
from app.repositories.product_repository import ProductRepository
from app.repositories.supplier_repository import SupplierRepository
from app.repositories.system_repository import SystemRepository
from app.services.batch_label_service import BatchLabelService
from app.services.stock_service import StockService
from app.utils.errors import ConflictError, NotFoundError, ValidationError

UNIT_SPEC_UNITS = {"g", "kg", "ml", "L", "个", "片", "支"}
UNIT_PACKAGE_UNITS = {"瓶", "箱", "袋", "盒", "包", "个", "件", "罐", "杯", "桶"}
LEGACY_UNIT_ALIASES = {
    "bottle": "瓶",
    "box": "盒",
    "bag": "袋",
    "cup": "杯",
}
NORMALIZED_UNIT_PATTERN = re.compile(
    r"^(?:(?P<quantity>[1-9]\d*)(?P<spec>g|kg|ml|L|个|片|支)/)?"
    r"(?P<package>瓶|箱|袋|盒|包|个|件|罐|杯|桶)$"
)


@dataclass(slots=True)
class ProductListFilters:
    query: str = ""
    keywords: tuple[str, ...] = ()
    page: int = 1
    page_size: int = 20


@dataclass(slots=True)
class ProductListResult:
    items: list[Product]
    filters: ProductListFilters
    total: int

    @property
    def total_pages(self) -> int:
        return max(1, ceil(self.total / self.filters.page_size)) if self.total else 1

    @property
    def has_previous(self) -> bool:
        return self.filters.page > 1

    @property
    def has_next(self) -> bool:
        return self.filters.page < self.total_pages


class ProductService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.products = ProductRepository(session)
        self.batches = ProductBatchRepository(session)
        self.suppliers = SupplierRepository(session)
        self.system = SystemRepository(session)
        self.batch_labels = BatchLabelService()

    def list_products(self, payload: Mapping[str, object] | None = None) -> ProductListResult:
        filters = self._parse_list_filters(payload or {})
        items, total = self.products.list_filtered(
            keywords=filters.keywords,
            page=filters.page,
            page_size=filters.page_size,
        )

        if total and filters.page > max(1, ceil(total / filters.page_size)):
            filters.page = max(1, ceil(total / filters.page_size))
            items, total = self.products.list_filtered(
                keywords=filters.keywords,
                page=filters.page,
                page_size=filters.page_size,
            )

        return ProductListResult(items=items, filters=filters, total=total)

    def list_all_products(self) -> list[Product]:
        return self.products.list_all()

    def get_product(self, product_id: str) -> Product:
        product = self.products.get_by_id(product_id)
        if product is None:
            raise NotFoundError(f"未找到商品 {product_id}。")
        return product

    def create_product(
        self, payload: Mapping[str, object], *, actor_id: str
    ) -> tuple[Product, ProductBatch | None]:
        product_id = str(payload.get("product_id", "")).strip()
        if not product_id:
            raise ValidationError("商品编号不能为空。")
        if self.products.get_by_id(product_id):
            raise ConflictError(f"商品 {product_id} 已存在。")

        supplier_id = str(payload.get("supplier_id", "")).strip()
        if not supplier_id:
            raise ValidationError("供应商编号不能为空。")
        supplier = self.suppliers.get_by_id(supplier_id)
        if supplier is None:
            raise NotFoundError(f"未找到供应商 {supplier_id}。")
        if supplier.business_status != int(BusinessStatus.ACTIVE):
            raise ConflictError("已停用的供应商不能用于新建商品。")

        product = Product(
            product_id=product_id,
            supplier_id=supplier_id,
            product_name=str(payload.get("product_name", "")).strip(),
            unit=self._normalize_unit(payload),
            retail_price=self._decimal(payload.get("retail_price"), field_name="零售价"),
            product_status=self._product_status(
                payload.get("product_status", ProductStatus.ACTIVE.value)
            ),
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
            operation_description=f"已创建商品 {product.product_id}",
        )
        self.session.commit()
        return product, batch

    def update_product(
        self, product_id: str, payload: Mapping[str, object], *, actor_id: str
    ) -> tuple[Product, ProductBatch | None]:
        product = self.get_product(product_id)

        if "supplier_id" in payload:
            supplier_id = str(payload.get("supplier_id", "")).strip()
            if not supplier_id:
                raise ValidationError("供应商编号不能为空。")
            supplier = self.suppliers.get_by_id(supplier_id)
            if supplier is None:
                raise NotFoundError(f"未找到供应商 {supplier_id}。")
            if supplier.business_status != int(BusinessStatus.ACTIVE):
                raise ConflictError("已停用的供应商不能分配给商品。")
            product.supplier_id = supplier.supplier_id
        if "product_name" in payload:
            product.product_name = str(payload.get("product_name", "")).strip()
        if "unit" in payload or self._has_unit_component_payload(payload):
            product.unit = self._normalize_unit(payload)
        if "retail_price" in payload and payload.get("retail_price") not in (None, ""):
            product.retail_price = self._decimal(payload.get("retail_price"), field_name="零售价")
        if "product_status" in payload and payload.get("product_status") is not None:
            product.product_status = self._product_status(payload.get("product_status"))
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
                    raise ConflictError("该批次已属于其他商品。")
                batch = existing_batch
                if payload.get("manufacture_date"):
                    batch.manufacture_date = self._date(
                        payload.get("manufacture_date"),
                        field_name="生产日期",
                    )
                if payload.get("expiry_date"):
                    batch.expiry_date = self._date(
                        payload.get("expiry_date"),
                        field_name="到期日期",
                    )
                if payload.get("purchase_price") not in (None, ""):
                    batch.purchase_price = self._decimal(
                        payload.get("purchase_price"),
                        field_name="采购价",
                    )
                if payload.get("warehouse_stock") not in (None, ""):
                    batch.warehouse_stock = self._decimal(
                        payload.get("warehouse_stock"),
                        field_name="仓库库存",
                        integer=True,
                    )
                if payload.get("shelf_stock") not in (None, ""):
                    batch.shelf_stock = self._decimal(
                        payload.get("shelf_stock"),
                        field_name="货架库存",
                        integer=True,
                    )
                if self._has_shelf_location_payload(payload):
                    batch.shelf_location = self._normalize_optional_shelf_location(payload)
                self._validate_batch(batch)

        self.system.add_log(
            staff_id=actor_id,
            operation_type="product.update",
            operation_description=f"已更新商品 {product.product_id}",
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
            raise ConflictError(f"批次 {batch_id} 已存在。")
        batch = ProductBatch(
            batch_id=batch_id,
            product_id=product_id,
            manufacture_date=self._date(payload.get("manufacture_date"), field_name="生产日期"),
            expiry_date=self._date(payload.get("expiry_date"), field_name="到期日期"),
            purchase_price=self._decimal(payload.get("purchase_price"), field_name="采购价"),
            warehouse_stock=self._decimal(
                payload.get("warehouse_stock", "0.000"),
                field_name="仓库库存",
                integer=True,
            ),
            shelf_stock=self._decimal(
                payload.get("shelf_stock", "0.000"),
                field_name="货架库存",
                integer=True,
            ),
            shelf_location=self._normalize_optional_shelf_location(payload),
        )
        self._validate_batch(batch)
        return batch

    def _validate_product(self, product: Product) -> None:
        if not product.product_name:
            raise ValidationError("商品名称不能为空。")
        if not product.unit:
            raise ValidationError("单位不能为空。")
        if not product.category:
            raise ValidationError("分类不能为空。")
        if product.retail_price < 0:
            raise ValidationError("零售价不能为负数。")
        if product.product_status not in {int(item) for item in ProductStatus}:
            raise ValidationError("商品状态不正确。")

    def _validate_batch(self, batch: ProductBatch) -> None:
        if batch.purchase_price < 0:
            raise ValidationError("采购价不能为负数。")
        if batch.warehouse_stock < 0 or batch.shelf_stock < 0:
            raise ValidationError("批次库存不能为负数。")
        if batch.manufacture_date > batch.expiry_date:
            raise ValidationError("生产日期不能晚于到期日期。")

    @staticmethod
    def _has_shelf_location_payload(payload: Mapping[str, object]) -> bool:
        keys = {
            "shelf_location",
            "location",
            "shelf_area",
            "area",
            "shelf_number",
            "shelf",
            "shelf_level",
            "level",
        }
        return any(key in payload for key in keys)

    @classmethod
    def _normalize_optional_shelf_location(cls, payload: Mapping[str, object]) -> str | None:
        has_components = any(
            str(payload.get(key) or "").strip()
            for key in ("shelf_area", "area", "shelf_number", "shelf", "shelf_level", "level")
        )
        raw_location = str(payload.get("shelf_location") or payload.get("location") or "").strip()
        if not has_components and not raw_location:
            return None
        return StockService.normalize_shelf_location(payload if has_components else raw_location)

    @staticmethod
    def _decimal(raw: object, *, field_name: str, integer: bool = False) -> Decimal:
        if raw in (None, ""):
            raise ValidationError(f"{field_name}不能为空。")
        try:
            parsed = Decimal(str(raw))
        except Exception as exc:  # pragma: no cover
            raise ValidationError(f"{field_name}格式不正确。") from exc
        if integer and parsed != parsed.to_integral_value():
            raise ValidationError(f"{field_name}必须为整数。")
        return parsed

    @staticmethod
    def _normalize_unit(payload: Mapping[str, object]) -> str:
        spec_quantity = str(payload.get("unit_spec_quantity") or "").strip()
        spec_unit = str(payload.get("unit_spec_unit") or "").strip()
        package_unit = str(payload.get("unit_package_unit") or "").strip()

        if spec_quantity or spec_unit or package_unit:
            if not package_unit:
                raise ValidationError("包装单位不能为空。")
            if package_unit not in UNIT_PACKAGE_UNITS:
                raise ValidationError("包装单位不在允许范围内。")
            if spec_quantity or spec_unit:
                if not spec_quantity or not spec_unit:
                    raise ValidationError("规格数量和规格单位必须同时填写。")
                if not spec_quantity.isdecimal() or int(spec_quantity) <= 0:
                    raise ValidationError("规格数量必须为正整数。")
                if spec_unit not in UNIT_SPEC_UNITS:
                    raise ValidationError("规格单位不在允许范围内。")
                return f"{int(spec_quantity)}{spec_unit}/{package_unit}"
            return package_unit

        raw_unit = str(payload.get("unit", "")).strip()
        normalized = LEGACY_UNIT_ALIASES.get(raw_unit.lower(), raw_unit)
        if not normalized:
            raise ValidationError("单位不能为空。")
        if not NORMALIZED_UNIT_PATTERN.fullmatch(normalized):
            raise ValidationError("单位必须使用规范格式，例如 500g/瓶、30个/箱 或 袋。")
        return normalized

    @staticmethod
    def _has_unit_component_payload(payload: Mapping[str, object]) -> bool:
        return any(
            key in payload
            for key in ("unit_spec_quantity", "unit_spec_unit", "unit_package_unit")
        )

    @staticmethod
    def _date(raw: object, *, field_name: str) -> date:
        if raw in (None, ""):
            raise ValidationError(f"{field_name}不能为空。")
        normalized = re.sub(r"\s+", "", str(raw))
        normalized = (
            normalized.replace("年", "-")
            .replace("月", "-")
            .replace("日", "")
            .replace("/", "-")
            .replace(".", "-")
        )
        try:
            return date.fromisoformat(normalized)
        except ValueError as exc:
            raise ValidationError(f"{field_name}必须使用 YYYY-MM-DD 格式。") from exc

    def _parse_list_filters(self, payload: Mapping[str, object]) -> ProductListFilters:
        query = str(payload.get("q", "") or "").strip()
        return ProductListFilters(
            query=query,
            keywords=tuple(self._split_keywords(query)),
            page=self._parse_positive_int(payload.get("page"), default=1),
        )

    @staticmethod
    def _split_keywords(query: str) -> list[str]:
        return [keyword for keyword in re.split(r"\s+", query) if keyword]

    @staticmethod
    def _parse_positive_int(raw_value: Any, *, default: int) -> int:
        if raw_value in (None, ""):
            return default
        try:
            parsed = int(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValidationError("分页参数不正确。") from exc
        if parsed < 1:
            raise ValidationError("分页参数不正确。")
        return parsed

    @staticmethod
    def _product_status(raw: object) -> int:
        try:
            status = int(raw)
        except (TypeError, ValueError) as exc:
            raise ValidationError("商品状态不正确。") from exc
        if status not in {int(item) for item in ProductStatus}:
            raise ValidationError("商品状态不正确。")
        return status
