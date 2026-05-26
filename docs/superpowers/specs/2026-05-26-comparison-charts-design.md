# Sales Report Comparison Charts & UI Restructure — Design Spec

**Date**: 2026-05-26
**Status**: Approved
**Branch**: `001-supermarket-system`

## Context

The sales report dashboard currently has fixed-purpose charts with a shared "图表设置" bar. Users want two kinds of enhancements:

1. **Multi-series comparison**: Select N products or batches and compare their sales trends on one chart (e.g., 伊利牛奶 vs 蒙牛牛奶, or last week's ¥3.40 达利园面包 vs this week's ¥3.60 batch).
2. **Better control placement**: Chart-specific settings (granularity, top-N, metrics) should live inside their respective chart cards behind a ⚙️ gear button, not in a shared settings bar.

**Constraints**: No SQL schema changes. Chinese (zh-CN) only. LAN — no CDN. SQL Server via SQLAlchemy.

## Design Philosophy

**Charts organized by function, not by type.** Each chart serves a specific analytical purpose with purpose-specific controls. The comparison chart is a distinct analytical tool, not a mode of the trend chart.

## Layout Restructure

Remove the shared "图表设置" bar. Each chart card gets a ⚙️ gear button in its header that toggles a Bootstrap collapse panel with chart-specific controls.

```
┌──────────────────────────────────────────────────┐
│  Filter bar (unchanged — tied to detail table)    │
├──────────────────────────────────────────────────┤
│  4 summary cards (unchanged)                      │
├──────────────────────────────────────────────────┤
│  📈 销售额趋势      [👁️] [⚙️] [↓PNG]               │
│  ⚙️: granularity (day/week/month/year)            │
│      metrics: ☑gross ☑net                        │
│  👁️: toggle chart visibility                      │
├──────────────────────────────────────────────────┤
│  📊 对比分析         [👁️] [⚙️] [↓PNG]               │  ← NEW
│  ⚙️: search input + tag selector                  │
│      metrics: ☑net ☑gross ☑count                 │
│      granularity                                  │
├──────────────────────┬───────────────────────────┤
│  🍩 品类占比  [👁️][⚙️][↓]│  📊 品类排行  [👁️][⚙️][↓]  │
│  ⚙️: ratio/amount    │  ⚙️: top-N, sort-by       │
│  + top-N             │                            │
├──────────────────────┴───────────────────────────┤
│  👤 会员等级分布    [👁️] [⚙️] [↓PNG]               │
│  ⚙️: all-members / by-level                      │
├──────────────────────────────────────────────────┤
│  Detail table (unchanged)                         │
└──────────────────────────────────────────────────┘
```

## ⚙️ Settings Panel Spec

Each chart card has a `<button class="chart-settings-btn" data-bs-toggle="collapse" data-bs-target="#xxx-settings">⚙️</button>`. The collapse panel sits between header and canvas, styled as `bg-light border-bottom` compact row.

| Chart | ⚙️ Controls | Behavior |
|-------|-------------|----------|
| 销售额趋势 | Granularity dropdown (day/week/month/year), ☑gross ☑net checkboxes | Initial render from SSR-embedded data. Granularity change → AJAX `GET /reports/sales/trend`. Metric toggle → client-side series show/hide. |
| 对比分析 | Search input (`/api/products/search`, `/api/batches/search`), tag list, ☑net ☑gross ☑count, granularity dropdown | Tag add/remove or granularity change → AJAX `GET /reports/sales/compare`. Metric toggle → client-side show/hide series from cached data. |
| 品类销售占比 | Toggle: 看比率 / 看金额. Top-N input (group rest as "其他") | Client-side re-render (all category data already embedded) |
| 品类销售额排行 | Top-N input, sort-by: 实收金额 / 订单数 | Client-side re-render (data already has both fields) |
| 会员等级分布 | Toggle: 仅看全部会员 / 看每个等级 | Client-side aggregate or expand |

### Visibility Toggle

Each chart header has a 👁️ button left of ⚙️. Click toggles the chart canvas visibility (collapse/expand the card body). State persisted in sessionStorage keyed by chart ID. Default: all visible.

## Trend Chart Data Layer

### New Endpoint

```
GET /reports/sales/trend
```

Returns the same `[{date, grossSales, netSales}, ...]` as the SSR-embedded `chartData.trend`, but at a user-requested granularity. Used when the user changes granularity in the trend chart's ⚙️ panel.

**Query params:** `granularity` (day/week/month/year) + existing filter params (`start`, `end`, `status`, etc.).

**Implementation:** Reuses `ReportChartService.trend_data()` exactly — the same method that produces SSR-embedded trend data on initial page load.

### SSR Embedding

Initial page load still embeds trend data at the default granularity (from URL param) for fast first render. The endpoint above is only called on granularity changes.

## Comparison Chart Data Layer

### New Endpoint

```
GET /reports/sales/compare
```

**Query params:**

| Param | Type | Description |
|-------|------|-------------|
| `items` | repeated string | `p:PRODUCT_ID` or `b:BATCH_ID` |
| `granularity` | string | day / week / month / year |
| `start` / `end` / `status` / ... | — | Reuse existing filter params |

**Response:**

