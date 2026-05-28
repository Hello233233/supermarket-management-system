# Sales Report Chart Dashboard — Design Spec

**Date**: 2026-05-26
**Status**: Approved
**Branch**: `001-supermarket-system`

## Context

The `/reports/sales` page currently displays a filterable order list with 4 summary cards and an Excel export button. It is nearly identical to `/sales` in structure — both are paginated order lists — but lacks order detail drill-down. More importantly, it fails to deliver on the "report" promise: there are no trends, no category breakdowns, no member-vs-walk-in ratios. Finance users who need to understand "how milk sales changed month-over-month" or "what percentage of revenue comes from members" cannot do so without exporting to Excel and building their own pivot tables.

This change upgrades the sales report from a filtered table into an analytical dashboard with interactive charts, while keeping the existing detail table and Excel export. Chart data is computed via SQL aggregation (GROUP BY) rather than the current `_list_orders()` in-memory approach, improving both analytical capability and concurrent performance.

**Constraints**:
- No SQL schema changes. All aggregation is read-model over existing tables.
- Chinese (zh-CN) only. No i18n, no locale negotiation, no translation infrastructure.

**Environment**: The app runs on a LAN (local network, not public internet). All static assets (Chart.js, CSS, JS) must be served locally — no CDN dependencies. The database is SQL Server; all date truncation and aggregation must use T-SQL functions via SQLAlchemy's `func`.

## Page Layout

```
┌──────────────────────────────────────────────────┐
│  销售报表                      [导出 Excel]       │
│  按日期、状态、员工、商品和供应商分析销售订单。      │
├──────────────────────────────────────────────────┤
│  筛选栏                                            │
│  [开始] [结束] [状态▾] [员工] [商品▾] [供应商▾]   │
│  [趋势粒度: 按天▾]              [筛选]            │
├──────────────────────────────────────────────────┤
│  ▢ 订单数  ▢ 有效订单  ▢ 销售总额  ▢ 实收净额       │
├──────────────────────────────────────────────────┤
│  📈 销售额趋势 (折线图)                    [↓PNG] │
│  全宽                                              │
├──────────────────────┬───────────────────────────┤
│  🍩 品类销售占比      │  📊 品类销售额排行          │
│  (环形图)     [↓PNG] │  (横向柱状图)      [↓PNG] │
├──────────────────────┼───────────────────────────┤
│  👤 会员/散客比率      │  (预留)                   │
│  (环形图)     [↓PNG] │                           │
├──────────────────────┴───────────────────────────┤
│  📋 订单明细 (现有表格 + 分页)                      │
└──────────────────────────────────────────────────┘
```

**Responsive**: Desktop (>=768px) double-column for pie+bar pair and member row. Mobile (<768px) everything stacks single-column. Detail table uses `overflow-x:auto`.

## Charts

### Data Scope

All four charts aggregate **counted orders only** — orders where `order_status != VOIDED` (i.e., `SalesQueryService.counts_toward_sales() == True`). Voided orders represent business-reversed transactions and would distort analytical trends. The four summary cards above the charts continue to show both "all orders" (`orderCount`, `grossSales`) and "counted orders" (`countedOrders`, `netSales`) so users can contrast the two perspectives; the charts always reflect the counted subset.

### Chart Specs

| # | Chart | Type | Data | X/Y |
|---|-------|------|------|-----|
| 1 | 销售额趋势 | Line | SUM(total_amount), SUM(actual_amount) grouped by date | X=date, Y=amount (¥), dual series |
| 2 | 品类销售占比 | Doughnut | SUM(actual_amount) grouped by Product.Category | ratio per category |
| 3 | 品类销售额排行 | Horizontal Bar | Top N categories by SUM(actual_amount) | Y=category, X=amount (¥) |
| 4 | 会员/散客比率 | Doughnut | SUM(actual_amount) split by member_id IS NULL | member vs non-member |

Trend granularity (daily/weekly/monthly) is a filter dropdown; changing it submits the form and re-renders the page.

Each chart has a `↓PNG` button using `canvas.toDataURL('image/png')` for client-side download. No backend involvement.

## Frontend

