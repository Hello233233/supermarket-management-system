# Sales Report Comparison Charts & UI Restructure — Design Spec

**Date**: 2026-05-26
**Status**: Approved
**Branch**: `001-supermarket-system`

## Context

The sales report dashboard currently has fixed-purpose charts with a shared "图表设置" bar. Users want two kinds of enhancements:

1. **Multi-series comparison**: Select N products or batches and compare their sales trends on one chart (e.g., 伊利牛奶 vs 蒙牛牛奶, or last week's ¥3.40 达利园面包 vs this week's ¥3.60 batch).
2. **Better control placement**: Chart-specific settings (granularity, top-N, metrics) should live inside their respective chart cards behind a ⚙️ gear button, not in a shared settings bar.

**Architectural note**: The original chart implementation was SSR-only — all chart data was embedded in the page at render time, with no separate JSON endpoints. This spec adds two new JSON endpoints (`/trend`, `/compare`) for granularity changes and dynamic comparison queries, shifting to a hybrid SSR+AJAX model. SSR is still used for initial page load; AJAX is only used when the user changes chart-specific parameters at runtime.

**Constraints**: No SQL schema changes. Chinese (zh-CN) only. LAN — no CDN. SQL Server via SQLAlchemy.

## Design Philosophy

**Charts organized by function, not by type.** Each chart serves a specific analytical purpose with purpose-specific controls. The comparison chart is a distinct analytical tool, not a mode of the trend chart.

## Layout Restructure

Remove the shared "图表设置" bar. Each chart card gets a ⚙️ gear button in its header that toggles a Bootstrap collapse panel with chart-specific controls.

```
┌──────────────────────────────────────────────────┐
│  Filter bar (granularity removed — now chart-only)│
│  [开始] [结束] [状态▾] [员工] [商品▾] [供应商▾]   │
│  [批次]                        [查询] [导出Excel] │
├──────────────────────────────────────────────────┤
│  4 summary cards (unchanged)                      │
├──────────────────────────────────────────────────┤
│  📈 销售额趋势      [👁️] [⚙️] [↓PNG]               │
│  ⚙️: granularity (day/week/month/year)            │
│      metrics: ☑gross ☑net                        │
├──────────────────────────────────────────────────┤
│  📊 对比分析         [👁️] [⚙️] [↓PNG]               │  ← NEW
│  ⚙️: search input + tag pills                     │
│      metrics: ☑gross ☑net ☑count                 │
│      granularity                                  │
├──────────────────────┬───────────────────────────┤
│  🍩 品类占比  [👁️][⚙️][↓]│  📊 品类排行  [👁️][⚙️][↓]  │
│  ⚙️: ratio/amount    │  ⚙️: top-N, sort-by       │
│  + top-N→"其他"      │  (实收金额/订单数)          │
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
| 对比分析 | Search input (client-side filter of embedded `#lookup-data` JSON), removable tag pills, ☑gross ☑net ☑count checkboxes, granularity dropdown | Tag add/remove or granularity change → AJAX `GET /reports/sales/compare`. Metric toggle → client-side show/hide series from cached response. Metric toggle state persists across tag changes (re-applied after re-render). |
| 品类销售占比 | Toggle: 看比率 / 看金额. Top-N input (default: all, slices beyond N grouped as "其他") | Client-side re-render. "其他" slice computed by summing amounts beyond top N and recomputing ratios. |
| 品类销售额排行 | Top-N input (default: 10), sort-by: 实收金额 / 订单数 | Client-side re-render (data already has both fields after `orderCount` addition) |
| 会员等级分布 | Toggle: 仅看全部会员 / 看每个等级 | Client-side: "仅看全部会员" merges all member levels into one "会员" slice + "散客" |

### Comparison Tag Selector UX

The comparison chart's ⚙️ panel contains:

1. **Search input** (`<input type="text" placeholder="搜索商品或批次...">`). On keystroke, filters an embedded JSON dataset (`<script type="application/json" id="lookup-data">`) containing all products (id + name) and batch IDs from the template context. Results appear as a `<ul class="search-dropdown">` below the input, limited to 10 items.
2. **Tag pills**: Selected items rendered as Bootstrap badges with × remove button: `<span class="badge bg-primary">伊利纯牛奶 ×</span>`. Product tags show product name; batch tags show batch ID.
3. **Deduplication**: Same product or batch ID cannot be added twice. Input is cleared after selection.
4. **Empty state**: If no tags selected, comparison chart canvas shows centered prompt text "请搜索并选择商品或批次进行对比".

### Visibility Toggle

Each chart header has a 👁️ button left of ⚙️. Click toggles the chart canvas visibility (collapse/expand the card body). State persisted in sessionStorage under `sales-report:vis:{chartId}`. Default: all visible, including the new comparison chart.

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
- Product filter: `Order.order_details.any(OrderDetail.batch.has(ProductBatch.product_id == x))`
- Batch filter: `Order.order_details.any(OrderDetail.batch_id == x)`
- T-SQL date truncation reuses existing `_date_trunc()`
- Returns list of `{label, type, id, data: [{date, grossSales, netSales, orderCount}]}`

