"""Sales and inventory reporting services."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from math import ceil

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.enums import OrderStatus
from app.models.order import Order
from app.models.order_detail import OrderDetail
from app.models.product import Product
from app.models.product_batch import ProductBatch
from app.services.common import format_quantity
from app.services.sales_query_service import SalesQueryService
from app.utils.errors import ValidationError
from app.utils.formatting import format_date_display, format_display
from app.services.report_chart_service import ChartFilters, ReportChartService


@dataclass(slots=True)
class SalesReportFilters:
    status: int | None = None
    staff_id: str | None = None
    product_id: str | None = None
    supplier_id: str | None = None
    batch_id: str | None = None
    start: datetime | None = None
    end: datetime | None = None
    page: int = 1
    page_size: int = 20


@dataclass(slots=True)
class InventoryReportFilters:
    product_id: str | None = None
    supplier_id: str | None = None
    batch_id: str | None = None
    expiring_before: date | None = None
    state: str = "all"
    include_archived: bool = False
    page: int = 1
    page_size: int = 20


class ReportService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def sales_report(
        self,
        payload: Mapping[str, object],
        *,
        paginate: bool = True,
    ) -> dict[str, object]:
        filters = self._parse_sales_filters(payload)
        orders = self._list_orders(filters, paginate=False)

        gross_sales = sum((order.total_amount for order in orders), start=Decimal("0.00"))
        net_sales = sum(
            (
                order.actual_amount
                for order in orders
                if SalesQueryService.counts_toward_sales(order)
            ),
            start=Decimal("0.00"),
        )
        discount_amount = sum(
            (order.total_amount - order.actual_amount for order in orders),
            start=Decimal("0.00"),
        )

        total = len(orders)
        total_pages = max(1, ceil(total / filters.page_size)) if total else 1
        if total and filters.page > total_pages:
            filters.page = total_pages
        if paginate:
            start_index = (filters.page - 1) * filters.page_size
            end_index = start_index + filters.page_size
            visible_orders = orders[start_index:end_index]
        else:
            visible_orders = orders

        granularity = str(payload.get("granularity") or "day").strip().lower()
        if granularity not in {"day", "week", "month", "year"}:
            granularity = "day"

        try:
            chart = ReportChartService(self.session)
            chart_filters = ChartFilters(
                status=filters.status,
                staff_id=filters.staff_id,
                product_id=filters.product_id,
                supplier_id=filters.supplier_id,
                batch_id=filters.batch_id,
                start=filters.start,
                end=filters.end,
            )
            chart_data = {
                "trend": chart.trend_data(chart_filters, granularity),
                "category": chart.category_data(chart_filters),
                "memberRatio": chart.member_ratio(chart_filters),
                "memberLevel": chart.member_level_data(chart_filters),
                "granularity": granularity,
            }
        except Exception:
            chart_data = {
                "trend": [],
                "category": [],
                "memberRatio": {"member": "0.00", "nonMember": "0.00"},
                "memberLevel": [],
                "granularity": granularity,
            }

        return {
            "filters": {
                "status": filters.status,
                "staffId": filters.staff_id,
                "productId": filters.product_id,
                "supplierId": filters.supplier_id,
                "batchId": filters.batch_id,
                "start": format_display(filters.start) if filters.start else None,
                "end": format_display(filters.end) if filters.end else None,
                "page": filters.page,
                "pageSize": filters.page_size,
            },
            "summary": {
                "orderCount": total,
                "countedOrders": sum(
                    1 for order in orders if SalesQueryService.counts_toward_sales(order)
                ),
                "voidedOrders": sum(
                    1 for order in orders if order.order_status == int(OrderStatus.VOIDED)
                ),
                "grossSales": f"{gross_sales:.2f}",
                "netSales": f"{net_sales:.2f}",
                "discountAmount": f"{discount_amount:.2f}",
            },
            "chartData": chart_data,
            "total": total,
            "totalPages": total_pages,
            "hasPrevious": paginate and filters.page > 1,
            "hasNext": paginate and filters.page < total_pages,
            "orders": [self._serialize_order(order) for order in visible_orders],
        }

    def inventory_report(
        self,
        payload: Mapping[str, object],
        *,
        paginate: bool = True,
    ) -> dict[str, object]:
        filters = self._parse_inventory_filters(payload)
        batches = [
            batch
            for batch in self._list_batches(include_archived=filters.include_archived)
            if self._matches_inventory_filters(batch, filters)
        ]
        warehouse_total = sum((batch.warehouse_stock for batch in batches), start=0)
        shelf_total = sum((batch.shelf_stock for batch in batches), start=0)
        total = len(batches)
        total_pages = max(1, ceil(total / filters.page_size)) if total else 1
        if total and filters.page > total_pages:
            filters.page = total_pages

        if paginate:
            start_index = (filters.page - 1) * filters.page_size
            visible_batches = batches[start_index : start_index + filters.page_size]
        else:
            visible_batches = batches

        return {
            "filters": {
                "productId": filters.product_id,
                "supplierId": filters.supplier_id,
                "batchId": filters.batch_id,
                "expiringBefore": format_date_display(filters.expiring_before)
                if filters.expiring_before
                else None,
                "state": filters.state,
                "includeArchived": filters.include_archived,
                "page": filters.page,
                "pageSize": filters.page_size,
            },
            "summary": {
                "batchCount": len(batches),
                "warehouseStock": format_quantity(warehouse_total),
                "shelfStock": format_quantity(shelf_total),
            },
            "total": total,
            "totalPages": total_pages,
            "hasPrevious": paginate and filters.page > 1,
            "hasNext": paginate and filters.page < total_pages,
            "batches": [self._serialize_batch(batch) for batch in visible_batches],
        }

    def _list_orders(
        self, filters: SalesReportFilters, *, paginate: bool = True
    ) -> list[Order]:
        stmt = (
            select(Order)
            .options(
                joinedload(Order.member),
                joinedload(Order.staff),
                selectinload(Order.order_details)
                .joinedload(OrderDetail.batch)
                .joinedload(ProductBatch.product)
                .joinedload(Product.supplier),
            )
        )
        # Push all filters to SQL WHERE
        if filters.status is not None:
            stmt = stmt.where(Order.order_status == filters.status)
        if filters.staff_id:
            stmt = stmt.where(Order.staff_id.contains(filters.staff_id))
        if filters.start:
            stmt = stmt.where(Order.transaction_time >= filters.start)
        if filters.end:
            stmt = stmt.where(Order.transaction_time < filters.end)
        if filters.product_id:
            stmt = stmt.where(
                Order.order_details.any(
                    OrderDetail.batch.has(ProductBatch.product_id == filters.product_id)
                )
            )
        if filters.supplier_id:
            stmt = stmt.where(
                Order.order_details.any(
                    OrderDetail.batch.has(
                        ProductBatch.product.has(Product.supplier_id == filters.supplier_id)
                    )
                )
            )
        if filters.batch_id:
            stmt = stmt.where(
                Order.order_details.any(
                    OrderDetail.batch_id.contains(filters.batch_id)
                )
            )
        stmt = stmt.order_by(Order.transaction_time.desc(), Order.order_id.desc())
        if paginate:
            offset = (filters.page - 1) * filters.page_size
            stmt = stmt.offset(offset).limit(filters.page_size)
        return list(self.session.scalars(stmt))

    def _list_batches(self, *, include_archived: bool = False) -> list[ProductBatch]:
        statement = (
            select(ProductBatch)
            .options(joinedload(ProductBatch.product).joinedload(Product.supplier))
            .order_by(ProductBatch.batch_id)
        )
        if not include_archived:
            statement = statement.where(ProductBatch.batch_status == 1)
        return list(self.session.scalars(statement))

    def _parse_sales_filters(self, payload: Mapping[str, object]) -> SalesReportFilters:
        # Validate raw user dates before computing half-open datetime bounds
        user_start = SalesQueryService._extract_date(payload.get("start"))
        user_end = SalesQueryService._extract_date(payload.get("end"))
        if user_start and user_end and user_start > user_end:
            raise ValidationError("开始时间必须早于结束时间。")
        if user_start and user_start > date.today():
            raise ValidationError("开始时间不能晚于今天。")
        if user_end and user_end > date.today():
            raise ValidationError("结束时间不能晚于今天。")

        filters = SalesReportFilters(
            status=SalesQueryService._parse_status(payload.get("status")),
            staff_id=str(payload.get("staff_id") or payload.get("staffId") or "").strip() or None,
            product_id=str(payload.get("product_id") or payload.get("productId") or "").strip()
            or None,
            supplier_id=str(payload.get("supplier_id") or payload.get("supplierId") or "").strip()
            or None,
            batch_id=str(payload.get("batch_id") or payload.get("batchId") or "").strip() or None,
            start=self._parse_datetime(payload.get("start"), field_name="start", is_end=False),
            end=self._parse_datetime(payload.get("end"), field_name="end", is_end=True),
            page=self._parse_positive_int(payload.get("page"), default=1),
        )
        return filters

    def _parse_inventory_filters(self, payload: Mapping[str, object]) -> InventoryReportFilters:
        expiring_before = payload.get("expiring_before") or payload.get("expiringBefore")
        parsed_expiring_before = SalesQueryService.parse_date_filter(
            expiring_before,
            field_label="到期日期",
        )
        state = str(payload.get("state") or "all").strip().lower() or "all"
        if state not in {"all", "sellable", "unsellable"}:
            raise ValidationError("库存状态只能是全部、可售或不可售。")
        return InventoryReportFilters(
            product_id=str(payload.get("product_id") or payload.get("productId") or "").strip()
            or None,
            supplier_id=str(payload.get("supplier_id") or payload.get("supplierId") or "").strip()
            or None,
            batch_id=str(payload.get("batch_id") or payload.get("batchId") or "").strip() or None,
            expiring_before=parsed_expiring_before,
            state=state,
            include_archived=ReportService._parse_bool(
                payload.get("include_archived") or payload.get("includeArchived")
            ),
            page=self._parse_positive_int(payload.get("page"), default=1),
        )

    @staticmethod
    def _matches_inventory_filters(batch: ProductBatch, filters: InventoryReportFilters) -> bool:
        if filters.product_id and batch.product_id != filters.product_id:
            return False
        if filters.supplier_id and (
            batch.product is None or batch.product.supplier_id != filters.supplier_id
        ):
            return False
        if filters.batch_id and filters.batch_id.lower() not in batch.batch_id.lower():
            return False
        if filters.expiring_before and batch.expiry_date > filters.expiring_before:
            return False
        if filters.state != "all":
            is_sellable = ReportService._is_batch_sellable(batch)
            if filters.state == "sellable" and not is_sellable:
                return False
            if filters.state == "unsellable" and is_sellable:
                return False
        return True

    @staticmethod
    def _serialize_order(order: Order) -> dict[str, object]:
        return {
            "orderId": order.order_id,
            "transactionTime": format_display(order.transaction_time),
            "staffId": order.staff_id,
            "staffName": order.staff.staff_name if order.staff else None,
            "memberId": order.member_id,
            "memberName": order.member.member_name if order.member else None,
            "totalAmount": f"{order.total_amount:.2f}",
            "actualAmount": f"{order.actual_amount:.2f}",
            "orderStatus": {
                "code": order.order_status,
                "key": OrderStatus(order.order_status).key,
                "label": OrderStatus(order.order_status).label,
            },
            "countedInSales": SalesQueryService.counts_toward_sales(order),
            "items": [
                {
                    "batchId": detail.batch_id,
                    "productId": detail.batch.product_id if detail.batch else None,
                    "productName": detail.batch.product.product_name
                    if detail.batch and detail.batch.product
                    else None,
                    "quantity": format_quantity(detail.quantity),
                    "salesPrice": f"{detail.sales_price:.2f}",
                }
                for detail in order.order_details
            ],
        }

    @staticmethod
    def _serialize_batch(batch: ProductBatch) -> dict[str, object]:
        sellable_state = "可售" if ReportService._is_batch_sellable(batch) else "不可售"
        return {
            "batchId": batch.batch_id,
            "productId": batch.product_id,
            "productName": batch.product.product_name if batch.product else None,
            "supplierId": batch.product.supplier_id if batch.product else None,
            "supplierName": batch.product.supplier.company_name
            if batch.product and batch.product.supplier
            else None,
            "warehouseStock": format_quantity(batch.warehouse_stock),
            "shelfStock": format_quantity(batch.shelf_stock),
            "expiryDate": format_date_display(batch.expiry_date),
            "shelfLocation": batch.shelf_location,
            "sellableState": sellable_state,
            "batchStatus": batch.batch_status,
            "isArchived": batch.is_archived,
        }

    @staticmethod
    def _is_batch_sellable(batch: ProductBatch) -> bool:
        return batch.expiry_date >= date.today() and batch.shelf_stock > 0

    @staticmethod
    def _parse_datetime(raw_value: object, *, field_name: str, is_end: bool) -> datetime | None:
        return SalesQueryService.parse_datetime_filter(
            raw_value,
            field_name=field_name,
            is_end=is_end,
        )

    @staticmethod
    def _parse_positive_int(raw_value: object, *, default: int) -> int:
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
    def _parse_bool(raw_value: object) -> bool:
        return str(raw_value or "").strip().lower() in {"1", "true", "yes", "on"}
