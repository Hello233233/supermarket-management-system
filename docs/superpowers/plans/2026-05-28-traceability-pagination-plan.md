# 批次追溯页面翻页 & 移除关联销售明细 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为批次追溯页面的生命周期活动表增加每页20条的内存切片分页，删除关联销售明细卡片。

**Architecture:** `TraceabilityService._collect_log_activities` 改为在内存筛选后做切片分页并返回分页元数据；`get_traceability` 接收 page 参数并附加 `total/totalPages/hasPrevious/hasNext/filters` 到响应；路由读取 `?page=` 并构建 `previous_url/next_url`；模板删除 orders 卡片并添加 `ui.pagination` 组件。

**Tech Stack:** Python 3, Flask, SQLAlchemy, Jinja2

---

### Task 1: 更新集成测试（删除 orders 断言 + 新增分页验证）

**Files:**
- Modify: `tests/integration/test_reporting_system_flow.py:454-458`

- [ ] **Step 1: 删除 `traceability_payload["orders"]` 循环，新增分页验证**

删除第 454-458 行：

```python
    for detail in traceability_payload["orders"]:
        if detail["transactionTime"] is not None:
            assert ".000" not in detail["transactionTime"], (
                "order transactionTime must not leak microsecond precision"
            )
```

在同一位置（`traceability_payload["activities"]` 时间戳验证之后）新增分页验证：

```python
    assert "orders" not in traceability_payload, (
        "orders key must be removed from traceability response"
    )
    assert traceability_payload["totalPages"] >= 1
    assert traceability_payload["hasPrevious"] is False  # page 1
    assert traceability_payload["hasNext"] is True  # B-TRACE has many activities
    assert traceability_payload["filters"]["page"] == 1
    assert traceability_payload["filters"]["pageSize"] == 20
```

- [ ] **Step 2: 运行测试确认失败**

```
pytest tests/integration/test_reporting_system_flow.py::test_reporting_system_flow_covers_alerts_traceability_exports_and_help -v
```

预期：`KeyError: 'totalPages'` 或 `AssertionError` —— 因为后端还没改。

- [ ] **Step 3: Commit**

```bash
git add tests/integration/test_reporting_system_flow.py
git commit -m "test: update traceability test for pagination and remove orders assertions"
```

---

### Task 2: 重构 `_collect_log_activities` 支持内存切片分页

**Files:**
- Modify: `app/services/traceability_service.py:1-11, 62-108`

- [ ] **Step 0: 添加 `ceil` 到顶部 import**

将文件开头 import 区域的：

```python
import json
```

改为：

```python
import json
from math import ceil
```

- [ ] **Step 1: 修改方法签名和返回值**

将 `_collect_log_activities` 的签名从：

```python
def _collect_log_activities(self, batch_id: str) -> list[dict[str, object]]:
```

改为：

```python
def _collect_log_activities(
    self, batch_id: str, page: int, page_size: int = 20
) -> tuple[list[dict[str, object]], int, int, int]:
```

- [ ] **Step 2: 在筛选排序后添加切片分页逻辑**

将方法末尾 `return activities` 替换为分页逻辑。完整方法体：

```python
def _collect_log_activities(
    self, batch_id: str, page: int, page_size: int = 20
) -> tuple[list[dict[str, object]], int, int, int]:
    activities: list[dict[str, object]] = []
    logs, _total = self.system.list_logs()
    for log in sorted(logs, key=lambda item: item.operation_time):
        payload = self._parse_log_payload(log.operation_description)
        metadata = payload.get("metadata", {})
        restored_batches = metadata.get("restored_batches", [])
        restored_entry = next(
            (
                item
                for item in restored_batches
                if str(item.get("batchId") or item.get("batch_id") or "") == batch_id
            ),
            None,
        )
        matches_batch = (
            str(metadata.get("batch_id") or "") == batch_id or restored_entry is not None
        )
        if not matches_batch:
            continue

        quantity = metadata.get("quantity")
        if restored_entry is not None:
            quantity = restored_entry.get("quantity")
        lifecycle_action = self._classify_lifecycle_action(
            log.operation_type,
            metadata=metadata,
            restored_entry=restored_entry,
        )

        activities.append(
            {
                "timestamp": format_audit_display(log.operation_time),
                "operationType": log.operation_type,
                "lifecycleAction": lifecycle_action,
                "lifecycleLabel": LIFECYCLE_LABELS[lifecycle_action],
                "message": payload.get("message") or log.operation_description,
                "source": metadata.get("source")
                or metadata.get("record_id")
                or metadata.get("order_id"),
                "quantity": quantity,
                "targetStatus": metadata.get("target_status"),
                "actorId": log.staff_id,
                "metadata": metadata,
            }
        )

    total = len(activities)
    total_pages = max(1, ceil(total / page_size)) if total else 1

    if total and page > total_pages:
        page = total_pages

    start = (page - 1) * page_size
    end = start + page_size
    paged = activities[start:end]

    return paged, total, total_pages, page
```