```json
{
  "series": [
    {
      "label": "伊利纯牛奶",
      "type": "product",
      "id": "PRD-MILK-YL",
      "data": [
        {"date": "05/01", "grossSales": "1500.00", "netSales": "1420.00", "orderCount": 12}
      ]
    }
  ]
}
```

### Backend Implementation

`ReportChartService.compare_trend_data(filters, items, granularity)`:

- Each item queries independently: one aggregation per item (product or batch filter + shared date/status filters)
- N queries for N items (expected 2–5 items; N small queries better than one complex UNION)
- Product filter: `Order.order_details.any(ProductBatch.product_id == x)`
- Batch filter: `Order.order_details.any(OrderDetail.batch_id == x)`
- T-SQL date truncation reuses existing `_date_trunc()`
- Returns list of `{label, type, id, data: [{date, grossSales, netSales, orderCount}]}`

### Frontend Data Loading

- Comparison data loaded via AJAX (not SSR-embedded) because items are user-selected dynamically
- Initial state: empty chart with prompt "请搜索并选择商品或批次进行对比"
- Tag changes → AJAX → `renderCompareChart(data, options)`
- Metric/granularity changes → re-render from cached data (no re-fetch)
- `renderCompareChart()`: destroy existing chart, create new multi-series line chart. Color palette cycles for N items, line style (solid/dashed/dotted) differentiates metrics within same item

## PNG Download

Uses `canvas.toDataURL('image/png')` — purely client-side, captures whatever is currently rendered on the canvas including comparison series and legend. No backend changes needed.

## Frontend Architecture

### JS Refactor

Current `sales-report-charts.js` creates all charts once in an IIFE. Refactor to:

```javascript
// Exposed render functions
window.SalesReportCharts = {
  renderTrend: function(data, options) { ... },       // destroy + recreate trend chart
  renderCompare: function(data, options) { ... },     // destroy + recreate comparison chart
  renderCategoryPie: function(data, options) { ... },
  renderCategoryBar: function(data, options) { ... },
  renderMemberLevel: function(data, options) { ... },
  downloadChart: function(canvasId, filename) { ... },
};
```

- Each render function stores the chart instance on a module-level `var charts = {}` dict
- ⚙️ panel change handlers call the appropriate render function
- Comparison tag changes trigger `fetch('/reports/sales/compare?...')` then `renderCompare()`

### sessionStorage

- Each chart's settings stored under `sales-report-settings:{chartId}`
- Comparison tags stored under `sales-report-compare-items`
- On page load, restore settings and trigger initial renders

## Chart-Specific Data Changes

### Trend chart: needs `grossSales` + `netSales` per data point (already has both)

### Category data: needs `orderCount` alongside `actualAmount` for sort-by-order-count

Add `func.count(Order.order_id).label("orderCount")` to the existing `category_data()` query.

### Member level data: no backend changes needed — "仅看全部会员" aggregates all levels client-side

## Concurrency

- Comparison endpoint runs N independent aggregation queries. Each is a filtered GROUP BY with shared date/status WHERE clauses. No full-table scan.
- All queries hit existing indexes (TransactionTime, OrderStatus, StaffID, BatchID).
- N is user-selected and naturally bounded (realistic: 2–5 items).

## Verification

### Comparison Feature
1. Search "牛奶" → dropdown shows matching products and batches
2. Click candidate → tag added, chart auto-loads comparison data via AJAX
3. Select 2 products + 1 batch → chart shows 3×3 = 9 lines (or fewer if metrics deselected)
4. Toggle metrics → lines appear/disappear without re-fetch
5. Change granularity → AJAX re-fetch → X-axis labels update
6. ↓PNG captures current visible series
7. Reload page → comparison tags restored from sessionStorage
8. Empty state: "请搜索并选择商品或批次进行对比" prompt

### ⚙️ Panel
9. Each chart's ⚙️ button toggles independent collapse panel
10. Trend: granularity → AJAX fetch → line re-render with new data. Uncheck ☑gross → only net line.
11. Category pie: toggle "看金额" → values change from % to ¥
12. Category bar: adjust top-N → bar count changes; sort-by → reorder
13. Member level: toggle "仅看全部会员" → pie merges to member/non-member
14. 👁️ visibility: click → chart body collapses; click again → expands. State persists after page reload.

### Regression
14. Filter bar + summary cards + detail table unchanged
15. Excel export unchanged
16. Existing contract tests pass
17. New contract tests: `GET /reports/sales/trend` and `GET /reports/sales/compare` return correct JSON structure

### Responsive
18. Mobile: ⚙️ panels expand correctly, comparison search input doesn't overflow

## Files Changed

| File | Action |
|------|--------|
| `app/services/report_chart_service.py` | Add `compare_trend_data()`, add `orderCount` to `category_data()` |
| `app/blueprints/reports/routes.py` | Add `GET /reports/sales/trend` and `GET /reports/sales/compare` endpoints |
| `app/templates/reports/sales.html` | Restructure: remove settings bar, add ⚙️ panels per chart, add comparison chart card |
| `app/static/js/sales-report-charts.js` | Refactor to exposed render functions, add compare chart rendering, ⚙️ panel handlers, sessionStorage |
| `app/static/css/sales-report.css` | Add ⚙️ button, settings panel, tag selector, compare search styles |
| `tests/contract/test_reporting_system_contract.py` | Add compare endpoint test |
