# Sales Report Performance Pagination Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the SQL Server-backed sales report fast on large seeded data, add lazy chart loading, shared jump pagination, and 20-per-page promotion list pagination.

**Architecture:** Split sales report work into SQL aggregate, count, current-page order, and current-page detail queries. Render chart shells only on first page load, then fetch chart JSON on first card open. Reuse the shared pagination macro for jump-to-page and promotion pagination.

**Tech Stack:** Python 3.11, Flask, Jinja2, SQLAlchemy 2.x, SQL Server-compatible SQLAlchemy expressions, Bootstrap 5, Chart.js, pytest.

---

## File Map

- Modify `app/services/report_service.py`: replace all-orders page mode with SQL aggregate/current-page queries and keep full export mode.
- Modify `app/services/report_chart_service.py`: keep existing aggregate methods and reuse them through new endpoints.
- Modify `app/blueprints/reports/routes.py`: remove initial chart payload, add category/member/lookup JSON endpoints, preserve filter query URLs.
- Modify `app/templates/reports/sales.html`: remove embedded `chart-data`, render hidden lazy chart cards, add endpoint metadata.
- Modify `app/static/js/sales-report-charts.js`: lazy-load chart data on first open, cache data, fetch lookup results instead of reading embedded product/batch lists.
- Modify `app/templates/shared/ui.html` and `app/static/css/ui.css`: add GET jump form to `ui.pagination()`.
- Modify `app/repositories/promotion_repository.py`: add paginated filtered listing that returns `(items, total)`.
- Modify `app/services/promotion_admin_service.py`: add promotion list result with page/page_size metadata.
- Modify `app/blueprints/promotions/routes.py`: parse page, return pagination metadata, build previous/next URLs.
- Modify `app/templates/promotions/list.html`: display total, render 20-per-page pagination.
- Test `tests/contract/test_reporting_system_contract.py`: sales report lazy charts, endpoints, lookup, shared jump form.
- Test `tests/contract/test_promotion_pages_contract.py`: promotion page split and JSON metadata.
- Test `tests/unit/test_phase22_model_repository_service.py`: promotion repository pagination preserves filters.

---

### Task 1: Add Failing Contract Tests For Lazy Sales Report And Pagination Jump

**Files:**
- Modify: `tests/contract/test_reporting_system_contract.py`

- [ ] **Step 1: Write failing tests**

Add assertions to `test_sales_report_page_exposes_query_and_downloads_without_server_export_dir`:

```python
assert 'id="chart-data"' not in html
assert 'data-chart-endpoint="/reports/sales/trend"' in html
assert 'data-chart-loaded="false"' in html
assert 'id="lookup-data"' not in html
assert 'name="page"' in html
assert "跳至" in html
assert "staff_id=F001" in html
```

Add endpoint checks:

```python
category_response = client.get("/reports/sales/category", query_string=query)
assert category_response.status_code == 200
assert "category" in category_response.get_json()

member_response = client.get("/reports/sales/member-level", query_string=query)
assert member_response.status_code == 200
member_payload = member_response.get_json()
assert "memberLevel" in member_payload
assert "memberRatio" in member_payload

lookup_response = client.get("/reports/sales/lookup", query_string={"q": "B-SALES"})
assert lookup_response.status_code == 200
lookup_payload = lookup_response.get_json()
assert len(lookup_payload["results"]) <= 10
assert any(item["id"] == "B-SALES" for item in lookup_payload["results"])
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\python.exe' -m pytest tests\contract\test_reporting_system_contract.py::test_sales_report_page_exposes_query_and_downloads_without_server_export_dir -q
```

Expected: FAIL because the page still embeds `chart-data`, lacks lazy endpoint metadata, and new endpoints do not exist.

---

### Task 2: Add Failing Tests For Promotion Pagination

**Files:**
- Modify: `tests/contract/test_promotion_pages_contract.py`
- Modify: `tests/unit/test_phase22_model_repository_service.py`

- [ ] **Step 1: Write failing tests**

Add a contract test that creates 21 promotions, requests page 1 and page 2, and asserts split:

```python
def test_promotion_list_paginates_twenty_per_page_and_preserves_filters(client, db_session) -> None:
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    for index in range(1, 22):
        seed_promotion(
            db_session,
            strategy_id=f"PROMO-PAGE-{index:02d}",
            strategy_name=f"Page Promotion {index:02d}",
        )

    _login(client, account="finance")
    first = client.get("/promotions", query_string={"q": "Page", "page": "1"})
    first_html = first.get_data(as_text=True)
    assert first.status_code == 200
    assert "当前共 21 条策略记录，每页 20 条。" in first_html
    assert "Page Promotion 21" in first_html
    assert "Page Promotion 01" not in first_html
    assert "第 1 / 2 页" in first_html
    assert "跳至" in first_html
    assert "q=Page" in first_html

    second = client.get("/promotions", query_string={"q": "Page", "page": "2"})
    second_html = second.get_data(as_text=True)
    assert second.status_code == 200
    assert "Page Promotion 01" in second_html
    assert "Page Promotion 21" not in second_html
    assert "第 2 / 2 页" in second_html

    payload = client.get(
        "/promotions",
        query_string={"q": "Page", "page": "2"},
        headers={"Accept": "application/json"},
    ).get_json()
    assert payload["total"] == 21
    assert payload["totalPages"] == 2
    assert payload["filters"]["page"] == 2
    assert payload["filters"]["pageSize"] == 20
    assert len(payload["strategies"]) == 1
```

Add a unit test for repository pagination:

```python
items, total = repository.list_filtered_paginated(
    keywords=("PROMO-PAGE",),
    page=2,
    page_size=20,
)
assert total == 21
assert len(items) == 1
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\python.exe' -m pytest tests\contract\test_promotion_pages_contract.py::test_promotion_list_paginates_twenty_per_page_and_preserves_filters tests\unit\test_phase22_model_repository_service.py::test_phase22_promotion_repository_filters_permanent_and_business_statuses -q
```

Expected: FAIL because promotion pagination and repository method do not exist.

---

### Task 3: Implement SQL-Scoped Sales Report Page Queries

**Files:**
- Modify: `app/services/report_service.py`

- [ ] **Step 1: Implement shared filtered order statement helpers**

Add helpers that build filtered `Order` statements without eager loading:

```python
def _filtered_orders_statement(self, filters: SalesReportFilters):
    stmt = select(Order)
    return self._apply_sales_filters(stmt, filters)

def _apply_sales_filters(self, stmt, filters: SalesReportFilters):
    if filters.status is not None:
        stmt = stmt.where(Order.order_status == filters.status)
    ...
    return stmt
```

- [ ] **Step 2: Implement aggregate summary and count**

Use SQLAlchemy `func.count`, `func.sum`, and `case`:

```python
summary_stmt = self._apply_sales_filters(
    select(
        func.count(Order.order_id).label("order_count"),
        func.sum(case((Order.order_status != int(OrderStatus.VOIDED), 1), else_=0)).label("counted_orders"),
        func.sum(case((Order.order_status == int(OrderStatus.VOIDED), 1), else_=0)).label("voided_orders"),
        func.coalesce(func.sum(Order.total_amount), 0).label("gross_sales"),
        func.coalesce(func.sum(case((Order.order_status != int(OrderStatus.VOIDED), Order.actual_amount), else_=0)), 0).label("net_sales"),
        func.coalesce(func.sum(Order.total_amount - Order.actual_amount), 0).label("discount_amount"),
    ),
    filters,
)
```

- [ ] **Step 3: Implement current-page orders and detail loading**

Fetch current page with joined member/staff, then only detail rows for visible IDs:

```python
orders = self._list_orders(filters, paginate=paginate)
order_ids = [order.order_id for order in orders]
if order_ids:
    self._load_order_details(order_ids)
```

The detail load should use `selectinload(Order.order_details).joinedload(...)` against
only visible `Order.order_id.in_(order_ids)` so export can still load all filtered IDs.