- [ ] **Step 3: 更新 `get_traceability` 接收 page 参数并附加分页元数据**

将 `get_traceability` 从：

```python
def get_traceability(self, batch_id: str) -> dict[str, object]:
```

改为：

```python
def get_traceability(self, batch_id: str, page: int = 1) -> dict[str, object]:
```

删除 `"orders": self._collect_order_details(batch_id),` 这一行，将 `"activities": self._collect_log_activities(batch_id),` 改为：

```python
activities, total, total_pages, clamped_page = self._collect_log_activities(
    batch_id, page
)
```

在响应字典 `return { ... }` 中添加分页元数据键。完整的 `get_traceability` 方法：

```python
def get_traceability(self, batch_id: str, page: int = 1) -> dict[str, object]:
    batch = self.session.scalar(
        select(ProductBatch)
        .options(joinedload(ProductBatch.product))
        .where(ProductBatch.batch_id == batch_id)
    )
    if batch is None:
        raise NotFoundError(f"未找到批次 {batch_id}。")

    activities, total, total_pages, clamped_page = self._collect_log_activities(
        batch_id, page
    )

    return {
        "batchId": batch.batch_id,
        "productId": batch.product_id,
        "productName": batch.product.product_name if batch.product else None,
        "currentStock": {
            "warehouseStock": format_quantity(batch.warehouse_stock),
            "shelfStock": format_quantity(batch.shelf_stock),
            "shelfLocation": batch.shelf_location,
            "expiryDate": batch.expiry_date.isoformat(),
            "statusLabel": "已完结" if batch.is_archived else "活跃",
            "isArchived": batch.is_archived,
        },
        "activities": activities,
        "total": total,
        "totalPages": total_pages,
        "hasPrevious": clamped_page > 1,
        "hasNext": clamped_page < total_pages,
        "filters": {"page": clamped_page, "pageSize": 20},
    }
```

- [ ] **Step 4: 运行测试确认分页元数据返回正确**

```
pytest tests/integration/test_reporting_system_flow.py::test_reporting_system_flow_covers_alerts_traceability_exports_and_help -v
```

预期：PASS（Task 1 中新增的分页断言通过）

- [ ] **Step 5: Commit**

```bash
git add app/services/traceability_service.py
git commit -m "feat: add in-memory pagination to traceability lifecycle activities"
```

---

### Task 3: 删除 `_collect_order_details` 并清理 import

**Files:**
- Modify: `app/services/traceability_service.py:1-11, 110-130`

- [ ] **Step 1: 删除 `_collect_order_details` 方法**

删除第 110-130 行的整个方法：

```python
    def _collect_order_details(self, batch_id: str) -> list[dict[str, object]]:
        statement = (
            select(OrderDetail)
            .options(joinedload(OrderDetail.order))
            .where(OrderDetail.batch_id == batch_id)
            .order_by(OrderDetail.order_detail_id)
        )
        details = list(self.session.scalars(statement))
        return [
            {
                "orderId": detail.order_id,
                "orderDetailId": detail.order_detail_id,
                "quantity": format_quantity(detail.quantity),
                "salesPrice": f"{detail.sales_price:.2f}",
                "transactionTime": format_display(detail.order.transaction_time)
                if detail.order
                else None,
                "orderStatus": detail.order.order_status if detail.order else None,
            }
            for detail in details
        ]
```

- [ ] **Step 2: 移除 `OrderDetail` import**

将第 10 行：

```python
from app.models.order_detail import OrderDetail
```

删除。

- [ ] **Step 3: 运行全部 traceability 相关测试**

```
pytest tests/integration/test_reporting_system_flow.py -v -k traceability
pytest tests/contract/test_reporting_system_contract.py -v -k traceability
```

预期：全部 PASS

- [ ] **Step 4: Commit**

```bash
git add app/services/traceability_service.py
git commit -m "refactor: remove traceability order details section"
```

---

### Task 4: 更新路由支持 page 参数和翻页 URL

**Files:**
- Modify: `app/blueprints/reports/routes.py:100-110`

- [ ] **Step 1: 修改 `traceability` 路由函数**

将 `traceability(batch_id)` 从：

