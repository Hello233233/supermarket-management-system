# Comparison Charts & UI Restructure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add multi-product/batch comparison trend chart, refactor chart controls into per-chart ⚙️/👁️ buttons, add two JSON endpoints for AJAX granularity/comparison data.

**Architecture:** Hybrid SSR+AJAX. Initial page load still embeds chart data via SSR. Two new endpoints (`GET /reports/sales/trend`, `GET /reports/sales/compare`) serve JSON for dynamic parameter changes without page reload. Product/batch lookup uses client-side filtering of embedded JSON data (no new search endpoints). JS refactored from anonymous IIFE to `window.SalesReportCharts` API with idempotent render functions.

**Tech Stack:** Python/Flask, SQLAlchemy, Jinja2, Bootstrap 5, Chart.js 4.x (local), SQL Server.

---

### Task 1: Add `orderCount` to `category_data()` and update `compare_trend_data()` stub

**Files:**
- Modify: `app/services/report_chart_service.py`

- [ ] **Step 1: Add `orderCount` to the category aggregation query**

In `category_data()` (line 59-80), add a `func.count(Order.order_id).label("orderCount")` to the SELECT:

Find:
```python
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
```

Replace with:
```python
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
```

And add `"orderCount": row.orderCount` to the return dict in the list comprehension:
```python
        return [
            {
                "category": row.category,
                "actualAmount": f"{row.amount:.2f}",
                "orderCount": row.orderCount,
                "ratio": f"{(row.amount / total * 100):.1f}" if total else "0.0",
            }
            for row in rows
        ]
```

- [ ] **Step 2: Add `compare_trend_data()` method to `ReportChartService`**

Add this method after `member_level_data()` (after line 142):

```python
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
            # Build filter for this specific item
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

    def _resolve_item_label(self, item_type: str, item_id: str) -> str:
        """Return a display label for a comparison item."""
        if item_type == "product":
            product = self.session.get(Product, item_id)
            return product.product_name if product else item_id
        else:
            return item_id
```

- [ ] **Step 3: Verify import**

```bash
cd c:/Users/C/Desktop/supermarket/supermarket && python -c "from app.services.report_chart_service import ReportChartService; print('OK')"
```

- [ ] **Step 4: Commit**

```bash
git add app/services/report_chart_service.py
git commit -m "feat: add orderCount to category_data, add compare_trend_data for multi-series comparison

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 2: Add `/trend` and `/compare` endpoints, pass batches to template

**Files:**
- Modify: `app/blueprints/reports/routes.py`

- [ ] **Step 1: Add the two JSON endpoints**

Add after the `export_report` route (before the last line of the file):

```python
@reports_bp.get("/reports/sales/trend")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def sales_trend_json():
    """Return trend data as JSON for granularity changes without page reload."""
    from app.services.report_chart_service import ChartFilters, ReportChartService
    from app.services.report_service import ReportService
    session = get_session()
    svc = ReportService(session)
    filters = svc._parse_sales_filters(request.args)
    granularity = str(request.args.get("granularity") or "day").strip().lower()
    if granularity not in {"day", "week", "month", "year"}:
        granularity = "day"
    cf = ChartFilters(
        status=filters.status,
        staff_id=filters.staff_id,
        product_id=filters.product_id,
        supplier_id=filters.supplier_id,
        batch_id=filters.batch_id,
        start=filters.start,
        end=filters.end,
    )
    data = ReportChartService(session).trend_data(cf, granularity)
    return jsonify({"trend": data, "granularity": granularity})


@reports_bp.get("/reports/sales/compare")
@roles_required(StaffRole.ADMIN, StaffRole.FINANCE)
def sales_compare_json():
    """Return multi-series comparison data for selected products/batches."""
    from app.services.report_chart_service import ChartFilters, ReportChartService
    from app.services.report_service import ReportService
    session = get_session()
    svc = ReportService(session)
    filters = svc._parse_sales_filters(request.args)
    granularity = str(request.args.get("granularity") or "day").strip().lower()
    if granularity not in {"day", "week", "month", "year"}:
        granularity = "day"
    raw_items = request.args.getlist("items")
    items = []
    for raw in raw_items:
        raw = raw.strip()
        if raw.startswith("p:"):
            items.append(("product", raw[2:]))
        elif raw.startswith("b:"):
            items.append(("batch", raw[2:]))
    cf = ChartFilters(
        status=filters.status,
        staff_id=filters.staff_id,
        start=filters.start,
        end=filters.end,
    )
    data = ReportChartService(session).compare_trend_data(cf, items, granularity)
    return jsonify({"series": data, "granularity": granularity})
```

Note: `ReportService._parse_sales_filters()` is currently a private method. We need to make it accessible. In Task 3 we'll handle this — for now, note that `svc._parse_sales_filters(request.args)` accesses it.

- [ ] **Step 2: Add batch list to sales_report() template context**

Find the `sales_report()` function (around line 106). Near where `products` and `suppliers` are queried for the template, add a batch list query:

```python
    from app.repositories.product_batch_repository import ProductBatchRepository
    batches, _ = ProductBatchRepository(session).list_filtered(
        keywords=(),
        status="active",
        page=1,
        page_size=5000,
    )
```

And add `"batches": batches` to the `payload.update(...)` dict.

- [ ] **Step 3: Verify imports**

```bash
cd c:/Users/C/Desktop/supermarket/supermarket && python -c "from app.blueprints.reports.routes import reports_bp; print('OK')"
```

If the private method access `_parse_sales_filters` is an issue, we'll make it public in Task 3.

- [ ] **Step 4: Commit**

```bash
git add app/blueprints/reports/routes.py
git commit -m "feat: add /trend and /compare JSON endpoints, pass batch list to template

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 3: Make `_parse_sales_filters` accessible from routes