- [ ] **Step 4: Run sales report tests**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\python.exe' -m pytest tests\contract\test_reporting_system_contract.py::test_sales_report_page_exposes_query_and_downloads_without_server_export_dir tests\contract\test_reporting_system_contract.py::test_sales_report_staff_and_batch_filters_support_fuzzy_search -q
```

Expected: sales report behavior passes once routes/templates are updated in later tasks; service changes must not break export/filter behavior.

---

### Task 4: Implement Lazy Chart Routes And Template Markup

**Files:**
- Modify: `app/blueprints/reports/routes.py`
- Modify: `app/templates/reports/sales.html`

- [ ] **Step 1: Add chart filter helper**

Extract route helper:

```python
def _chart_filters_from_request(session):
    svc = ReportService(session)
    filters = svc.parse_sales_filters(request.args)
    return ChartFilters(
        status=filters.status,
        staff_id=filters.staff_id,
        product_id=filters.product_id,
        supplier_id=filters.supplier_id,
        batch_id=filters.batch_id,
        start=filters.start,
        end=filters.end,
    )
```

- [ ] **Step 2: Add JSON endpoints**

Add:

```python
@reports_bp.get("/reports/sales/category")
def sales_category_json():
    session = get_session()
    cf = _chart_filters_from_request(session)
    return jsonify({"category": ReportChartService(session).category_data(cf)})

@reports_bp.get("/reports/sales/member-level")
def sales_member_level_json():
    session = get_session()
    cf = _chart_filters_from_request(session)
    chart = ReportChartService(session)
    return jsonify({"memberLevel": chart.member_level_data(cf), "memberRatio": chart.member_ratio(cf)})
```

Add lookup endpoint returning at most 10 mixed product/batch results with `type`, `id`,
and `label`.

- [ ] **Step 3: Remove initial chart data from sales route/template**

Stop passing `chartData` and `lookupData` in `sales_report()`. In the template, remove:

```html
<script type="application/json" id="lookup-data">...</script>
<script type="application/json" id="chart-data">...</script>
```

Add endpoint metadata on chart cards:

```html
<div class="card chart-card chart-card--collapsed" id="trend-chart-card" data-chart-card="trend" data-chart-endpoint="{{ url_for('reports.sales_trend_json') }}" data-chart-loaded="false">
```

- [ ] **Step 4: Run route tests**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\python.exe' -m pytest tests\contract\test_reporting_system_contract.py::test_sales_report_page_exposes_query_and_downloads_without_server_export_dir -q
```

Expected: PASS after JavaScript updates complete.

---

### Task 5: Implement Lazy Chart JavaScript

**Files:**
- Modify: `app/static/js/sales-report-charts.js`

- [ ] **Step 1: Replace initial chart-data initialization**

Initialize chart cards without requiring `#chart-data`:

```javascript
var lazyChartData = {};
function buildCurrentParams() {
  return new URLSearchParams(window.location.search);
}
function fetchJson(url, params) {
  return fetch(url + '?' + params.toString(), { headers: { Accept: 'application/json' } })
    .then(function (r) { if (!r.ok) throw new Error('chart fetch failed'); return r.json(); });
}
```

- [ ] **Step 2: Load on first open**

When `.chart-eye-btn` opens a hidden card, call `loadChart(chartKey)` once, set
`data-chart-loaded="true"`, and render from returned data.

- [ ] **Step 3: Update settings immediately**

Keep current change/input handlers. For presentation-only settings, redraw from
`lazyChartData[chartKey]`; for granularity/items, refetch only the affected chart.

- [ ] **Step 4: Replace embedded lookup search**

On compare search input, fetch `/reports/sales/lookup?q=<term>` and render at most 10
results. Selecting an item still pushes `compareTags` and calls `fetchCompare()`.

