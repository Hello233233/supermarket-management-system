# 批次追溯页面翻页 & 移除关联销售明细

## 动机

追溯页面目前一次性加载全部生命周期活动记录，批次历史多的商品会导致页面卡顿。同时"关联销售明细"表展示原始 `order_status` 整数，用户体验差且价值有限。

## 改动范围

3 个文件：

| 文件 | 改动 |
|---|---|
| `app/services/traceability_service.py` | 增加分页参数，删除 `_collect_order_details` |
| `app/blueprints/reports/routes.py` | 读取 `page` 参数，构建翻页 URL |
| `app/templates/reports/traceability.html` | 添加分页组件，删除关联销售明细卡片 |

## 响应结构变更

### 变更前

```json
{
  "batchId": "B001",
  "productId": "...",
  "productName": "...",
  "currentStock": { "warehouseStock": "...", "shelfStock": "...", "shelfLocation": "...", "expiryDate": "...", "statusLabel": "...", "isArchived": false },
  "orders": [ { "orderId": "...", "orderDetailId": "...", "quantity": "...", "salesPrice": "...", "transactionTime": "...", "orderStatus": 0 } ],
  "activities": [ { "timestamp": "...", "operationType": "...", "lifecycleAction": "...", "lifecycleLabel": "...", "message": "...", "source": "...", "quantity": "...", "targetStatus": "...", "actorId": "...", "metadata": {...} } ]
}
```

### 变更后

```json
{
  "batchId": "B001",
  "productId": "...",
  "productName": "...",
  "currentStock": { ... },
  "activities": [ ... ],
  "total": 150,
  "totalPages": 8,
  "hasPrevious": false,
  "hasNext": true,
  "filters": { "page": 1, "pageSize": 20 }
}
```

移除 `orders` 键。分页元数据 `total`, `totalPages`, `hasPrevious`, `hasNext`, `filters` 作为顶层键，与现有 `system_service.py` 分页响应格式一致。

## 后端

### TraceabilityService (`app/services/traceability_service.py`)

**`get_traceability(batch_id, page=1)`:**
- 新增 `page` 参数，透传给 `_collect_log_activities`
- 不再调用 `_collect_order_details`，不再在响应中包含 `orders`

**`_collect_log_activities(batch_id, page, page_size=20)`:**
- 仍调用 `self.system.list_logs()` 不加 page/page_size（`list_logs` 不支持按 batch_id 的 metadata 过滤，必须拉到内存筛）
- 在内存中筛选匹配 batch_id 的日志并排序（逻辑不变）
- 对筛选结果做切片分页：`start = (page - 1) * page_size`, `end = start + page_size`
- `total = len(matched)`；`total_pages = max(1, ceil(total / page_size))`
- 如果 `total > 0` 且 `page > total_pages`，clamp `page = total_pages` 并重新切片
- 返回 `(paged_activities, total, total_pages, page)`
- `get_traceability` 将 `total`, `totalPages`, `hasPrevious` (`page > 1`), `hasNext` (`page < totalPages`), `filters: { "page": page, "pageSize": page_size }` 附加到响应字典

**删除 `_collect_order_details`:**
- 删除整个方法（当前第 110–130 行）

**Import 清理:**
- 移除 `from app.models.order_detail import OrderDetail`（仅此方法使用）
- 保留 `from sqlalchemy.orm import joinedload`（`get_traceability` 第 40 行仍使用 `joinedload(ProductBatch.product)`）
- 保留 `from sqlalchemy import select`（`get_traceability` 第 38 行仍使用）

### 路由 (`app/blueprints/reports/routes.py`)

`traceability(batch_id)` 函数变更：

```python
@reports_bp.get("/traceability/<batch_id>")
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

注意：`previous_url` 和 `next_url` 始终构建（即使边界情况如 `page=1` 导致 `page=0`），与现有销售报表路由模式一致。UI 层由 `hasPrevious`/`hasNext` 控制按钮的 `disabled` 状态。

## 前端

### 生命周期活动表 (`app/templates/reports/traceability.html`)

在表格的 `table-responsive` `</div>` 之后（当前第 224 行之后，`</div>` 闭合 `card-body` 之前）插入分页组件：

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

`ui.pagination` 宏会自动：
- 当 `hasPrevious=False` 时给"上一页"按钮加 `disabled` 类
- 当 `hasNext=False` 时给"下一页"按钮加 `disabled` 类
- 渲染跳转页码表单

### 关联销售明细

删除整个 `.card.ui-data-card` 块（当前第 228–260 行），包括表格和空状态 `{{ ui.empty_state(...) }}`。

## 测试影响

仅需更新一个测试：

- `tests/integration/test_reporting_system_flow.py:454` — `traceability_payload["orders"]` 需改为通过 `activities` 验证，或直接移除该断言

其他测试文件中的 `["orders"]` 引用均为销售报表（`/reports/sales`）或作废流程，与此变更无关。

新增分页冒烟测试：构造有足够活动的批次，验证 JSON 响应包含 `totalPages >= 1`、`hasPrevious = false`（第 1 页）、`hasNext` 符合预期。

## 不变

- 生命周期活动列结构、metadata 展开/折叠交互
- 批次概要信息卡片
- 查询表单
- 每页 20 条，与其他报表一致
- 分页 UI 使用共享宏 `ui.pagination`，与其他页面完全一致
- 活动按时间升序排列
