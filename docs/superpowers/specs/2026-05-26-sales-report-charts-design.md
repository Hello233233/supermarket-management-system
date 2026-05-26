# Sales Report Chart Dashboard — Design Spec

**Date**: 2026-05-26
**Status**: Approved
**Branch**: `001-supermarket-system`

## Context

The `/reports/sales` page currently displays a filterable order list with 4 summary cards and an Excel export button. It is nearly identical to `/sales` in structure — both are paginated order lists — but lacks order detail drill-down. More importantly, it fails to deliver on the "report" promise: there are no trends, no category breakdowns, no member-vs-walk-in ratios. Finance users who need to understand "how milk sales changed month-over-month" or "what percentage of revenue comes from members" cannot do so without exporting to Excel and building their own pivot tables.

This change upgrades the sales report from a filtered table into an analytical dashboard with interactive charts, while keeping the existing detail table and Excel export. Chart data is computed via SQL aggregation (GROUP BY) rather than the current `_list_orders()` in-memory approach, improving both analytical capability and concurrent performance.

**Constraint**: No SQL schema changes. All aggregation is read-model over existing tables.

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

| # | Chart | Type | Data | X/Y |
|---|-------|------|------|-----|
| 1 | 销售额趋势 | Line | SUM(total_amount), SUM(actual_amount) grouped by date | X=date, Y=amount (¥), dual series |
| 2 | 品类销售占比 | Doughnut | SUM(actual_amount) grouped by Product.Category | ratio per category |
| 3 | 品类销售额排行 | Horizontal Bar | Top N categories by SUM(actual_amount) | Y=category, X=amount (¥) |
| 4 | 会员/散客比率 | Doughnut | SUM(actual_amount) split by member_id IS NULL | member vs non-member |

Trend granularity (daily/weekly/monthly) is a filter dropdown; changing it submits the form and re-renders the page.

Each chart has a `↓PNG` button using `canvas.toDataURL('image/png')` for client-side download. No backend involvement.

## Frontend

- **Chart.js 4.x** via CDN: `https://cdn.jsdelivr.net/npm/chart.js@4.4/dist/chart.umd.min.js`
- New JS: `app/static/js/sales-report-charts.js` — init, responsive resize, PNG export
- New CSS: `app/static/css/sales-report.css` — chart container sizing, mobile breakpoints
- Chart data embedded as `<script type="application/json">` block in the template (no separate AJAX requests)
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
| `app/services/report_chart_service.py` | **New** — chart aggregation queries |
| `app/services/report_service.py` | **Refactor** — push WHERE to SQL, integrate chart service |
| `app/blueprints/reports/routes.py` | **Modify** — pass chart_data to template |
| `app/templates/reports/sales.html` | **Rewrite** — chart sections + Chart.js + responsive grid |
| `app/static/js/sales-report-charts.js` | **New** — chart init, resize, PNG export |
| `app/static/css/sales-report.css` | **New** — chart container styles, mobile breakpoints |
