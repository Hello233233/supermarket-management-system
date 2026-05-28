"""Shelf putaway, transfer, and remove workflows."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from math import ceil

from sqlalchemy.orm import Session
from werkzeug.datastructures import MultiDict
from werkzeug.urls import urlencode

from app.repositories.product_batch_repository import ProductBatchRepository
from app.services.common import format_quantity
from app.services.stock_service import SHELF_AREAS, SHELF_LEVELS, SHELF_NUMBERS, StockService
from app.services.unit_of_work import UnitOfWork
from app.utils.errors import NotFoundError, ValidationError

SHELF_STATE_OPTIONS = (
    {"value": "all", "label": "全部状态"},
    {"value": "sellable", "label": "可售"},
    {"value": "unsellable", "label": "不可售"},
)


@dataclass(slots=True)
class ShelfWorkbenchFilters:
    batch_id: str = ""
    product_id: str = ""
    shelf_area: str = ""
    shelf_number: str = ""
    shelf_level: str = ""
    shelf_location: str = ""
    state: str = "all"
    include_archived: bool = False
    only_shelved: bool = True
    sort_by: str = "location"
    page: int = 1


class ShelfService:
    PAGE_SIZE = 20

    def __init__(self, session: Session) -> None:
        self.session = session
        self.batches = ProductBatchRepository(session)

    def workbench(self, payload: Mapping[str, object]) -> dict[str, object]:
        filters = self._parse_workbench_filters(payload)
        query_args = {
            "batch_id": filters.batch_id or None,
            "product_id": filters.product_id or None,
            "shelf_location": filters.shelf_location or None,
            "shelf_area": filters.shelf_area or None,
            "shelf_number": filters.shelf_number or None,
            "shelf_level": filters.shelf_level or None,
            "state": filters.state,
            "include_archived": filters.include_archived,
            "only_shelved": filters.only_shelved,
        }
        total = self.batches.count_for_shelf_workbench(**query_args)
        total_pages = max(1, ceil(total / self.PAGE_SIZE)) if total else 1
        if total and filters.page > total_pages:
            filters.page = total_pages
        batches = self.batches.list_for_shelf_workbench(
            **query_args,
            sort_by=filters.sort_by,
            page=filters.page,
            page_size=self.PAGE_SIZE,
        )
        return {
            "filters": {
                "batchId": filters.batch_id,
                "productId": filters.product_id,
                "shelfArea": filters.shelf_area,
                "shelfNumber": filters.shelf_number,
                "shelfLevel": filters.shelf_level,
                "shelfLocation": filters.shelf_location,
                "state": filters.state,
                "includeArchived": filters.include_archived,
                "onlyShelved": filters.only_shelved,
                "sortBy": filters.sort_by,
                "page": filters.page,
                "pageSize": self.PAGE_SIZE,
            },
            "stateOptions": SHELF_STATE_OPTIONS,
            "batches": [self._serialize_workbench_batch(batch) for batch in batches],
            "total": total,
            "totalPages": total_pages,
            "hasPrevious": filters.page > 1,
            "hasNext": filters.page < total_pages,
            "previousQuery": self._build_return_query(filters, page=filters.page - 1),
            "nextQuery": self._build_return_query(filters, page=filters.page + 1),
            "currentQuery": self._build_return_query(filters, page=filters.page),
            "returnQuery": self._build_return_query(filters),
        }

    def get_batch_context(self, batch_id: str) -> dict[str, object]:
        batch_id = batch_id.strip()
        if not batch_id:
            raise ValidationError("批次号不能为空。")
        batch = self.batches.get_by_id(batch_id)
        if batch is None:
            raise NotFoundError(f"未找到批次 {batch_id}。")
        context = self._serialize_workbench_batch(batch)
        context["shelfOccupancyByLocation"] = self._serialize_shelf_occupancy(
            self.batches.list_shelf_occupancy()
        )
        return context

    def putaway(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        batch_id = str(payload.get("batch_id", "")).strip()
        quantity = payload.get("quantity")
        if not batch_id:
            raise ValidationError("批次号不能为空。")
        if quantity in (None, ""):
            raise ValidationError("数量不能为空。")
        location = StockService.normalize_shelf_location(payload)

        with UnitOfWork.from_session(self.session) as uow:
            stock = StockService(uow)
            stock.putaway(
                batch_id,
                quantity,
                location=location,
                actor_id=actor_id,
                source="putaway",
            )
            batch = uow.product_batches.get_by_id(batch_id)
            return {
                "batchId": batch_id,
                "location": batch.shelf_location or "",
                "warehouseStock": format_quantity(batch.warehouse_stock),
                "shelfStock": format_quantity(batch.shelf_stock),
            }

    def transfer(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        batch_id = str(payload.get("batch_id", "")).strip()
        if not batch_id:
            raise ValidationError("批次号不能为空。")
        location = StockService.normalize_shelf_location(payload)

        with UnitOfWork.from_session(self.session) as uow:
            stock = StockService(uow)
            stock.transfer(batch_id, location=location, actor_id=actor_id, source="transfer")
            batch = uow.product_batches.get_by_id(batch_id)
            return {
                "batchId": batch_id,
                "location": batch.shelf_location or "",
                "shelfStock": format_quantity(batch.shelf_stock),
            }

    def remove(self, payload: Mapping[str, object], *, actor_id: str) -> dict[str, str]:
        batch_id = str(payload.get("batch_id", "")).strip()
        quantity = payload.get("quantity")
        target = str(
            payload.get("target_status") or payload.get("target") or "warehouse"
        ).strip()
        reason = str(payload.get("reason", "")).strip()
        if not batch_id:
            raise ValidationError("批次号不能为空。")
        if quantity in (None, ""):
            raise ValidationError("数量不能为空。")
        if target.strip().lower() in {"unavailable", "hold"} and not reason:
            raise ValidationError("暂存不可售必须填写原因。")

        with UnitOfWork.from_session(self.session) as uow:
            stock = StockService(uow)
            target_status = stock.remove_shelf_stock(
                batch_id,
                quantity,
                actor_id=actor_id,
                source="shelf-remove",
                target=target,
                reason=reason or None,
            )
            batch = uow.product_batches.get_by_id(batch_id)
            return {
                "batchId": batch_id,
                "status": target_status,
                "location": batch.shelf_location or "",
                "warehouseStock": format_quantity(batch.warehouse_stock),
                "shelfStock": format_quantity(batch.shelf_stock),
                "targetStatus": target_status,
            }

    def _parse_workbench_filters(self, payload: Mapping[str, object]) -> ShelfWorkbenchFilters:
        state = str(payload.get("state") or "all").strip().lower()
        allowed_states = {option["value"] for option in SHELF_STATE_OPTIONS}
        if state not in allowed_states:
            raise ValidationError("货架状态筛选不正确。")

        shelf_area = str(payload.get("shelf_area") or "").strip().upper()
        shelf_number = str(payload.get("shelf_number") or "").strip()
        shelf_level = str(payload.get("shelf_level") or "").strip()
        shelf_location = ""
        if shelf_area:
            if shelf_area not in SHELF_AREAS:
                raise ValidationError("货架位置不在允许范围内。")
        if shelf_number:
            shelf_number = shelf_number.zfill(2)
            if shelf_number not in SHELF_NUMBERS:
                raise ValidationError("货架位置不在允许范围内。")
        if shelf_level:
            shelf_level = shelf_level.zfill(2)
            if shelf_level not in SHELF_LEVELS:
                raise ValidationError("货架位置不在允许范围内。")
        if shelf_area and shelf_number and shelf_level:
            shelf_location = StockService.normalize_shelf_location(
                {
                    "shelf_area": shelf_area,
                    "shelf_number": shelf_number,
                    "shelf_level": shelf_level,
                }
            )
            shelf_area, shelf_number, shelf_level = shelf_location.split("-")

        sort_by = str(payload.get("sort_by") or "location").strip().lower()
        if sort_by not in {"location", "expiry", "product"}:
            sort_by = "location"

        return ShelfWorkbenchFilters(
            batch_id=str(payload.get("batch_id") or "").strip(),
            product_id=str(payload.get("product_id") or "").strip(),
            shelf_area=shelf_area,
            shelf_number=shelf_number,
            shelf_level=shelf_level,
            shelf_location=shelf_location,
            state=state,
            include_archived=self._parse_bool(
                payload.get("include_archived") or payload.get("includeArchived")
            ),
            only_shelved=not self._parse_bool(
                payload.get("show_unshelved")
            ),
            sort_by=sort_by,
            page=self._parse_positive_int(payload.get("page"), default=1),
        )

    @staticmethod
    def _build_return_query(filters: ShelfWorkbenchFilters, *, page: int | None = None) -> str:
        values = MultiDict()
        for key, value in (
            ("batch_id", filters.batch_id),
            ("product_id", filters.product_id),
            ("shelf_area", filters.shelf_area),
            ("shelf_number", filters.shelf_number),
            ("shelf_level", filters.shelf_level),
            ("state", filters.state if filters.state != "all" else ""),
            ("include_archived", "1" if filters.include_archived else ""),
            ("sort_by", filters.sort_by if filters.sort_by != "location" else ""),
            ("show_unshelved", "1" if not filters.only_shelved else ""),
            ("page", str(page) if page is not None and page > 0 else ""),
        ):
            if value:
                values.add(key, value)
        return urlencode(values)

    @staticmethod
    def _serialize_workbench_batch(batch) -> dict[str, object]:
        sellable = StockService.is_batch_sellable(batch, on_date=date.today())
        shelf_area, shelf_number, shelf_level = ShelfService._split_shelf_location(
            batch.shelf_location
        )
        return {
            "batchId": batch.batch_id,
            "productId": batch.product_id,
            "productName": batch.product.product_name if batch.product else "",
            "warehouseStock": format_quantity(batch.warehouse_stock),
            "shelfStock": format_quantity(batch.shelf_stock),
            "shelfLocation": batch.shelf_location or "",
            "shelfArea": shelf_area,
            "shelfNumber": shelf_number,
            "shelfLevel": shelf_level,
            "currentLocation": batch.shelf_location or "未上架",
            "expiryDate": batch.expiry_date.isoformat(),
            "sellable": sellable,
            "state": "sellable" if sellable else "unsellable",
            "stateLabel": "可售" if sellable else "不可售",
            "batchStatus": batch.batch_status,
            "isArchived": batch.is_archived,
        }

    @staticmethod
    def _split_shelf_location(location: str | None) -> tuple[str, str, str]:
        if not location:
            return "", "", ""
        parts = location.split("-")
        if len(parts) != 3:
            return "", "", ""
        return parts[0], parts[1], parts[2]

    @staticmethod
    def _serialize_shelf_occupancy(batches) -> dict[str, list[dict[str, str]]]:
        occupancy: dict[str, list[dict[str, str]]] = {}
        for batch in batches:
            if not batch.shelf_location:
                continue
            occupancy.setdefault(batch.shelf_location, []).append(
                {
                    "batchId": batch.batch_id,
                    "productId": batch.product_id,
                    "productName": batch.product.product_name if batch.product else "",
                }
            )
        return occupancy

    @staticmethod
    def _parse_bool(raw_value: object) -> bool:
        return str(raw_value or "").strip().lower() in {"1", "true", "yes", "on"}

    @staticmethod
    def _parse_positive_int(raw_value: object, *, default: int) -> int:
        if raw_value in (None, ""):
            return default
        try:
            parsed = int(raw_value)
        except (TypeError, ValueError):
            return default
        return parsed if parsed > 0 else default