### Route Handler

`GET /reports/sales/compare` endpoint in `routes.py`:

```python
@reports_bp.get("/reports/sales/compare")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def compare_trend():
    raw_items = request.args.getlist("items")  # ["p:PRD001", "b:BATCH001"]
    items = []
    for raw in raw_items:
        if raw.startswith("p:"):
            items.append(("product", raw[2:]))
        elif raw.startswith("b:"):
            items.append(("batch", raw[2:]))
    granularity = request.args.get("granularity", "day")
    # Build ChartFilters from shared filter params (start, end, status, etc.)
    service = ReportChartService(get_session())
    filters = _parse_sales_filters_from_args(request.args)
    data = service.compare_trend_data(filters, items, granularity)
    return jsonify({"series": data})
```

Labels: for products, use `Product.product_name`; for batches, use the `BatchID` string.

### Frontend Data Loading

- Comparison data loaded via AJAX (not SSR-embedded) because items are user-selected dynamically
- Initial state: empty chart with prompt "请搜索并选择商品或批次进行对比"
- Tag add/remove → AJAX `GET /reports/sales/compare` → `renderCompareChart(data)`. Response is cached; granularity change re-fetches.
- Metric toggle → client-side show/hide series from cached response. Toggle state persists in memory; re-applied after tag changes trigger re-render.
- `renderCompareChart()`: destroy existing chart, create new multi-series line chart. Color palette cycles for N items; line style (solid/dashed/dotted) differentiates metrics within same item.
- Legend: shows "itemLabel · metricName" per series. On mobile (<=768px), legend hidden.

### Product/Batch Lookup Data

The template embeds a second JSON block `<script type="application/json" id="lookup-data">` containing:

```json
{
  "products": [{"id": "PRD001", "name": "伊利纯牛奶"}, ...],
  "batches": [{"id": "B-20260501-001", "productName": "达利园面包", "productId": "PRD002"}, ...]
}
```

This data is already available in the template context (`products` list) and via a new `batches` list passed from the route. The comparison tag search filters this client-side — no backend search API needed.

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

All keys use the prefix `sales-report:` for consistency (migrates from the old `sales-report-chart-visibility` key):

| Key | Content | Example |
|-----|---------|---------|
| `sales-report:vis:{chartId}` | Boolean — chart visible | `sales-report:vis:trend-chart-card` = `true` |
| `sales-report:settings:{chartId}` | JSON object — gear panel state | `sales-report:settings:trend-chart-card` = `{"granularity":"day","metrics":["gross","net"]}` |
| `sales-report:compare-tags` | JSON array — selected comparison tags | `[{"type":"product","id":"PRD001","label":"伊利纯牛奶"}]` |

On page load, restore settings from sessionStorage and trigger initial renders. The old key `sales-report-chart-visibility` is superseded.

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
11. Category pie: toggle "看金额" → values change from % to ¥; top-N → slices beyond N merged as "其他"
12. Category bar: adjust top-N → bar count changes; sort-by → reorder
13. Member level: toggle "仅看全部会员" → pie merges all levels into one "会员" + "散客"
14. 👁️ visibility: click → chart body collapses; click again → expands. State persists after page reload.
15. Comparison: tag add/remove → AJAX → chart renders. Metric toggle survives tag change. Granularity change → re-fetch.

### Regression
16. Filter bar + summary cards + detail table unchanged (granularity removed from filter bar)
17. Excel export unchanged
18. Existing contract tests pass
19. New contract tests: `GET /reports/sales/trend` and `GET /reports/sales/compare` return correct JSON structure

### Responsive
20. Mobile: ⚙️ panels expand correctly, comparison search input doesn't overflow

## Files Changed

| File | Action |
|------|--------|
| `app/services/report_chart_service.py` | Add `compare_trend_data()`, add `orderCount` to `category_data()` |
| `app/blueprints/reports/routes.py` | Add `GET /reports/sales/trend` and `GET /reports/sales/compare` endpoints; pass batch list to template for lookup data |
| `app/templates/reports/sales.html` | Restructure: remove settings bar + granularity from filter bar, add ⚙️ panels + 👁️ per chart, add comparison chart card, add `#lookup-data` JSON block |
| `app/static/js/sales-report-charts.js` | Refactor to `window.SalesReportCharts` API with render functions; add compare chart rendering with tag selector, metric toggle, granularity; replace `sales-report-chart-visibility` with `sales-report:vis:*` keys |
| `app/static/css/sales-report.css` | Add ⚙️ button, collapse panel, 👁️ button, tag pill, search dropdown styles |
| `tests/contract/test_reporting_system_contract.py` | Add assertions for `GET /reports/sales/trend`, `GET /reports/sales/compare`, `#lookup-data`, `orderCount` in category data |