- **Chart.js 4.x** served as local static file: `app/static/vendor/chart.umd.min.js` (~200KB). Template references via `url_for('static', filename='vendor/chart.umd.min.js')`. No CDN dependency — the app runs on LAN and may not have internet access.
- New JS: `app/static/js/sales-report-charts.js` — init, responsive resize, PNG export
- New CSS: `app/static/css/sales-report.css` — chart container sizing, mobile breakpoints
- Chart data embedded as `<script type="application/json">` block in the template (no separate AJAX requests)
- **XSS prevention**: Template uses `{{ chart_data | tojson }}` (Flask's `tojson` filter escapes `<`, `>`, `&` as Unicode escapes — `<`, `>`, `&` — preventing `</script>` injection). JS reads via `JSON.parse(element.textContent)`. Product names, categories, and staff names in chart labels are rendered by Chart.js onto `<canvas>`, not injected as HTML. The detail table below charts uses Jinja2 auto-escaping (Bootstrap 5 template), no `| safe` on user data.
- `responsive: true`, `maintainAspectRatio: false`, container heights: 350px desktop / 280px mobile

## Backend

### New: `app/services/report_chart_service.py`

```python
class ReportChartService:
    def __init__(self, session): ...
    def trend_data(filters, granularity) -> list[dict]: ...
    def category_data(filters) -> list[dict]: ...
    def member_ratio(filters) -> dict: ...
```

All methods apply filters as SQL WHERE clauses and use GROUP BY aggregation. No in-memory filtering.

#### SQL Server Date Truncation

The trend chart requires truncating `TransactionTime` (DATETIME2) to daily/weekly/monthly boundaries. These are T-SQL-specific and constructed via SQLAlchemy `func` + `literal_column`:

| Granularity | T-SQL Expression | SQLAlchemy Pattern |
|---|---|---|
| `day` | `CAST(TransactionTime AS DATE)` | `cast(Order.transaction_time, Date)` |
| `week` | `DATEADD(DAY, 1 - DATEPART(WEEKDAY, TransactionTime), CAST(TransactionTime AS DATE))` | `func.dateadd(literal_column("DAY"), 1 - func.datepart(literal_column("WEEKDAY"), Order.transaction_time), cast(Order.transaction_time, Date))` |
| `month` | `DATEFROMPARTS(YEAR(TransactionTime), MONTH(TransactionTime), 1)` | `func.datefromparts(extract("year", Order.transaction_time), extract("month", Order.transaction_time), 1)` |

The truncated value is used as the GROUP BY key and returned as the chart's X-axis label. Week start day follows SQL Server's `@@DATEFIRST` setting (default Sunday).

No raw SQL strings — all expressions built with SQLAlchemy's `func` and `cast` for type safety and dialect portability.

### Refactor: `app/services/report_service.py`

- `_list_orders()`: push WHERE conditions (status, staff, date range, product, supplier, batch) to SQL. Use OFFSET/FETCH pagination instead of loading all orders into memory.
- `sales_report()`: call `ReportChartService` alongside existing logic, include `chart_data` in return dict.

### Route: `app/blueprints/reports/routes.py`

- `sales_report()`: pass `chart_data` to template; no new route endpoints.

### No new API endpoints

Chart data travels in the initial page render, not via separate JSON API calls. Matches the existing SSR pattern and avoids additional DB connections per chart.

## Data Flow

```
Browser                    Flask                          SQL Server
  │                          │                                │
  │── GET /reports/sales ──→│                                │
  │   ?start=&end=&status=  │── ReportChartService            │
  │   &granularity=week     │   .trend_data() ──────────────→│ GROUP BY date
  │                          │   .category_data() ───────────→│ GROUP BY category
  │                          │   .member_ratio() ────────────→│ GROUP BY member_id
  │                          │   ReportService.sales_report()→│ paginated WHERE
  │                          │←── chart_data + orders + cards─│
  │←── full HTML page ──────│                                │
  │                          │                                │
  │  Chart.js reads #chart-data JSON block, renders charts    │
```

## Concurrency

- Aggregation queries push computation to SQL Server; single scan per query, filtered by indexed columns (`TransactionTime`, `OrderStatus`, `StaffID`)
- No full-table load into Python memory — eliminates current bottleneck
- Chart data embedded in SSR response means 1 HTTP request per page view (same as before)
- Excel export already calls `sales_report(paginate=False)` — benefit from the WHERE pushdown

## Verification

### Visual
1. Desktop 1920×1080: cards in row, charts double-column, full-width trend, detail table paginated
2. Mobile 375×812: all sections stacked, table scrolls horizontally, chart height 280px, no overflow
3. Each `↓PNG` button downloads matching chart image
4. Trend granularity dropdown triggers form submit → page refresh → X-axis labels change
5. Filter changes → charts and table update in sync

### Data Consistency
6. Summary card "销售总额" = sum of all rows in Excel export
7. Category doughnut slices sum = summary card "实收净额"
8. Member + non-member doughnut slices sum = summary card "实收净额"
9. Sum of all trend data points = summary card "销售总额"

### Regression
10. Excel export unchanged
11. Inventory report (`/reports/inventory`) unchanged
12. Sales order page (`/sales`) unchanged
13. Existing contract tests pass: `tests/contract/test_reporting_system_contract.py`

### Performance
14. EXPLAIN confirms WHERE + GROUP BY hit indexes; no full table scan
15. Aggregation queries complete < 500ms on 10K+ orders

## Files Changed

| File | Action |
|------|--------|
| `app/static/vendor/chart.umd.min.js` | **New** — Chart.js 4.x static asset (no CDN) |
| `app/services/report_chart_service.py` | **New** — chart aggregation queries with T-SQL date truncation |
| `app/services/report_service.py` | **Refactor** — push WHERE to SQL, integrate chart service |
| `app/blueprints/reports/routes.py` | **Modify** — pass chart_data to template |
| `app/templates/reports/sales.html` | **Rewrite** — chart sections + Chart.js + responsive grid |
| `app/static/js/sales-report-charts.js` | **New** — chart init, resize, PNG export |
| `app/static/css/sales-report.css` | **New** — chart container styles, mobile breakpoints |
