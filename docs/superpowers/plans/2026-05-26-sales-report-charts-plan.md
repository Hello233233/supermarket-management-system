# Sales Report Chart Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade `/reports/sales` from a filtered order list into an analytical dashboard with 4 charts (trend line, category doughnut, category bar, member ratio doughnut) while keeping the detail table and Excel export.

**Architecture:** New `ReportChartService` performs SQL Server GROUP BY aggregation for chart data. Existing `ReportService._list_orders()` is refactored to push WHERE filters to SQL (OFFSET/FETCH pagination) instead of loading all orders into memory. Chart data is SSR-embedded as JSON; Chart.js renders on `<canvas>`. No new HTTP endpoints — everything flows through the existing page render.

**Tech Stack:** Python/Flask, SQLAlchemy, Jinja2, Bootstrap 5, Chart.js 4.x (local static file), SQL Server (T-SQL date truncation).

---

### Task 1: Download Chart.js as local static asset

**Files:**
- Create: `app/static/vendor/chart.umd.min.js`

- [ ] **Step 1: Download Chart.js 4.4.x UMD build**

```bash
curl -L -o app/static/vendor/chart.umd.min.js \
  "https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js"
```

If `curl` is unavailable, use `Invoke-WebRequest`:

```powershell
Invoke-WebRequest -Uri "https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js" `
  -OutFile "app/static/vendor/chart.umd.min.js"
```

- [ ] **Step 2: Verify the file exists and has reasonable size**

```bash
ls -lh app/static/vendor/chart.umd.min.js
```

Expected: ~200KB file.

- [ ] **Step 3: Commit**

```bash
git add app/static/vendor/chart.umd.min.js
git commit -m "feat: add Chart.js 4.4.7 as local static asset for sales report charts

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 2: Create chart container CSS

**Files:**
- Create: `app/static/css/sales-report.css`

- [ ] **Step 1: Write the CSS file**