**Files:**
- Modify: `app/services/report_service.py`

- [ ] **Step 1: Rename `_parse_sales_filters` to remove underscore prefix**

In `report_service.py`, find `def _parse_sales_filters(self, payload: ...):` (line 196). Remove the leading underscore to make it public:

```python
    def parse_sales_filters(self, payload: Mapping[str, object]) -> SalesReportFilters:
```

The method body stays the same. Also update the internal call in `sales_report()` where it calls `self._parse_sales_filters(payload)` → `self.parse_sales_filters(payload)`.

- [ ] **Step 2: Commit**

```bash
git add app/services/report_service.py
git commit -m "refactor: make parse_sales_filters public for route-level reuse

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 4: Rewrite template — remove settings bar, add gear panels, comparison chart, lookup data

**Files:**
- Modify: `app/templates/reports/sales.html`

- [ ] **Step 1: Remove granularity from filter bar**

Delete lines 74-82 (the granularity `<div class="col-md-2 col-4">` block in the filter form).

- [ ] **Step 2: Remove the Chart Settings Bar**

Delete lines 114-141 (the entire `{# ── Chart Settings Bar ── #}` block and its card).

- [ ] **Step 3: Update trend chart card with gear panel**

Replace lines 146-158 (the trend chart card) with:

```jinja2
  {# Trend Chart — full width #}
  <div class="card chart-card" id="trend-chart-card">
    <div class="card-header">
      <button class="btn btn-sm btn-icon chart-eye-btn" title="显示/隐藏"
              data-chart-vis="trend-chart-card">👁️</button>
      <span class="chart-title ms-1">销售额趋势</span>
      <div class="ms-auto d-flex gap-1">
        <button class="btn btn-sm btn-icon chart-settings-btn" title="图表设置"
                data-bs-toggle="collapse" data-bs-target="#trend-settings">⚙️</button>
        <button class="btn btn-sm btn-outline-secondary chart-download-btn"
                onclick="SalesReportCharts.downloadChart('trend-chart', '销售额趋势')">↓PNG</button>
      </div>
    </div>
    <div class="collapse chart-settings-collapse" id="trend-settings">
      <div class="card-body border-bottom bg-light py-2">
        <div class="d-flex flex-wrap align-items-center gap-3 small">
          <label class="mb-0">粒度:
            <select class="form-select form-select-sm d-inline-block w-auto ms-1" data-chart-setting="trend" data-key="granularity">
              <option value="day">按天</option>
              <option value="week">按周</option>
              <option value="month">按月</option>
              <option value="year">按年</option>
            </select>
          </label>
          <label class="form-check form-check-inline mb-0">
            <input class="form-check-input chart-metric-toggle" type="checkbox" data-chart="trend" data-metric="gross" checked> 总额
          </label>
          <label class="form-check form-check-inline mb-0">
            <input class="form-check-input chart-metric-toggle" type="checkbox" data-chart="trend" data-metric="net" checked> 实收
          </label>
        </div>
      </div>
    </div>
    <div class="card-body">
      <div class="chart-container"><canvas id="trend-chart"></canvas></div>
    </div>
  </div>
```

- [ ] **Step 4: Add comparison chart card**

Insert after the trend chart card (after the `</div>` closing the trend card):

```jinja2
  {# Comparison Chart — full width #}
  <div class="card chart-card" id="compare-chart-card">
    <div class="card-header">
      <button class="btn btn-sm btn-icon chart-eye-btn" title="显示/隐藏"
              data-chart-vis="compare-chart-card">👁️</button>
      <span class="chart-title ms-1">对比分析</span>
      <div class="ms-auto d-flex gap-1">
        <button class="btn btn-sm btn-icon chart-settings-btn" title="图表设置"
                data-bs-toggle="collapse" data-bs-target="#compare-settings">⚙️</button>
        <button class="btn btn-sm btn-outline-secondary chart-download-btn"
                onclick="SalesReportCharts.downloadChart('compare-chart', '对比分析')">↓PNG</button>
      </div>
    </div>
    <div class="collapse chart-settings-collapse" id="compare-settings">
      <div class="card-body border-bottom bg-light py-2">
        <div class="row g-2 align-items-end">
          <div class="col-12">
            <input type="text" class="form-control form-control-sm" id="compare-search"
                   placeholder="搜索商品或批次..." autocomplete="off">
            <ul class="search-dropdown list-group position-absolute d-none" id="compare-search-dropdown" style="z-index:1050;max-height:200px;overflow-y:auto;"></ul>
          </div>
          <div class="col-12" id="compare-tags"></div>
          <div class="col-auto">
            <label class="mb-0 small">粒度:
              <select class="form-select form-select-sm d-inline-block w-auto ms-1" data-chart-setting="compare" data-key="granularity">
                <option value="day">按天</option>
                <option value="week">按周</option>
                <option value="month">按月</option>
                <option value="year">按年</option>
              </select>
            </label>
          </div>
          <div class="col-auto">
            <label class="form-check form-check-inline mb-0 small">
              <input class="form-check-input chart-metric-toggle" type="checkbox" data-chart="compare" data-metric="gross" checked> 总额
            </label>
            <label class="form-check form-check-inline mb-0 small">
              <input class="form-check-input chart-metric-toggle" type="checkbox" data-chart="compare" data-metric="net" checked> 实收
            </label>
            <label class="form-check form-check-inline mb-0 small">
              <input class="form-check-input chart-metric-toggle" type="checkbox" data-chart="compare" data-metric="count"> 单数
            </label>
          </div>
        </div>
      </div>
    </div>
    <div class="card-body">
      <div class="chart-container">
        <canvas id="compare-chart"></canvas>
        <div class="chart-empty-prompt text-muted small text-center d-none" id="compare-empty">请搜索并选择商品或批次进行对比</div>
      </div>
    </div>
  </div>
```

- [ ] **Step 5: Update category pie and bar chart cards with gear panels**

Replace lines 160-186 (the `<div class="charts-row">` containing pie and bar cards) with:

```jinja2
  {# Category Pie + Bar — two column #}
  <div class="charts-row">
    <div class="card chart-card" id="category-pie-chart-card">
      <div class="card-header">
        <button class="btn btn-sm btn-icon chart-eye-btn" title="显示/隐藏"
                data-chart-vis="category-pie-chart-card">👁️</button>
        <span class="chart-title ms-1">品类销售占比</span>
        <div class="ms-auto d-flex gap-1">
          <button class="btn btn-sm btn-icon chart-settings-btn" title="图表设置"
                  data-bs-toggle="collapse" data-bs-target="#pie-settings">⚙️</button>
          <button class="btn btn-sm btn-outline-secondary chart-download-btn"
                  onclick="SalesReportCharts.downloadChart('category-pie-chart', '品类销售占比')">↓PNG</button>
        </div>
      </div>
      <div class="collapse chart-settings-collapse" id="pie-settings">
        <div class="card-body border-bottom bg-light py-2">
          <div class="d-flex flex-wrap align-items-center gap-3 small">
            <label class="mb-0">显示:
              <select class="form-select form-select-sm d-inline-block w-auto ms-1" data-chart-setting="categoryPie" data-key="displayMode">
                <option value="ratio">看比率</option>
                <option value="amount">看金额</option>
              </select>
            </label>
            <label class="mb-0">Top-N:
              <input type="number" class="form-control form-control-sm d-inline-block w-auto ms-1" style="width:5rem;"
                     data-chart-setting="categoryPie" data-key="topN" value="0" min="0" max="50" placeholder="全部">
            </label>
          </div>
        </div>
      </div>
      <div class="card-body">
        <div class="chart-container"><canvas id="category-pie-chart"></canvas></div>
      </div>
    </div>
    <div class="card chart-card" id="category-bar-chart-card">
      <div class="card-header">
        <button class="btn btn-sm btn-icon chart-eye-btn" title="显示/隐藏"
                data-chart-vis="category-bar-chart-card">👁️</button>
        <span class="chart-title ms-1">品类销售额排行</span>
        <div class="ms-auto d-flex gap-1">
          <button class="btn btn-sm btn-icon chart-settings-btn" title="图表设置"
                  data-bs-toggle="collapse" data-bs-target="#bar-settings">⚙️</button>
          <button class="btn btn-sm btn-outline-secondary chart-download-btn"
                  onclick="SalesReportCharts.downloadChart('category-bar-chart', '品类销售额排行')">↓PNG</button>
        </div>
      </div>
      <div class="collapse chart-settings-collapse" id="bar-settings">
        <div class="card-body border-bottom bg-light py-2">
          <div class="d-flex flex-wrap align-items-center gap-3 small">
            <label class="mb-0">Top-N:
              <input type="number" class="form-control form-control-sm d-inline-block w-auto ms-1" style="width:5rem;"
                     data-chart-setting="categoryBar" data-key="topN" value="10" min="1" max="50">
            </label>
            <label class="mb-0">排序:
              <select class="form-select form-select-sm d-inline-block w-auto ms-1" data-chart-setting="categoryBar" data-key="sortBy">
                <option value="amount">实收金额</option>
                <option value="orderCount">订单数</option>
              </select>
            </label>
          </div>
        </div>
      </div>
      <div class="card-body">
        <div class="chart-container"><canvas id="category-bar-chart"></canvas></div>
      </div>
    </div>
  </div>
```

- [ ] **Step 6: Update member level chart card with gear panel**

Replace lines 188-200 (the member level card) with:

```jinja2
  {# Member Level — full width #}
  <div class="card chart-card" id="member-level-chart-card">
    <div class="card-header">
      <button class="btn btn-sm btn-icon chart-eye-btn" title="显示/隐藏"
              data-chart-vis="member-level-chart-card">👁️</button>
      <span class="chart-title ms-1">会员等级分布</span>
      <div class="ms-auto d-flex gap-1">
        <button class="btn btn-sm btn-icon chart-settings-btn" title="图表设置"
                data-bs-toggle="collapse" data-bs-target="#member-settings">⚙️</button>
        <button class="btn btn-sm btn-outline-secondary chart-download-btn"
                onclick="SalesReportCharts.downloadChart('member-level-chart', '会员等级分布')">↓PNG</button>
      </div>
    </div>
    <div class="collapse chart-settings-collapse" id="member-settings">
      <div class="card-body border-bottom bg-light py-2">
        <div class="d-flex flex-wrap align-items-center gap-3 small">
          <label class="mb-0">显示:
            <select class="form-select form-select-sm d-inline-block w-auto ms-1" data-chart-setting="memberLevel" data-key="displayMode">
              <option value="byLevel">看每个等级</option>
              <option value="allMembers">仅看全部会员</option>
            </select>
          </label>
        </div>
      </div>
    </div>
    <div class="card-body">
      <div class="chart-container"><canvas id="member-level-chart"></canvas></div>
    </div>
  </div>
```

- [ ] **Step 7: Add lookup-data JSON block to extra_scripts**

In the `{% block extra_scripts %}` section (line 249), add a second JSON block before the `chart-data` block:

```jinja2
<script type="application/json" id="lookup-data">{{ lookupData | tojson }}</script>
```

- [ ] **Step 8: Update the route to provide `lookupData`**

In Task 2 Step 2 we added batches. Now also build the lookup data dict. In `routes.py`, in `sales_report()`, add alongside the batch list:

```python
    lookup_data = {
        "products": [{"id": p.product_id, "name": p.product_name} for p in products],
        "batches": [{"id": b.batch_id, "productName": b.product.product_name if b.product else "", "productId": b.product_id} for b in batches],
    }
    payload["lookupData"] = lookup_data
```

- [ ] **Step 9: Run contract test to verify**

```bash
cd c:/Users/C/Desktop/supermarket/supermarket && python -m pytest tests/contract/test_reporting_system_contract.py::test_sales_report_page_exposes_query_and_downloads_without_server_export_dir -xvs 2>&1 | tail -15
```

If assertions fail due to template structure changes, update them.

- [ ] **Step 10: Commit**

```bash
git add app/templates/reports/sales.html app/blueprints/reports/routes.py
git commit -m "feat: restructure template with per-chart gear panels, comparison card, lookup data

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 5: Rewrite sales-report-charts.js — Refactor to window API + new features

**Files:**
- Modify: `app/static/js/sales-report-charts.js` (full rewrite)

- [ ] **Step 1: Write the full replacement JS file**

The new file replaces the entire IIFE with a `window.SalesReportCharts` API. It must handle:
- Initial render from SSR-embedded data for trend, category pie, category bar, member level
- Empty initial state for comparison chart
- ⚙️ panel handlers: granularity (AJAX), metrics (client-side), top-N, sort-by, display-mode
- 👁️ visibility toggles with sessionStorage
- Comparison tag search (client-side filter of `#lookup-data`)
- Tag pills add/remove → AJAX compare fetch
- `downloadChart` with timestamp
- sessionStorage persistence for all settings

<details>
<summary>Click to expand full JS (approximately 350 lines)</summary>

```javascript
(function () {
  'use strict';

  var chartInstances = {};
  var compareTags = [];
  var compareCache = null;
  var metricStates = { trend: { gross: true, net: true }, compare: { gross: true, net: true, count: false } };

  // ---- Utils ----
  function money(v) {
    return '¥' + Number(v).toLocaleString('zh-CN', { minimumFractionDigits: 2 });
  }
  function shortMoney(v) {
    var n = Number(v);
    if (Math.abs(n) >= 10000) return '¥' + (n / 10000).toFixed(1) + '万';
    return '¥' + n.toLocaleString('zh-CN', { minimumFractionDigits: 0 });
  }
  var isMobile = window.matchMedia('(max-width: 767.98px)').matches;

  function destroyChart(key) {
    if (chartInstances[key]) { chartInstances[key].destroy(); chartInstances[key] = null; }
  }

  // ---- SessionStorage helpers ----
  function loadSetting(key, defaultVal) {
    try { var v = sessionStorage.getItem('sales-report:' + key); return v !== null ? JSON.parse(v) : defaultVal; }
    catch (_) { return defaultVal; }
  }
  function saveSetting(key, val) {
    try { sessionStorage.setItem('sales-report:' + key, JSON.stringify(val)); } catch (_) {}
  }

  // ---- Render: Trend ----
  function renderTrend(data, options) {
    destroyChart('trend');
    var ctx = document.getElementById('trend-chart');
    if (!ctx) return;
    var trend = data.trend || [];
    var datasets = [];
    if (options.metrics.gross) datasets.push({
      label: '销售总额', data: trend.map(function(d){return Number(d.grossSales);}),
      borderColor: '#0d6efd', backgroundColor: 'rgba(13,110,253,0.08)', fill: true, tension: 0.3,
      pointRadius: isMobile ? 1 : 3, pointHoverRadius: 5,
    });
    if (options.metrics.net) datasets.push({
      label: '实收净额', data: trend.map(function(d){return Number(d.netSales);}),
      borderColor: '#198754', backgroundColor: 'rgba(25,135,84,0.06)', fill: true, tension: 0.3,
      pointRadius: isMobile ? 1 : 3, pointHoverRadius: 5,
    });
    chartInstances.trend = new Chart(ctx, {
      type: 'line', data: { labels: trend.map(function(d){return d.date;}), datasets: datasets },
      options: {
        responsive: true, maintainAspectRatio: false,
        interaction: { intersect: false, mode: 'index' },
        plugins: { legend: { display: !isMobile, position: 'top' }, tooltip: { callbacks: { label: function(c){return c.dataset.label + ': ' + money(c.raw);} } } },
        scales: { x: { grid: { display: false } }, y: { ticks: { callback: shortMoney }, beginAtZero: true } },
      },
    });
  }

  // ---- Render: Compare ----
  function renderCompare(data, options) {
    destroyChart('compare');
    var ctx = document.getElementById('compare-chart');
    var emptyEl = document.getElementById('compare-empty');
    if (!ctx) return;
    var series = data.series || [];
    if (!series.length) { if (emptyEl) emptyEl.classList.remove('d-none'); return; }
    if (emptyEl) emptyEl.classList.add('d-none');

    var colors = ['#0d6efd','#198754','#ffc107','#dc3545','#6f42c1','#20c997','#fd7e14','#0dcaf0'];
    var styles = [[], [5,5], [2,2]];
    var datasets = [];
    series.forEach(function(s, si) {
      var color = colors[si % colors.length];
      if (options.metrics.gross) datasets.push({
        label: s.label + ' · 总额', data: s.data.map(function(d){return Number(d.grossSales);}),
        borderColor: color, borderDash: styles[0], tension: 0.3,
        pointRadius: isMobile ? 1 : 2, pointHoverRadius: 4,
      });
      if (options.metrics.net) datasets.push({
        label: s.label + ' · 实收', data: s.data.map(function(d){return Number(d.netSales);}),
        borderColor: color, borderDash: styles[1], tension: 0.3,
        pointRadius: isMobile ? 1 : 2, pointHoverRadius: 4,
      });
      if (options.metrics.count) datasets.push({
        label: s.label + ' · 单数', data: s.data.map(function(d){return Number(d.orderCount);}),
        borderColor: color, borderDash: styles[2], tension: 0.3, yAxisID: 'yCount',
        pointRadius: isMobile ? 1 : 2, pointHoverRadius: 4,
      });
    });
    var allDates = []; series.forEach(function(s){ s.data.forEach(function(d){ if (allDates.indexOf(d.date)===-1) allDates.push(d.date); }); });
    allDates.sort();
    chartInstances.compare = new Chart(ctx, {
      type: 'line', data: { labels: allDates, datasets: datasets },
      options: {
        responsive: true, maintainAspectRatio: false,
        interaction: { intersect: false, mode: 'index' },
        plugins: { legend: { display: !isMobile, position: 'top' }, tooltip: { callbacks: { label: function(c){return c.dataset.label + ': ' + (c.dataset.yAxisID==='yCount' ? c.raw + ' 单' : money(c.raw));} } } },
        scales: {
          x: { grid: { display: false } },
          y: { ticks: { callback: shortMoney }, beginAtZero: true, position: 'left' },
          yCount: { display: options.metrics.count, position: 'right', grid: { drawOnChartArea: false }, beginAtZero: true,
            ticks: { callback: function(v){return v + '单';}, precision: 0 } },
        },
      },
    });
  }

  // ---- Render: Category Pie ----
  function renderCategoryPie(data, options) {
    destroyChart('categoryPie');
    var ctx = document.getElementById('category-pie-chart');
    if (!ctx) return;
    var cats = data.category || [];
    var topN = options.topN || 0;
    var slices = cats;
    if (topN > 0 && topN < cats.length) {
      slices = cats.slice(0, topN);
      var otherAmount = cats.slice(topN).reduce(function(s, c){return s + Number(c.actualAmount);}, 0);
      var otherCount = cats.slice(topN).reduce(function(s, c){return s + (c.orderCount||0);}, 0);
      var totalAmount = cats.reduce(function(s, c){return s + Number(c.actualAmount);}, 0);
      slices.push({ category: '其他', actualAmount: String(otherAmount), orderCount: otherCount, ratio: totalAmount ? ((otherAmount/totalAmount)*100).toFixed(1) : '0.0' });
    }
    var isAmount = options.displayMode === 'amount';
    var colors = ['#0d6efd','#198754','#ffc107','#dc3545','#6f42c1','#20c997','#fd7e14','#0dcaf0','#d63384','#adb5bd'];
    chartInstances.categoryPie = new Chart(ctx, {
      type: 'doughnut', data: { labels: slices.map(function(d){return d.category;}), datasets: [{ data: slices.map(function(d){return Number(d.actualAmount);}), backgroundColor: colors.slice(0,slices.length), borderWidth: 1 }] },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: !isMobile, position: isMobile?'bottom':'right' },
          tooltip: { callbacks: { label: function(c){ var item = slices[c.dataIndex]; return item.category + ': ' + (isAmount ? money(c.raw) : item.ratio + '%'); } } } },
      },
    });
  }

  // ---- Render: Category Bar ----
  function renderCategoryBar(data, options) {
    destroyChart('categoryBar');
    var ctx = document.getElementById('category-bar-chart');
    if (!ctx) return;
    var cats = (data.category || []).slice();
    var sortKey = options.sortBy === 'orderCount' ? 'orderCount' : 'actualAmount';
    cats.sort(function(a,b){ return Number(b[sortKey]) - Number(a[sortKey]); });
    var topN = options.topN || 10;
    var display = cats.slice(0, topN);
    chartInstances.categoryBar = new Chart(ctx, {
      type: 'bar', data: { labels: display.map(function(d){return d.category;}), datasets: [{ label: sortKey==='orderCount'?'订单数':'实收金额', data: display.map(function(d){return Number(d[sortKey]);}), backgroundColor: 'rgba(13,110,253,0.75)', borderColor: '#0d6efd', borderWidth: 1 }] },
      options: {
        responsive: true, maintainAspectRatio: false, indexAxis: 'y',
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: function(c){ return sortKey==='orderCount' ? c.raw + ' 单' : money(c.raw); } } } },
        scales: { x: { ticks: { callback: sortKey==='orderCount'?function(v){return v+'单';}:shortMoney }, beginAtZero: true }, y: { grid: { display: false } } },
      },
    });
  }

  // ---- Render: Member Level ----
  function renderMemberLevel(data, options) {
    destroyChart('memberLevel');
    var ctx = document.getElementById('member-level-chart');
    if (!ctx) return;
    var levels = data.memberLevel || [];
    var slices = levels;
    if (options.displayMode === 'allMembers') {
      var memberTotal = levels.filter(function(l){return l.level!=='散客';}).reduce(function(s,l){return s+Number(l.amount);},0);
      var nonMember = levels.filter(function(l){return l.level==='散客';}).reduce(function(s,l){return s+Number(l.amount);},0);
      var tot = memberTotal + nonMember;
      slices = [
        { level: '会员', amount: String(memberTotal), ratio: tot?((memberTotal/tot)*100).toFixed(1):'0.0' },
        { level: '散客', amount: String(nonMember), ratio: tot?((nonMember/tot)*100).toFixed(1):'0.0' },
      ];
    }
    var colors = ['#198754','#0d6efd','#ffc107','#6f42c1','#dc3545','#20c997','#fd7e14','#0dcaf0','#d63384','#adb5bd'];
    chartInstances.memberLevel = new Chart(ctx, {
      type: 'doughnut', data: { labels: slices.map(function(d){return d.level;}), datasets: [{ data: slices.map(function(d){return Number(d.amount);}), backgroundColor: colors.slice(0,slices.length), borderWidth: 1 }] },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: !isMobile, position: isMobile?'bottom':'right' },
          tooltip: { callbacks: { label: function(c){ var item = slices[c.dataIndex]; return item.level + ': ' + money(c.raw) + ' (' + item.ratio + '%)'; } } } },
      },
    });
  }

  // ---- Exposed API ----
  window.SalesReportCharts = {
    renderTrend: renderTrend,
    renderCompare: renderCompare,
    renderCategoryPie: renderCategoryPie,
    renderCategoryBar: renderCategoryBar,
    renderMemberLevel: renderMemberLevel,
    downloadChart: function(canvasId, filename) {
      var canvas = document.getElementById(canvasId);
      if (!canvas) return;
      var now = new Date();
      var ts = now.getFullYear()+String(now.getMonth()+1).padStart(2,'0')+String(now.getDate()).padStart(2,'0')+'_'+String(now.getHours()).padStart(2,'0')+String(now.getMinutes()).padStart(2,'0')+String(now.getSeconds()).padStart(2,'0');
      var link = document.createElement('a');
      link.download = filename + '_' + ts + '.png';
      link.href = canvas.toDataURL('image/png');
      document.body.appendChild(link); link.click(); document.body.removeChild(link);
    },
  };

  // ---- Initialization ----
  function init() {
    Chart.defaults.font.family = 'inherit';
    Chart.defaults.font.size = isMobile ? 11 : 12;
    Chart.defaults.color = '#6c757d';

    // Read SSR-embedded data
    var chartDataEl = document.getElementById('chart-data');
    if (!chartDataEl) return;
    var chartData;
    try { chartData = JSON.parse(chartDataEl.textContent); } catch(_) { return; }

    // Trend initial render with saved settings
    var trendOpts = loadSetting('settings:trend-chart-card', { granularity: chartData.granularity||'day', metrics: { gross: true, net: true } });
    renderTrend(chartData, trendOpts);

    // Category pie
    var pieOpts = loadSetting('settings:category-pie-chart-card', { displayMode: 'ratio', topN: 0 });
    renderCategoryPie(chartData, pieOpts);

    // Category bar
    var barOpts = loadSetting('settings:category-bar-chart-card', { topN: 10, sortBy: 'amount' });
    renderCategoryBar(chartData, barOpts);

    // Member level
    var mlOpts = loadSetting('settings:member-level-chart-card', { displayMode: 'byLevel' });
    renderMemberLevel(chartData, mlOpts);

    // Compare: load tags from sessionStorage
    compareTags = loadSetting('compare-tags', []);
    restoreCompareTags();
    if (compareTags.length) fetchCompare();

    // Apply visibility state
    restoreVisibility();
  }

  // ---- Visibility ----
  function restoreVisibility() {
    document.querySelectorAll('.chart-eye-btn').forEach(function(btn){
      var cardId = btn.getAttribute('data-chart-vis');
      var card = document.getElementById(cardId);
      if (!card) return;
      var vis = loadSetting('vis:' + cardId, true);
      var body = card.querySelector('.card-body');
      if (body) body.style.display = vis ? '' : 'none';
    });
  }

  document.addEventListener('click', function(e){
    var btn = e.target.closest('.chart-eye-btn');
    if (!btn) return;
    var cardId = btn.getAttribute('data-chart-vis');
    var card = document.getElementById(cardId);
    if (!card) return;
    var body = card.querySelector('.card-body');
    if (!body) return;
    var vis = body.style.display === 'none';
    body.style.display = vis ? '' : 'none';
    saveSetting('vis:' + cardId, vis);
  });

  // ---- Gear panel: save/apply settings ----
  document.addEventListener('change', function(e){
    var el = e.target;

    // Metric toggle
    if (el.classList.contains('chart-metric-toggle')) {
      var chart = el.getAttribute('data-chart');
      var metric = el.getAttribute('data-metric');
      if (!metricStates[chart]) metricStates[chart] = {};
      metricStates[chart][metric] = el.checked;
      saveChartMetricState(chart);
      if (chart === 'trend') {
        reRenderTrend();
      } else if (chart === 'compare') {
        if (compareCache) renderCompare(compareCache, { metrics: metricStates.compare, granularity: compareCache._granularity||'day' });
      }
    }

    // Settings select/number
    if (el.hasAttribute('data-chart-setting')) {
      var chartKey = el.getAttribute('data-chart-setting');
      var key = el.getAttribute('data-key');
      var val = el.type === 'number' ? parseInt(el.value,10)||0 : el.value;
      var allSettings = loadSetting('settings:' + resolveCardId(chartKey), {});
      allSettings[key] = val;
      saveSetting('settings:' + resolveCardId(chartKey), allSettings);

      var chartDataEl = document.getElementById('chart-data');
      var chartData;
      try { chartData = JSON.parse(chartDataEl.textContent); } catch(_) { return; }

      switch (chartKey) {
        case 'trend':
          if (key === 'granularity') fetchTrend(val); else reRenderTrend();
          break;
        case 'compare':
          if (key === 'granularity') { if (compareTags.length) fetchCompare(val); }
          break;
        case 'categoryPie':
          renderCategoryPie(chartData, allSettings);
          break;
        case 'categoryBar':
          renderCategoryBar(chartData, allSettings);
          break;
        case 'memberLevel':
          renderMemberLevel(chartData, allSettings);
          break;
      }
    }
  });

  function resolveCardId(chartKey) {
    var map = { trend: 'trend-chart-card', compare: 'compare-chart-card', categoryPie: 'category-pie-chart-card', categoryBar: 'category-bar-chart-card', memberLevel: 'member-level-chart-card' };
    return map[chartKey] || chartKey;
  }

  function saveChartMetricState(chart) {
    var cardId = resolveCardId(chart);
    var allSettings = loadSetting('settings:' + cardId, {});
    allSettings.metrics = Object.assign({}, metricStates[chart]);
    saveSetting('settings:' + cardId, allSettings);
  }

  function reRenderTrend() {
    var chartDataEl = document.getElementById('chart-data');
    var chartData;
    try { chartData = JSON.parse(chartDataEl.textContent); } catch(_) { return; }
    var opts = loadSetting('settings:trend-chart-card', { metrics: metricStates.trend });
    renderTrend(chartData, opts);
  }

  function fetchTrend(granularity) {
    var params = new URLSearchParams(window.location.search);
    params.set('granularity', granularity);
    fetch('/reports/sales/trend?' + params.toString(), { headers: { 'Accept': 'application/json' } })
      .then(function(r){ return r.json(); })
      .then(function(d){
        var opts = loadSetting('settings:trend-chart-card', { metrics: metricStates.trend });
        opts.metrics = Object.assign({}, metricStates.trend);
        renderTrend(d, opts);
      });
  }

  // ---- Compare tag selector ----
  function restoreCompareTags() {
    var container = document.getElementById('compare-tags');
    if (!container) return;
    container.innerHTML = '';
    compareTags.forEach(function(tag, idx){
      var badge = document.createElement('span');
      badge.className = 'badge bg-primary me-1 mb-1 compare-tag';
      badge.style.cursor = 'pointer';
      badge.innerHTML = tag.label + ' &times;';
      badge.addEventListener('click', function(){ removeCompareTag(idx); });
      container.appendChild(badge);
    });
  }

  function addCompareTag(type, id, label) {
    if (compareTags.some(function(t){return t.type===type && t.id===id;})) return;
    compareTags.push({ type: type, id: id, label: label });
    saveSetting('compare-tags', compareTags);
    restoreCompareTags();
    fetchCompare();
  }

  function removeCompareTag(idx) {
    compareTags.splice(idx, 1);
    saveSetting('compare-tags', compareTags);
    restoreCompareTags();
    if (compareTags.length) fetchCompare();
    else { destroyChart('compare'); var empty = document.getElementById('compare-empty'); if (empty) empty.classList.remove('d-none'); }
  }

  function fetchCompare(granularity) {
    var g = granularity || loadSetting('settings:compare-chart-card', { granularity: 'day' }).granularity || 'day';
    var params = new URLSearchParams(window.location.search);
    params.set('granularity', g);
    params.delete('items');
    compareTags.forEach(function(t){ params.append('items', (t.type==='product'?'p:':'b:') + t.id); });
    fetch('/reports/sales/compare?' + params.toString(), { headers: { 'Accept': 'application/json' } })
      .then(function(r){ return r.json(); })
      .then(function(d){
        d._granularity = g;
        compareCache = d;
        renderCompare(d, { metrics: Object.assign({}, metricStates.compare), granularity: g });
      });
  }

  // Search input handler
  document.addEventListener('input', function(e){
    if (e.target.id !== 'compare-search') return;
    var q = (e.target.value || '').trim().toLowerCase();
    var dropdown = document.getElementById('compare-search-dropdown');
    if (!dropdown) return;
    if (!q) { dropdown.classList.add('d-none'); return; }
    var lookupEl = document.getElementById('lookup-data');
    var lookup;
    try { lookup = JSON.parse(lookupEl.textContent); } catch(_) { dropdown.classList.add('d-none'); return; }
    var results = [];
    (lookup.products||[]).forEach(function(p){
      if (p.name.toLowerCase().indexOf(q)!==-1 || p.id.toLowerCase().indexOf(q)!==-1)
        results.push({ label: p.name + ' (' + p.id + ')', type: 'product', id: p.id });
    });
    (lookup.batches||[]).forEach(function(b){
      if (b.id.toLowerCase().indexOf(q)!==-1 || b.productName.toLowerCase().indexOf(q)!==-1)
        results.push({ label: b.productName + ' - ' + b.id, type: 'batch', id: b.id });
    });
    dropdown.innerHTML = '';
    results.slice(0, 10).forEach(function(r){
      var li = document.createElement('li');
      li.className = 'list-group-item list-group-item-action py-1 small';
      li.style.cursor = 'pointer';
      li.textContent = r.label;
      li.addEventListener('click', function(){
        addCompareTag(r.type, r.id, r.label);
        dropdown.classList.add('d-none');
        e.target.value = '';
      });
      dropdown.appendChild(li);
    });
    dropdown.classList.toggle('d-none', results.length === 0);
  });

  // Close dropdown on outside click
  document.addEventListener('click', function(e){
    var dropdown = document.getElementById('compare-search-dropdown');
    if (!dropdown) return;
    if (!e.target.closest('#compare-search') && !e.target.closest('#compare-search-dropdown'))
      dropdown.classList.add('d-none');
  });

  // ---- Init on DOM ready ----
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
```

</details>

- [ ] **Step 2: Commit**

```bash
git add app/static/js/sales-report-charts.js
git commit -m "refactor: full JS rewrite for gear panels, compare chart, tag selector, sessionStorage

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 6: Update CSS for gear buttons, eye buttons, tag pills, search dropdown

**Files:**
- Modify: `app/static/css/sales-report.css`

- [ ] **Step 1: Append new styles to the CSS file**

Append to the existing CSS:

```css
/* ---- Gear & Eye Buttons ---- */
.btn-icon {
  background: none;
  border: none;
  font-size: 0.9rem;
  padding: 0.1rem 0.3rem;
  line-height: 1;
  opacity: 0.6;
  transition: opacity 0.15s;
}
.btn-icon:hover { opacity: 1; }

.chart-settings-collapse .card-body {
  padding-top: 0.5rem;
  padding-bottom: 0.5rem;
}

/* ---- Compare Tags ---- */
.compare-tag {
  font-size: 0.82rem;
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
}
.compare-tag:hover {
  background-color: var(--bs-primary-dark, #0a58ca);
}

/* ---- Search Dropdown ---- */
.search-dropdown {
  max-height: 200px;
  overflow-y: auto;
  width: 100%;
}

/* ---- Chart Empty Prompt ---- */
.chart-empty-prompt {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
}

/* ---- Mobile ---- */
@media (max-width: 767.98px) {
  .chart-settings-collapse .d-flex {
    flex-direction: column;
    align-items: flex-start !important;
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add app/static/css/sales-report.css
git commit -m "feat: add gear/eye button, tag pill, search dropdown CSS styles

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 7: Update contract tests for new endpoints and template changes

**Files:**
- Modify: `tests/contract/test_reporting_system_contract.py`

- [ ] **Step 1: Add assertions for new features**

In `test_sales_report_page_exposes_query_and_downloads_without_server_export_dir`, after the existing chart assertions:

```python
    # Lookup data for comparison search
    assert 'id="lookup-data"' in html
    # Gear panel elements
    assert 'chart-settings-btn' in html
    assert 'chart-eye-btn' in html
    # Comparison chart card present
    assert 'id="compare-chart"' in html
    assert 'id="compare-search"' in html
    assert 'id="compare-tags"' in html
    # Granularity removed from filter bar
    assert 'id="granularity"' not in html
    # orderCount present in category data
    if parsed["category"]:
        assert "orderCount" in parsed["category"][0]
```

- [ ] **Step 2: Add a new test for the compare endpoint**

```python
def test_compare_endpoint_returns_correct_json_structure(app, client, db_session):
    seed_staff(db_session, staff_id="F001", account="finance", role=StaffRole.FINANCE.value)
    seed_product_graph(db_session)
    seed_batch(db_session, batch_id="B-CMP", warehouse_stock="0.000", shelf_stock="5.000",
               expiry_offset_days=60, shelf_location="S-01-01")
    order = seed_order(db_session, order_id="ORD-CMP", staff_id="F001", member_id=None)
    db_session.add(OrderDetail(order_id=order.order_id, batch_id="B-CMP", quantity=1,
                               sales_price=Decimal("9.90")))
    db_session.commit()

    _login(client, account="finance")
    resp = client.get("/reports/sales/compare",
                      query_string={"items": ["p:PRD1", "b:B-CMP"], "granularity": "day"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert "series" in data
    assert isinstance(data["series"], list)
    assert len(data["series"]) == 2
    s0 = data["series"][0]
    assert "label" in s0
    assert "type" in s0
    assert "id" in s0
    assert "data" in s0
    assert isinstance(s0["data"], list)
```

- [ ] **Step 3: Run tests**

```bash
cd c:/Users/C/Desktop/supermarket/supermarket && python -m pytest tests/contract/test_reporting_system_contract.py -v -k "sales" 2>&1 | tail -20
```

Expected: All sales-related tests pass.

- [ ] **Step 4: Commit**

```bash
git add tests/contract/test_reporting_system_contract.py
git commit -m "test: add assertions for comparison chart, gear panels, compare endpoint

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

### Task 8: Full regression and visual verification

- [ ] **Step 1: Run all contract tests**

```bash
cd c:/Users/C/Desktop/supermarket/supermarket && python -m pytest tests/contract/test_reporting_system_contract.py -v 2>&1 | tail -5
```

- [ ] **Step 2: Run integration tests**

```bash
cd c:/Users/C/Desktop/supermarket/supermarket && python -m pytest tests/integration/test_reporting_system_flow.py -v 2>&1 | tail -5
```

- [ ] **Step 3: Start server for visual verification**

```bash
cd c:/Users/C/Desktop/supermarket/supermarket && python run.py
```

Verify:
- 5 chart cards visible with ⚙️ 👁️ ↓PNG buttons
- ⚙️ panel expands/collapses per chart
- 👁️ toggles chart body visibility
- Granularity change in trend ⚙️ triggers AJAX and chart re-renders
- Comparison: search "牛奶", select products/batches, see multi-series chart
- Metric toggles add/remove series
- Granularity in compare ⚙️ re-fetches
- ↓PNG downloads with timestamp
- Reload page: settings and comparison tags restored
- Filter bar still works (date, status, etc.)
- Excel export still works

- [ ] **Step 4: Commit any final fixes**

```bash
git add -A && git commit -m "fix: final polish for comparison charts and UI restructure

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```