- [ ] **Step 5: Run JS contract checks**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\python.exe' -m pytest tests\contract\test_reporting_system_contract.py::test_sales_report_page_exposes_query_and_downloads_without_server_export_dir tests\contract\test_reporting_system_contract.py::test_compare_endpoint_returns_correct_json_structure tests\contract\test_reporting_system_contract.py::test_trend_endpoint_returns_json -q
```

Expected: PASS.

---

### Task 6: Implement Shared Jump Pagination

**Files:**
- Modify: `app/templates/shared/ui.html`
- Modify: `app/static/css/ui.css`

- [ ] **Step 1: Extend pagination macro**

Add optional params while preserving existing calls:

```jinja
{% macro pagination(previous_href, next_href, has_previous, has_next, label, aria_label="分页", current_page=none, total_pages=none) -%}
```

Inside the nav, add a GET form using `request.args` hidden inputs except `page`:

```jinja
<form class="ui-pagination__jump" method="get">
  {% for key, values in request.args.lists() if key != "page" %}
    {% for value in values %}
    <input type="hidden" name="{{ key }}" value="{{ value }}">
    {% endfor %}
  {% endfor %}
  <label class="form-label visually-hidden" for="pagination-page">跳至页码</label>
  <span>跳至</span>
  <input class="form-control form-control-sm" id="pagination-page" name="page" type="number" min="1" value="{{ current_page or request.args.get('page', 1) }}">
  <span>页</span>
  <button class="btn btn-sm btn-outline-secondary" type="submit">跳转</button>
</form>
```

- [ ] **Step 2: Add responsive CSS**

Make the grid four columns on desktop and stacked on mobile:

```css
.ui-pagination { grid-template-columns: minmax(0, 1fr) auto auto minmax(0, 1fr); }
.ui-pagination__jump { display: inline-flex; align-items: center; gap: 0.35rem; }
.ui-pagination__jump .form-control { width: 5rem; }
```

- [ ] **Step 3: Run pagination route test**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\python.exe' -m pytest tests\contract\test_reporting_system_contract.py::test_inventory_report_page_exposes_filters_pagination_and_export -q
```

Expected: PASS and HTML contains the jump form.

---

### Task 7: Implement Promotion 20-Per-Page Pagination

**Files:**
- Modify: `app/repositories/promotion_repository.py`
- Modify: `app/services/promotion_admin_service.py`
- Modify: `app/blueprints/promotions/routes.py`
- Modify: `app/templates/promotions/list.html`

- [ ] **Step 1: Add repository pagination**

Create a shared filtered statement builder and a paginated method:

```python
def list_filtered_paginated(..., page: int, page_size: int) -> tuple[list[PromotionStrategy], int]:
    statement = self._filtered_statement(...)
    total = int(self.session.scalar(select(func.count()).select_from(statement.order_by(None).subquery())) or 0)
    items = list(self.session.scalars(statement.offset((page - 1) * page_size).limit(page_size)))
    return items, total
```

- [ ] **Step 2: Add service result**

Add dataclasses:

```python
@dataclass(slots=True)
class PromotionListFilters:
    query: str = ""
    status: str = "all"
    start: date | None = None
    end: date | None = None
    permanent: str | None = None
    page: int = 1
    page_size: int = 20
```

Return `items`, `total`, `total_pages`, `has_previous`, and `has_next`.

- [ ] **Step 3: Update routes/template**

Use the paginated service in list rendering, JSON, and template. Render:

```jinja
当前共 {{ total }} 条策略记录，每页 {{ filters.pageSize }} 条。
{{ ui.pagination(previous_url, next_url, has_previous, has_next, "第 " ~ filters.page ~ " / " ~ total_pages ~ " 页") }}
```

- [ ] **Step 4: Run promotion tests**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\python.exe' -m pytest tests\contract\test_promotion_pages_contract.py tests\unit\test_phase22_model_repository_service.py::test_phase22_promotion_repository_filters_permanent_and_business_statuses -q
```

Expected: PASS.

---

### Task 8: Final Verification

**Files:**
- No new files.

- [ ] **Step 1: Run targeted contract suite**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\python.exe' -m pytest tests\contract\test_reporting_system_contract.py tests\contract\test_promotion_pages_contract.py -q
```

Expected: PASS.

- [ ] **Step 2: Run unit tests touched by repository/service changes**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\python.exe' -m pytest tests\unit\test_phase22_model_repository_service.py tests\unit\test_promotion_admin_service.py -q
```

Expected: PASS.

- [ ] **Step 3: Run ruff**

Run:

```powershell
& 'C:\Users\C\Desktop\supermarket\supermarket\.venv\Scripts\ruff.exe' check .
```

Expected: PASS.