```python
@reports_bp.get("/traceability/<batch_id>")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE)
def traceability(batch_id: str):
    payload = TraceabilityService(get_session()).get_traceability(batch_id)
    if _wants_json():
        return jsonify(payload)
    return render_template(
        "reports/traceability.html",
        page_title=f"批次追溯 {batch_id}",
        **payload,
    )
```

改为：

```python
@reports_bp.get("/traceability/<batch_id>")
@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE, StaffRole.FINANCE)
def traceability(batch_id: str):
    page = int(request.args.get("page", 1))
    payload = TraceabilityService(get_session()).get_traceability(batch_id, page=page)
    if _wants_json():
        return jsonify(payload)
    previous_url = url_for("reports.traceability", batch_id=batch_id, page=page - 1)
    next_url = url_for("reports.traceability", batch_id=batch_id, page=page + 1)
    return render_template(
        "reports/traceability.html",
        page_title=f"批次追溯 {batch_id}",
        previous_url=previous_url,
        next_url=next_url,
        **payload,
    )
```

- [ ] **Step 2: 运行测试**

```
pytest tests/integration/test_reporting_system_flow.py -v -k traceability
pytest tests/contract/test_reporting_system_contract.py -v -k traceability
```

预期：全部 PASS

- [ ] **Step 3: Commit**

```bash
git add app/blueprints/reports/routes.py
git commit -m "feat: add pagination URL support to traceability route"
```

---

### Task 5: 更新模板——添加分页 + 删除关联销售明细

**Files:**
- Modify: `app/templates/reports/traceability.html:224-260`

- [ ] **Step 1: 在生命周期活动表后添加分页组件**

在 `</div>` 闭合 `table-responsive` 之后（当前第 224 行），`</div>` 闭合 `card-body` 之前（当前第 225 行），插入：

```jinja2
	{{ ui.pagination(
	  previous_url,
	  next_url,
	  hasPrevious,
	  hasNext,
	  "第 " ~ filters.page ~ " / " ~ totalPages ~ " 页",
	  "批次追溯活动分页"
	) }}
```

注意缩进为一个 tab（与模板中其他元素对齐）。

- [ ] **Step 2: 删除"关联销售明细"卡片**

删除第 228–260 行（从 `<div class="card ui-data-card">` 到对应的 `</div>` 闭合标签，包括 `{% endblock %}` 之前的全部内容）：

```html
<div class="card ui-data-card">
  <div class="card-body">
    <h2 class="h5 mb-3">关联销售明细</h2>
    <div class="table-responsive">
      <table class="table ui-table align-middle mb-0">
        <thead>
          <tr>
            <th>订单号</th>
            <th>明细号</th>
            <th>时间</th>
            <th>数量</th>
            <th>销售单价</th>
            <th>订单状态</th>
          </tr>
        </thead>
        <tbody>
          {% for order in orders %}
          <tr>
            <td>{{ order.orderId }}</td>
            <td>{{ order.orderDetailId }}</td>
            <td>{{ order.transactionTime or "-" }}</td>
            <td>{{ order.quantity }}</td>
            <td>{{ order.salesPrice }}</td>
            <td>{{ order.orderStatus or "-" }}</td>
          </tr>
          {% else %}
          {{ ui.empty_state("当前批次还没有关联销售明细。", colspan=6) }}
          {% endfor %}
        </tbody>
      </table>
    </div>
  </div>
</div>
```

- [ ] **Step 3: 运行完整测试套件**

```
pytest tests/integration/test_reporting_system_flow.py -v -k traceability
pytest tests/contract/test_reporting_system_contract.py -v -k traceability
pytest tests/contract/test_ui_system_contract.py -v -k traceability
```

预期：全部 PASS

- [ ] **Step 4: Commit**

```bash
git add app/templates/reports/traceability.html
git commit -m "feat: add pagination UI and remove order details from traceability page"
```

---

### Task 6: 最终验证

- [ ] **Step 1: 运行完整测试套件**

```
pytest tests/integration/ tests/contract/ tests/unit/ -v
```

预期：全部 PASS

- [ ] **Step 2: 手动冒烟验证（可选）**

启动应用，访问 `/traceability/<某个批次号>`，确认：
- 生命周期活动表只显示 20 条
- 翻页按钮（上一页/下一页/跳转）正常工作
- 第 1 页"上一页"按钮 disabled，最后一页"下一页"按钮 disabled
- "关联销售明细"卡片已消失
- JSON API（`Accept: application/json`）返回 `total`, `totalPages`, `hasPrevious`, `hasNext`, `filters` 字段

- [ ] **Step 3: 最终 Commit（如有遗漏文件）**

```bash
git status
```
