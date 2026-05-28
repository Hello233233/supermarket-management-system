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

## 后端

### TraceabilityService

- `get_traceability(batch_id, page=1)` — 新增 `page` 参数
- `_collect_log_activities(batch_id, page, page_size=20)` — 调用 `self.system.list_logs(page=page, page_size=20)` 分页查询
  - 计算 `total`, `total_pages`, `has_previous`, `has_next`
  - 返回 `(activities, pagination_meta)` 或直接在响应中附加分页字段
- 删除 `_collect_order_details` 方法
- 响应中 `orders` 键移除，新增分页元数据：
  - `total`, `totalPages`, `hasPrevious`, `hasNext`, `filters: { page, pageSize }`

### 路由

- 从 `request.args.get("page")` 读取页码，默认 1
- 构建 `previous_url = url_for('reports.traceability', batch_id=batch_id, page=page-1)`
- 构建 `next_url = url_for('reports.traceability', batch_id=batch_id, page=page+1)`
- 传入模板：`previous_url`, `next_url`, `hasPrevious`, `hasNext`, `totalPages`, `filters`

### 清理

- 移除 `OrderDetail` import（如无其他引用）
- 移除 `joinedload` import（如仅用于 orders）

## 前端

### 生命周期活动表

在表格 `</div>` 后添加分页组件，与系统日志、销售报表等页面一致：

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

### 关联销售明细

删除整个 `.card.ui-data-card` 块（模板第 228–260 行），包括其中的表格和空状态。

## 测试影响

- `test_reporting_system_flow.py` 和 `test_reporting_system_contract.py` 中引用 `payload["orders"]` 的断言需更新为 `payload["activities"]` 或移除
- 需要新增分页用例：验证 `totalPages`、`hasPrevious`、`hasNext` 计算正确

## 不变

- 生命周期活动列结构、metadata 展开/折叠交互
- 批次概要信息卡片
- 查询表单
- 每页 20 条，与其他报表一致
- 分页 UI 使用共享宏 `ui.pagination`，与其他页面完全一致
