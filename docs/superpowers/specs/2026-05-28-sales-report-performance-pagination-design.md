# Sales Report Performance And Pagination Design

## Context

The supermarket app runs a Flask/Jinja2 server-rendered interface backed by SQL Server.
The current sales report page becomes slow after large seed-data runs because
`ReportService.sales_report()` loads every matching order and related detail rows into
Python, then computes summary totals and slices the visible page in memory. That makes
the first page load scale with all matching rows instead of with the current page.

The sales report also embeds chart data in the initial HTML response. With large data,
that means the first page pays for summary data, every chart aggregation, lookup data,
and all matching order rows before the user can inspect the page.

## Goals

- Make `/reports/sales` first render fast on SQL Server-backed large datasets.
- On the first render, query only:
  - summary aggregates for the current filters;
  - the current page's orders;
  - detail rows needed to render only those current-page orders;
  - lightweight lookup data required by visible controls.
- Do not run chart aggregation queries during the initial page render.
- Hide charts by default and fetch each chart only the first time the user opens it.
- Keep chart setting controls responsive: changing a chart option updates that chart
  immediately without a full page reload.
- Add manual "go to page" input to shared pagination controls across pages that use
  the existing pagination macro.
- Add 20-per-page pagination to promotion strategy management, matching the existing
  page style.
- Preserve Excel export behavior: export may read all matching detail rows because it
  intentionally creates a complete workbook.

## Non-Goals

- Do not redesign the report visual style beyond the chart hide/load behavior.
- Do not change seed-data volume or distribution.
- Do not replace SQLAlchemy or add a client-side framework.
- Do not make chart data approximate or cached outside the request lifecycle.

## Architecture

### Sales Report Query Model

`ReportService.sales_report()` should stop using one all-orders load for every concern.
It should use separate SQL statements:

1. A filtered `COUNT` query for `total`.
2. A filtered aggregate query for summary cards:
   `COUNT`, counted-order count, voided-order count, gross sales, net sales, and discount.
3. A current-page query for orders with member and staff data.
4. A current-page detail query for the visible order IDs only, loading batch, product,
   and supplier data needed by `_serialize_order()`.

The filter predicate must remain shared across the total, summary, page, export, and
chart endpoints so status, staff, product, supplier, batch, start, and end filters stay
consistent.

SQL Server is the target database. The implementation should use SQLAlchemy expressions
that compile cleanly for SQL Server. Existing SQLite-backed tests can continue to run
locally as compatibility coverage, but they must not drive SQL Server-incompatible query
patterns.

### Excel Export

`ExportService.export("sales", ...)` can continue to call `sales_report(..., paginate=False)`.
In that mode, the service may fetch all filtered orders and their detail rows because
the workbook is expected to contain complete detail data. The summary should still come
from SQL aggregates instead of Python summing when practical.

### Lazy Charts

The sales report page should render chart cards collapsed by default. The initial HTML
should include only chart shell markup and enough filter/query context for API calls.
It should not embed `chartData` JSON.

Each chart card fetches data only on first open:

- Trend chart: existing `/reports/sales/trend`.
- Comparison chart: existing `/reports/sales/compare`, once the user has selected
  comparison items.
- Category pie and category bar: new `/reports/sales/category` JSON endpoint returning
  `{"category": [...]}` from `ReportChartService.category_data()`.
- Member level chart: new `/reports/sales/member-level` JSON endpoint returning
  `{"memberLevel": [...], "memberRatio": {...}}` from `ReportChartService`.

The initial page should not embed the full comparison lookup list of products and
batches. The comparison search box should call a lightweight lookup endpoint, such as
`/reports/sales/lookup?q=milk`, returning at most 10 matching products and batches.

After a chart has loaded once, changing its gear-panel options should update immediately.
Settings that require different SQL aggregation, such as trend granularity or comparison
granularity/items, should refetch that chart. Settings that only change presentation,
such as metric visibility, top-N, sort mode, display mode, or value mode, should redraw
from the cached chart data.

If a chart fetch fails, show a compact in-card error state and allow the user to retry by
opening or changing the chart settings again.

### Shared Pagination Jump

The shared `ui.pagination()` macro should gain an optional jump form without requiring
each page to duplicate markup. Pages already using the macro should get a small "跳至
第 [input] 页" control that submits via GET and preserves the current query parameters
except for replacing `page`.

The control should clamp only through existing backend behavior: invalid page values
still go through current positive-integer validation, and too-large pages continue to
resolve to the final page where services already do that.

### Promotion List Pagination

Promotion strategy management should become a paginated list:

- Default `page_size` is 20.
- Filters keep `page=1` on new searches/status changes.
- The list displays "当前共 N 条策略记录，每页 20 条。"
- Pagination uses the same shared macro and preserves `q`, `status`, `start`, `end`,
  and `permanent`.
- JSON responses preserve the existing `strategies` array and add pagination metadata:
  `total`, `totalPages`, `hasPrevious`, `hasNext`, and `filters.page/pageSize`.

Repository support should return `(items, total)` for paginated promotion filters while
preserving existing callers that need full lists, such as active promotions and strategy
ID generation.

## Data Flow

### Initial Sales Report Page

1. Browser requests `/reports/sales` with filters and page.
2. Route calls `ReportService.sales_report(request.args)`.
3. Service parses filters and runs SQL Server-compatible total, summary, and current-page
   queries.
4. Route renders the page with summary cards, current-page orders, hidden chart cards,
   and lookup context.
5. No chart aggregation runs during this response.

### First Chart Open

1. User opens a chart card.
2. `sales-report-charts.js` builds a query string from the current filters.
3. The script fetches the chart-specific JSON endpoint.
4. The chart renders and caches the response for presentation-only settings.

### Excel Export

1. Browser requests `/reports/export?report=sales...`.
2. Export service calls `sales_report(..., paginate=False)`.
3. Service runs aggregate summary queries and full filtered order/detail queries.
4. Workbook includes all matching details.

## Testing

Add tests before implementation:

- A sales report service test that proves page mode uses SQL pagination and does not
  serialize off-page order details.
- A sales report route test that proves initial HTML does not embed `chart-data` and
  chart cards are hidden/lazy.
- Chart endpoint contract tests for any new category/member endpoint.
- Comparison lookup contract test proving the initial page does not embed all products
  and batches and lookup returns a capped result set.
- Pagination macro/template test or route-level contract assertion proving a jump form
  exists and preserves filters.
- Promotion list contract test with more than 20 strategies proving page 1/page 2 split,
  total metadata, and query preservation.

Existing tests for sales report filters, Excel export, promotion filtering, and role
access must continue to pass.

## Risks

- Filter drift: separate summary, total, page, export, and chart queries can diverge.
  Mitigation: centralize filtered statement construction and cover fuzzy staff/batch,
  product, supplier, status, and date filters in tests.
- SQL Server dialect differences: date truncation and pagination must compile for SQL
  Server. Mitigation: keep SQL Server as the primary query target and avoid SQLite-only
  idioms in production code.
- Lazy chart regressions: users may expect previously remembered visibility. Mitigation:
  default hidden on first visit, then persist explicit user visibility in sessionStorage
  after interaction.
- Promotion API compatibility: existing JSON consumers expect `strategies`. Mitigation:
  keep that key and append metadata instead of replacing the payload shape.
