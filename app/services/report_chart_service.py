"""Chart data aggregation for sales report dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, cast, func, literal_column, select
from sqlalchemy.orm import Session

from app.models.enums import OrderStatus
from app.models.order import Order
from app.models.order_detail import OrderDetail
from app.models.product import Product
from app.models.product_batch import ProductBatch


@dataclass(slots=True)
class ChartFilters:
    status: int | None = None
    staff_id: str | None = None
    product_id: str | None = None
    supplier_id: str | None = None
    batch_id: str | None = None
    start: datetime | None = None
    end: datetime | None = None


class ReportChartService:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def trend_data(
        self, filters: ChartFilters, granularity: str
    ) -> list[dict[str, object]]:
        """Return [{date, grossSales, netSales}, ...] grouped by date."""
        date_col = self._date_trunc(Order.transaction_time, granularity)
        stmt = self._apply_filters(
            select(
                date_col.label("period"),
                func.sum(Order.total_amount).label("gross"),
                func.sum(Order.actual_amount).label("net"),
            ),
            filters,
        ).group_by(date_col).order_by(date_col)
        rows = self.session.execute(stmt).all()
        return [
            {"date": self._format_date_label(row.period, granularity),
             "grossSales": f"{row.gross or 0:.2f}",
             "netSales": f"{row.net or 0:.2f}"}
            for row in rows
        ]

    def category_data(self, filters: ChartFilters) -> list[dict[str, object]]:
        """Return [{category, actualAmount, ratio}, ...] sorted by amount desc."""
        stmt = self._apply_filters(
            select(
                Product.category.label("category"),
                func.sum(Order.actual_amount).label("amount"),
                func.count(Order.order_id).label("orderCount"),
            )
            .join(OrderDetail, OrderDetail.order_id == Order.order_id)
            .join(ProductBatch, ProductBatch.batch_id == OrderDetail.batch_id)
            .join(Product, Product.product_id == ProductBatch.product_id),
            filters,
        ).group_by(Product.category).order_by(func.sum(Order.actual_amount).desc())
        rows = self.session.execute(stmt).all()
        total = sum((row.amount for row in rows), start=Decimal("0.00"))
        return [
            {
                "category": row.category,
                "actualAmount": f"{row.amount:.2f}",
                "orderCount": row.orderCount,
                "ratio": f"{(row.amount / total * 100):.1f}" if total else "0.0",
            }
            for row in rows
        ]

    def member_ratio(self, filters: ChartFilters) -> dict[str, object]:
        """Return {member, nonMember} actual amounts."""
        member_val = self.session.execute(
            self._apply_filters(
                select(func.sum(Order.actual_amount)),
                filters,
            ).where(Order.member_id.isnot(None))
        ).scalar() or Decimal("0.00")
        non_member_val = self.session.execute(
            self._apply_filters(
                select(func.sum(Order.actual_amount)),
                filters,
            ).where(Order.member_id.is_(None))
        ).scalar() or Decimal("0.00")
        return {
            "member": f"{member_val:.2f}",
            "nonMember": f"{non_member_val:.2f}",
        }

    def member_level_data(self, filters: ChartFilters) -> list[dict[str, object]]:
        """Return [{level, amount, ratio}, ...] for each member level + non-member."""
        from app.models.member import Member
        from app.services.member_level_service import iter_member_level_rules

        level_display = {rule.level: rule.display_name for rule in iter_member_level_rules()}

        member_totals = self.session.execute(
            self._apply_filters(
                select(
                    Member.member_level.label("level"),
                    func.sum(Order.actual_amount).label("amount"),
                )
                .join(Member, Member.member_id == Order.member_id),
                filters,
            ).group_by(Member.member_level)
        ).all()

        non_member_val = self.session.execute(
            self._apply_filters(
                select(func.sum(Order.actual_amount)),
                filters,
            ).where(Order.member_id.is_(None))
        ).scalar() or Decimal("0.00")

        total = sum((row.amount for row in member_totals), start=Decimal("0.00"))
        total += non_member_val

        result = []
        for row in member_totals:
            result.append({
                "level": level_display.get(row.level, row.level) if row.level else "未分级",
                "amount": f"{row.amount:.2f}",
                "ratio": f"{(row.amount / total * 100):.1f}" if total else "0.0",
            })
        if non_member_val > 0:
            result.append({
                "level": "散客",
                "amount": f"{non_member_val:.2f}",
                "ratio": f"{(non_member_val / total * 100):.1f}" if total else "0.0",
            })
        return result

    def compare_trend_data(
        self,
        filters: ChartFilters,
        items: list[tuple[str, str]],  # [("product", "PRD001"), ("batch", "B-001")]
        granularity: str,
    ) -> list[dict[str, object]]:
        """Return one series per item for multi-series comparison chart."""
        date_col = self._date_trunc(Order.transaction_time, granularity)
        series = []

        for item_type, item_id in items:
            item_filter = ChartFilters(
                status=filters.status,
                staff_id=filters.staff_id,
                start=filters.start,
                end=filters.end,
            )
            if item_type == "product":
                item_filter.product_id = item_id
            else:
                item_filter.batch_id = item_id

            rows = self.session.execute(
                self._apply_filters(
                    select(
                        date_col.label("period"),
                        func.sum(Order.total_amount).label("gross"),
                        func.sum(Order.actual_amount).label("net"),
                        func.count(Order.order_id).label("cnt"),
                    ),
                    item_filter,
                ).group_by(date_col).order_by(date_col)
            ).all()

            label = self._resolve_item_label(item_type, item_id)
            series.append({
                "label": label,
                "type": item_type,
                "id": item_id,
                "data": [
                    {
                        "date": self._format_date_label(row.period, granularity),
                        "grossSales": f"{row.gross or 0:.2f}",
                        "netSales": f"{row.net or 0:.2f}",
                        "orderCount": row.cnt,
                    }
                    for row in rows
                ],
            })

        return series

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _resolve_item_label(self, item_type: str, item_id: str) -> str:
        """Return a display label for a comparison item."""
        if item_type == "product":
            product = self.session.get(Product, item_id)
            return product.product_name if product else item_id
        else:
            return item_id

    @staticmethod
    def _apply_filters(stmt, filters: ChartFilters):
        """Apply shared WHERE clauses to a statement that selects from Order."""
        stmt = stmt.where(Order.order_status != int(OrderStatus.VOIDED))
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
                    OrderDetail.batch.has(
                        ProductBatch.product_id == filters.product_id
                    )
                )
            )
        if filters.supplier_id:
            stmt = stmt.where(
                Order.order_details.any(
                    OrderDetail.batch.has(
                        ProductBatch.product.has(
                            Product.supplier_id == filters.supplier_id
                        )
                    )
                )
            )
        if filters.batch_id:
            stmt = stmt.where(
                Order.order_details.any(
                    OrderDetail.batch_id.contains(filters.batch_id)
                )
            )
        return stmt

    def _date_trunc(self, col, granularity: str):
        """Return a SQLAlchemy expression for T-SQL date truncation."""
        dialect_name = self.session.get_bind().dialect.name
        if dialect_name == "sqlite":
            if granularity == "week":
                return func.date(col, func.printf("-%s days", func.strftime("%w", col)))
            if granularity == "month":
                return func.strftime("%Y-%m-01", col)
            if granularity == "year":
                return func.strftime("%Y-01-01", col)
            return func.date(col)

        if granularity == "week":
            return func.dateadd(
                literal_column("DAY"),
                1 - func.datepart(literal_column("WEEKDAY"), col),
                cast(col, Date),
            )
        if granularity == "month":
            return func.datefromparts(
                func.year(col), func.month(col), 1
            )
        if granularity == "year":
            return func.datefromparts(func.year(col), 1, 1)
        # default: day
        return cast(col, Date)

    @staticmethod
    def _format_date_label(period_value, granularity: str) -> str:
        """Format a truncated date/week/month value for chart X-axis."""
        if period_value is None:
            return ""
        if isinstance(period_value, str):
            try:
                period_value = date.fromisoformat(period_value[:10])
            except ValueError:
                return period_value
        if isinstance(period_value, datetime):
            dt = period_value
            if granularity == "year":
                return str(dt.year)
            if granularity == "week":
                return dt.strftime("%m/%d")
            if granularity == "month":
                return dt.strftime("%Y/%m")
            return dt.strftime("%m/%d")
        # DATE type returns a date object
        if isinstance(period_value, date):
            if granularity == "year":
                return str(period_value.year)
            if granularity == "week":
                return period_value.strftime("%m/%d")
            if granularity == "month":
                return period_value.strftime("%Y/%m")
            return period_value.strftime("%m/%d")
        return str(period_value)