```css
/* Chart sections */
.charts-section {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.chart-card {
  background: var(--bs-body-bg);
}

.chart-card .card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--bs-body-bg);
  border-bottom: 1px solid var(--bs-border-color);
  padding: 0.75rem 1rem;
}

.chart-card .card-header .chart-title {
  font-weight: 600;
  font-size: 0.92rem;
}

.chart-card .card-body {
  padding: 0.75rem;
}

.chart-container {
  position: relative;
  width: 100%;
  height: 350px;
}

.chart-download-btn {
  font-size: 0.78rem;
  padding: 0.15rem 0.6rem;
}

/* Two-column chart row */
.charts-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1.25rem;
}

/* Trend granularity inline in filter bar */
.granularity-select {
  min-width: 6rem;
}

@media (max-width: 767.98px) {
  .charts-row {
    grid-template-columns: 1fr;
  }

  .chart-container {
    height: 280px;
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add app/static/css/sales-report.css
git commit -m "feat: add chart container responsive CSS for sales report

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 3: Create ReportChartService with SQL Server aggregation

**Files:**
- Create: `app/services/report_chart_service.py`

- [ ] **Step 1: Write the service file**

```python
"""Chart data aggregation for sales report dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Date, cast, func, literal_column, select, text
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

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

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

    @staticmethod
    def _date_trunc(col, granularity: str):
        """Return a SQLAlchemy expression for T-SQL date truncation."""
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
        # default: day
        return cast(col, Date)

    @staticmethod
    def _format_date_label(period_value, granularity: str) -> str:
        """Format a truncated date/week/month value for chart X-axis."""
        if period_value is None:
            return ""
        if isinstance(period_value, datetime):
            dt = period_value
            if granularity == "week":
                return dt.strftime("%m/%d")
            if granularity == "month":
                return dt.strftime("%Y/%m")
            return dt.strftime("%m/%d")
        # DATE type returns a date object
        if granularity == "week":
            return period_value.strftime("%m/%d")
        if granularity == "month":
            return period_value.strftime("%Y/%m")
        return period_value.strftime("%m/%d")
```

- [ ] **Step 2: Commit**

```bash
git add app/services/report_chart_service.py
git commit -m "feat: add ReportChartService with T-SQL aggregation for trend, category, member charts

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 4: Refactor ReportService to push WHERE to SQL

**Files:**
- Modify: `app/services/report_service.py`

**Current problem:** `_list_orders()` loads all orders into memory. `_matches_sales_filters()` does Python-side filtering. This is a concurrency bottleneck.

**Solution:** Build a SQL WHERE clause helper, apply OFFSET/FETCH pagination in the query.

- [ ] **Step 0: Add the chart service import at module level**

In `report_service.py`, add alongside the existing imports (after line 22):

```python
from app.services.report_chart_service import ChartFilters, ReportChartService
```

- [ ] **Step 1: Replace `_list_orders()` and `_matches_sales_filters()`**

Read the current file first, then apply these edits.

**Edit 1** — In `_list_orders()` (line 171-184), replace the entire method body:

```python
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
```

**Edit 2** — In `sales_report()` (lines 54-119), change the order-loading call to pass filters:

Replace:
```python
orders = [
    order for order in self._list_orders() if self._matches_sales_filters(order, filters)
]
```

With:
```python
orders = self._list_orders(filters, paginate=False)
```

**Edit 3** — Remove the `_matches_sales_filters` static method (lines 244-271) — it is no longer needed. Delete it entirely.

**Edit 4** — In `sales_report()`, add chart data generation. After the summary dict and before the return statement, add:

```python
granularity = str(payload.get("granularity") or "day").strip().lower()
if granularity not in {"day", "week", "month"}:
    granularity = "day"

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
    "granularity": granularity,
}
```

Add `"chartData": chart_data` to the return dict.

**Edit 5** — In `_parse_sales_filters()`, add parsing for the new `granularity` query parameter:

Add after line 218 (the return statement):
```python
# Also extract granularity for chart, passed through to the route
```

Actually, the granularity is parsed in `sales_report()` itself (Edit 4). No change needed to `_parse_sales_filters()`.

- [ ] **Step 2: Verify the module imports are correct**

Ensure `ProductBatch` and `Product` are already imported at the top of `report_service.py` (they are: line 17-18).

- [ ] **Step 3: Commit**

```bash
git add app/services/report_service.py
git commit -m "refactor: push sales report WHERE filters to SQL, integrate chart service

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 5: Update route to pass chart_data and granularity to template

**Files:**
- Modify: `app/blueprints/reports/routes.py`

- [ ] **Step 1: Pass chart data and granularity to template context**

In `sales_report()` (lines 106-135), after the existing `payload.update(...)` block, add chart data and granularity:

```python
# Add chart data for the dashboard
# granularity is already in payload["chartData"]["granularity"] from the service
if "chartData" in payload:
    # Also expose granularity at top level for the filter form's selected state
    payload["granularity"] = payload["chartData"]["granularity"]
```

Also add `granularity` to the `_sales_filter_query` to preserve it in pagination/export URLs:

In `_sales_filter_query()` (line 41-56), add to the mappings:
```python
("granularity", "granularity"),
```

- [ ] **Step 2: Commit**

```bash
git add app/blueprints/reports/routes.py
git commit -m "feat: pass chart_data and granularity from sales report route to template

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 6: Rewrite sales report template

**Files:**
- Modify: `app/templates/reports/sales.html`

- [ ] **Step 1: Write the new template**

Rewrite the entire file:

```jinja2
{% extends "base.html" %}
{% import "shared/ui.html" as ui %}
{% from "shared/date_field.html" import date_field %}

{% block extra_head %}
<link rel="stylesheet" href="{{ url_for('static', filename='css/sales-list.css') }}">
<link rel="stylesheet" href="{{ url_for('static', filename='css/sales-report.css') }}">
{% endblock %}

{% block content %}
{% set header_actions %}
<div class="ui-actions">
  <a class="btn btn-outline-primary" href="{{ export_url }}">导出 Excel</a>
</div>
{% endset %}
{{ ui.page_header(
  "销售报表",
  "按日期、状态、员工、商品和供应商分析销售订单。",
  actions=header_actions,
  icon_name="reports"
) }}

{# ── Filter Bar ── #}
<div class="card ui-filter-card">
  <div class="card-body">
    <form class="row g-3 align-items-end" method="get" action="{{ url_for('reports.sales_report') }}">
      <div class="col-md-2 col-6">
        {{ date_field("start", "start", "开始日期", filters.start[:10].replace("-", "/") if filters.start else "", True) }}
      </div>
      <div class="col-md-2 col-6">
        {{ date_field("end", "end", "结束日期", filters.end[:10].replace("-", "/") if filters.end else "", True) }}
      </div>
      <div class="col-md-2 col-6">
        <label class="form-label" for="status">订单状态</label>
        <select class="form-select" id="status" name="status">
          <option value="">全部状态</option>
          {% for status in order_statuses %}
          <option value="{{ status.value }}" {% if filters.status == status.value %}selected{% endif %}>
            {{ status.label }}
          </option>
          {% endfor %}
        </select>
      </div>
      <div class="col-md-2 col-6">
        <label class="form-label" for="staff_id">员工号</label>
        {{ ui.search_input(id="staff_id", name="staff_id", value=filters.staffId or '', size="sm") }}
      </div>
      <div class="col-md-2 col-6">
        <label class="form-label" for="batch_id">批次号</label>
        {{ ui.search_input(id="batch_id", name="batch_id", value=filters.batchId or '', size="sm") }}
      </div>
      <div class="col-md-2 col-6">
        <label class="form-label" for="product_id">商品</label>
        <select class="form-select" id="product_id" name="product_id">
          <option value="">全部商品</option>
          {% for product in products %}
          <option value="{{ product.product_id }}" {% if filters.productId == product.product_id %}selected{% endif %}>
            {{ product.product_id }} - {{ product.product_name }}
          </option>
          {% endfor %}
        </select>
      </div>
      <div class="col-md-3 col-6">
        <label class="form-label" for="supplier_id">供应商</label>
        <select class="form-select" id="supplier_id" name="supplier_id">
          <option value="">全部供应商</option>
          {% for supplier in suppliers %}
          <option value="{{ supplier.supplier_id }}" {% if filters.supplierId == supplier.supplier_id %}selected{% endif %}>
            {{ supplier.supplier_id }} - {{ supplier.company_name }}
          </option>
          {% endfor %}
        </select>
      </div>
      <div class="col-md-2 col-4">
        <label class="form-label" for="granularity">趋势粒度</label>
        <select class="form-select granularity-select" id="granularity" name="granularity">
          <option value="day" {% if granularity == "day" %}selected{% endif %}>按天</option>
          <option value="week" {% if granularity == "week" %}selected{% endif %}>按周</option>
          <option value="month" {% if granularity == "month" %}selected{% endif %}>按月</option>
        </select>
      </div>
      <div class="col-md-3 col-8">
        {{ ui.filter_actions("查询", url_for('reports.sales_report')) }}
      </div>
    </form>
  </div>
</div>

{# ── Summary Cards ── #}
<div class="card ui-data-card mb-4">
  <div class="card-body">
    <div class="ui-summary-grid">
      <div>
        <div class="text-muted small">订单数</div>
        <div class="fw-semibold">{{ summary.orderCount }}</div>
      </div>
      <div>
        <div class="text-muted small">计入口径订单</div>
        <div class="fw-semibold">{{ summary.countedOrders }}</div>
      </div>
      <div>
        <div class="text-muted small">销售总额</div>
        <div class="fw-semibold">{{ summary.grossSales }}</div>
      </div>
      <div>
        <div class="text-muted small">实收净额</div>
        <div class="fw-semibold">{{ summary.netSales }}</div>
      </div>
    </div>
  </div>
</div>

{# ── Charts ── #}
<div class="charts-section mb-4">

  {# Trend Chart — full width #}
  <div class="card chart-card">
    <div class="card-header">
      <span class="chart-title">销售额趋势</span>
      <button class="btn btn-sm btn-outline-secondary chart-download-btn"
              onclick="downloadChart('trend-chart', '销售额趋势')">↓PNG</button>
    </div>
    <div class="card-body">
      <div class="chart-container">
        <canvas id="trend-chart"></canvas>
      </div>
    </div>
  </div>

  {# Category Pie + Bar — two column #}
  <div class="charts-row">
    <div class="card chart-card">
      <div class="card-header">
        <span class="chart-title">品类销售占比</span>
        <button class="btn btn-sm btn-outline-secondary chart-download-btn"
                onclick="downloadChart('category-pie-chart', '品类销售占比')">↓PNG</button>
      </div>
      <div class="card-body">
        <div class="chart-container">
          <canvas id="category-pie-chart"></canvas>
        </div>
      </div>
    </div>
    <div class="card chart-card">
      <div class="card-header">
        <span class="chart-title">品类销售额排行</span>
        <button class="btn btn-sm btn-outline-secondary chart-download-btn"
                onclick="downloadChart('category-bar-chart', '品类销售额排行')">↓PNG</button>
      </div>
      <div class="card-body">
        <div class="chart-container">
          <canvas id="category-bar-chart"></canvas>
        </div>
      </div>
    </div>
  </div>

  {# Member Ratio + Reserved — two column #}
  <div class="charts-row">
    <div class="card chart-card">
      <div class="card-header">
        <span class="chart-title">会员/散客比率</span>
        <button class="btn btn-sm btn-outline-secondary chart-download-btn"
                onclick="downloadChart('member-ratio-chart', '会员散客比率')">↓PNG</button>
      </div>
      <div class="card-body">
        <div class="chart-container">
          <canvas id="member-ratio-chart"></canvas>
        </div>
      </div>
    </div>
    <div class="card chart-card">
      <div class="card-header">
        <span class="chart-title">预留扩展</span>
      </div>
      <div class="card-body">
        <div class="chart-container d-flex align-items-center justify-content-center text-muted">
          <span class="small">更多图表即将推出</span>
        </div>
      </div>
    </div>
  </div>
</div>

{# ── Detail Table ── #}
<div class="card ui-data-card">
  <div class="table-responsive">
    <table class="table table-striped ui-table align-middle mb-0">
      <thead>
        <tr>
          <th>订单号</th>
          <th>时间</th>
          <th>员工</th>
          <th>状态</th>
          <th>原始金额</th>
          <th>实收金额</th>
        </tr>
      </thead>
      <tbody>
        {% for order in orders %}
        <tr>
          <td>{{ order.orderId }}</td>
          <td>{{ order.transactionTime }}</td>
          <td>{{ order.staffName }}</td>
          <td>
            {% set s = order.orderStatus %}
            <span class="badge text-bg-{% if s == OrderStatus.COMPLETED %}success{% elif s == OrderStatus.PENDING_VOID %}warning{% elif s == OrderStatus.VOIDED %}secondary{% else %}danger{% endif %}">
              {{ s.label }}
            </span>
          </td>
          <td>{{ order.totalAmount }}</td>
          <td>{{ order.actualAmount }}</td>
        </tr>
        {% else %}
        {{ ui.empty_state("没有符合当前筛选条件的报表数据。", colspan=6) }}
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>

{{ ui.pagination(
  previous_url,
  next_url,
  hasPrevious,
  hasNext,
  "第 " ~ filters.page ~ " / " ~ totalPages ~ " 页，共 " ~ total ~ " 条订单"
) }}
{% endblock %}

{% block extra_scripts %}
{# Chart data as JSON — XSS-safe: tojson escapes < > & as Unicode escapes #}
<script type="application/json" id="chart-data">{{ chartData | tojson }}</script>
<script src="{{ url_for('static', filename='vendor/chart.umd.min.js') }}"></script>
<script src="{{ url_for('static', filename='js/sales-date-field.js') }}"></script>
<script src="{{ url_for('static', filename='js/sales-report-charts.js') }}"></script>
{% endblock %}
```

- [ ] **Step 2: Verify the template references match the data keys**

Check: `chartData` key in Python → `chart_data` → accessed as `chartData` in template context (Flask auto-converts `chart_data` to `chartData` in Jinja2).

Wait — actually, Flask passes Python dicts to templates as-is. If the key in the dict is `chartData` (camelCase), the template accesses it as `chartData`. Let me verify what key we used in Task 4...

In Task 4 Edit 4, I add `"chartData": chart_data` to the return dict. So the template accesses `chartData`. That's correct.

Also, `granularity` is passed at top level (from Task 5). Good.

- [ ] **Step 3: Commit**

```bash
git add app/templates/reports/sales.html
git commit -m "feat: rewrite sales report template with chart dashboard layout

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 7: Create chart JavaScript

**Files:**
- Create: `app/static/js/sales-report-charts.js`

- [ ] **Step 1: Write the chart JS file**

```javascript
(function () {
  'use strict';

  // ---- Read chart data from SSR-embedded JSON ---------------------------------
  var dataEl = document.getElementById('chart-data');
  if (!dataEl) return;
  var chartData;
  try {
    chartData = JSON.parse(dataEl.textContent);
  } catch (_) {
    return;
  }

  var isMobile = window.matchMedia('(max-width: 767.98px)').matches;

  // ---- Shared Chart.js defaults -------------------------------------------------
  Chart.defaults.font.family = 'inherit';
  Chart.defaults.font.size = isMobile ? 11 : 12;
  Chart.defaults.color = '#6c757d';

  function money(v) {
    return '¥' + Number(v).toLocaleString('zh-CN', { minimumFractionDigits: 2 });
  }

  function shortMoney(v) {
    var n = Number(v);
    if (Math.abs(n) >= 10000) return '¥' + (n / 10000).toFixed(1) + '万';
    return '¥' + n.toLocaleString('zh-CN', { minimumFractionDigits: 0 });
  }

  // ---- 1. Trend Line Chart ------------------------------------------------------
  (function () {
    var ctx = document.getElementById('trend-chart');
    if (!ctx) return;
    var trend = chartData.trend || [];
    new Chart(ctx, {
      type: 'line',
      data: {
        labels: trend.map(function (d) { return d.date; }),
        datasets: [
          {
            label: '销售总额',
            data: trend.map(function (d) { return Number(d.grossSales); }),
            borderColor: '#0d6efd',
            backgroundColor: 'rgba(13, 110, 253, 0.08)',
            fill: true,
            tension: 0.3,
            pointRadius: isMobile ? 1 : 3,
            pointHoverRadius: 5,
          },
          {
            label: '实收净额',
            data: trend.map(function (d) { return Number(d.netSales); }),
            borderColor: '#198754',
            backgroundColor: 'rgba(25, 135, 84, 0.06)',
            fill: true,
            tension: 0.3,
            pointRadius: isMobile ? 1 : 3,
            pointHoverRadius: 5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { intersect: false, mode: 'index' },
        plugins: {
          legend: {
            display: !isMobile,
            position: 'top',
          },
          tooltip: {
            callbacks: {
              label: function (ctx) { return ctx.dataset.label + ': ' + money(ctx.raw); },
            },
          },
        },
        scales: {
          x: { grid: { display: false } },
          y: {
            ticks: { callback: shortMoney },
            beginAtZero: true,
          },
        },
      },
    });
  })();

  // ---- 2. Category Doughnut Chart -----------------------------------------------
  (function () {
    var ctx = document.getElementById('category-pie-chart');
    if (!ctx) return;
    var category = chartData.category || [];
    var colors = ['#0d6efd', '#198754', '#ffc107', '#dc3545', '#6f42c1',
                   '#20c997', '#fd7e14', '#0dcaf0', '#d63384', '#adb5bd'];
    new Chart(ctx, {
      type: 'doughnut',
      data: {
        labels: category.map(function (d) { return d.category; }),
        datasets: [{
          data: category.map(function (d) { return Number(d.actualAmount); }),
          backgroundColor: colors.slice(0, category.length),
          borderWidth: 1,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            display: !isMobile,
            position: isMobile ? 'bottom' : 'right',
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var item = category[ctx.dataIndex];
                return item.category + ': ' + money(ctx.raw) + ' (' + item.ratio + '%)';
              },
            },
          },
        },
      },
    });
  })();

  // ---- 3. Category Horizontal Bar Chart -----------------------------------------
  (function () {
    var ctx = document.getElementById('category-bar-chart');
    if (!ctx) return;
    var category = chartData.category || [];
    new Chart(ctx, {
      type: 'bar',
      data: {
        labels: category.map(function (d) { return d.category; }),
        datasets: [{
          label: '实收金额',
          data: category.map(function (d) { return Number(d.actualAmount); }),
          backgroundColor: 'rgba(13, 110, 253, 0.75)',
          borderColor: '#0d6efd',
          borderWidth: 1,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: 'y',
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: { label: function (ctx) { return money(ctx.raw); } },
          },
        },
        scales: {
          x: {
            ticks: { callback: shortMoney },
            beginAtZero: true,
          },
          y: {
            grid: { display: false },
          },
        },
      },
    });
  })();

  // ---- 4. Member / Non-Member Doughnut ------------------------------------------
  (function () {
    var ctx = document.getElementById('member-ratio-chart');
    if (!ctx) return;
    var ratio = chartData.memberRatio || {};
    var memberVal = Number(ratio.member) || 0;
    var nonMemberVal = Number(ratio.nonMember) || 0;
    new Chart(ctx, {
      type: 'doughnut',
      data: {
        labels: ['会员', '散客'],
        datasets: [{
          data: [memberVal, nonMemberVal],
          backgroundColor: ['#198754', '#adb5bd'],
          borderWidth: 1,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            display: !isMobile,
            position: isMobile ? 'bottom' : 'right',
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var total = memberVal + nonMemberVal;
                var pct = total ? ((Number(ctx.raw) / total) * 100).toFixed(1) : '0.0';
                return ctx.label + ': ' + money(ctx.raw) + ' (' + pct + '%)';
              },
            },
          },
        },
      },
    });
  })();

  // ---- PNG Download Helper -------------------------------------------------------
  window.downloadChart = function (canvasId, filename) {
    var canvas = document.getElementById(canvasId);
    if (!canvas) return;
    var link = document.createElement('a');
    link.download = filename + '.png';
    link.href = canvas.toDataURL('image/png');
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };
})();
```

- [ ] **Step 2: Commit**

```bash
git add app/static/js/sales-report-charts.js
git commit -m "feat: add Chart.js chart rendering and PNG export for sales report

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 8: Update contract tests

**Files:**
- Modify: `tests/contract/test_reporting_system_contract.py`

- [ ] **Step 1: Add assertions for chart data embedding**

In `test_sales_report_page_exposes_query_and_downloads_without_server_export_dir` (line 576), after the existing assertions, add:

```python
# Chart data is embedded as JSON in the page
assert 'id="chart-data"' in html
assert 'type="application/json"' in html
assert '"trend"' in html
assert '"category"' in html
assert '"memberRatio"' in html
assert '"granularity"' in html
# Granularity selector is present
assert 'id="granularity"' in html
assert 'name="granularity"' in html
assert "按天" in html
assert "按周" in html
assert "按月" in html
# Chart canvases are present
assert 'id="trend-chart"' in html
assert 'id="category-pie-chart"' in html
assert 'id="category-bar-chart"' in html
assert 'id="member-ratio-chart"' in html
# Chart.js script is loaded
assert 'chart.umd.min.js' in html
assert 'sales-report-charts.js' in html

# JSON parse the chart data and verify structure
import re
match = re.search(
    r'<script type="application/json" id="chart-data">(.+?)</script>',
    html,
    re.DOTALL,
)
assert match is not None, "chart-data JSON block missing"
import json
parsed = json.loads(match.group(1))
assert "trend" in parsed
assert "category" in parsed
assert "memberRatio" in parsed
assert "granularity" in parsed
assert isinstance(parsed["trend"], list)
assert isinstance(parsed["category"], list)
assert isinstance(parsed["memberRatio"], dict)
# Verify category aggregation has required keys
if parsed["category"]:
    cat_item = parsed["category"][0]
    assert "category" in cat_item
    assert "actualAmount" in cat_item
    assert "ratio" in cat_item
# Verify member ratio has both keys
assert "member" in parsed["memberRatio"]
assert "nonMember" in parsed["memberRatio"]
```

- [ ] **Step 2: Run existing contract tests to verify no regressions**

```bash
pytest tests/contract/test_reporting_system_contract.py -v -k "sales"
```

Expected: All sales-related tests pass (the new assertions pass for the sales report page test).

- [ ] **Step 3: Commit**

```bash
git add tests/contract/test_reporting_system_contract.py
git commit -m "test: add chart data embedding assertions to sales report contract test

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 9: Visual verification

- [ ] **Step 1: Start the app server**

```bash
python run.py
```

- [ ] **Step 2: Manual verification checklist**

1. Login as admin or finance. Navigate to 财务分析 → 销售报表.
2. **Desktop (>=768px)**:
   - 4 summary cards in a row
   - Trend chart full width
   - Category pie + bar side by side
   - Member ratio + reserved placeholder side by side
   - Detail table below with pagination
3. **Mobile (<768px, use browser DevTools)**:
   - All chart rows stack to single column
   - Chart height reduced to 280px
   - Detail table scrolls horizontally
   - No horizontal page overflow
4. **Trend granularity**: Change dropdown to "按周" / "按月" → form submits → X-axis labels change
5. **Filters**: Change date range → charts + table update in sync
6. **PNG download**: Click each `↓PNG` button → browser downloads `.png` file
7. **Excel export**: Click "导出 Excel" → downloads `.xlsx` with correct data
8. **Empty state**: Set filters that match no orders → charts should show zero/empty data gracefully, table shows empty state

- [ ] **Step 3: Fix any visual issues found, then commit**

```bash
git add -A
git commit -m "fix: polish sales report chart dashboard visual details

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 10: Run full regression suite

- [ ] **Step 1: Run all contract tests**

```bash
pytest tests/contract/test_reporting_system_contract.py -v
```

Expected: All tests pass.

- [ ] **Step 2: Run all integration tests**

```bash
pytest tests/integration/test_reporting_system_flow.py -v
```

Expected: All tests pass.

- [ ] **Step 3: Run the full test suite**

```bash
pytest tests/ -v
```

Expected: No regressions.

- [ ] **Step 4: Final commit if any test fixes were needed**

```bash
git add -A
git commit -m "test: fix regression tests for sales report chart dashboard

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```
