# 批次追溯页元数据展开修复

## 问题

批次追溯页"生命周期活动"表格中，点击"元数据"展开后：

1. 表头列宽和主体行被挤压，表格重新压缩
2. 元数据直接展示后端字段名（`batch_id`、`quantity`、`source` 等）

## 根因

- **模板**：`traceability.html` 第 120-131 行，`<details>` 内使用 Bootstrap `<dl class="row">` + `col-sm-4`/`col-sm-8` 网格，这些百分比宽度在 `<td>` 内触发浏览器重新计算主表列宽
- **数据**：`traceability_service.py` 第 105 行，`metadata` 原始 dict 直接传给模板，字段名未经翻译

## 方案

### 模板改动

**说明列**：只保留 `item.message` + 元数据切换按钮（`type="button"`），不再包含展开内容。

**独立详情行**：在活动 `<tr>` 后紧跟 `<tr class="metadata-detail-row" style="display:none">`，内部 `<td colspan="7">`。含小型独立 `<table class="table table-sm metadata-table">` 展示键值对，与主表列宽完全解耦。

### 字段名映射

Jinja 模板内维护映射表，渲染时转换：

| 后端字段 | 中文显示 |
|-----------|----------|
| `batch_id` | 批次号 |
| `quantity` | 数量 |
| `source` | 来源 |
| `record_id` | 记录ID |
| `target_status` | 目标状态 |
| `order_id` | 订单号 |
| `staff_id` | 员工ID |
| `restored_batches` | 恢复的批次 |
| `shelf_location` | 货架位置 |

**兜底**：未命中映射的字段不展示原始 key，也不转英文标题。归入"其他信息"区域，按序号显示为"字段 1 / 字段 2 / …"。原始 key 仅作为 `data-field` 属性保留。

### 值类型展示

- `str` / `number` / `bool`：直接文本
- `list`：逗号分隔或每项一行
- `dict`：递归展示为嵌套键值对

长文本值添加 `white-space: normal; word-break: break-word`，不撑破表格。

### JS 切换逻辑

- `type="button"` 的按钮，点击时从 `closest('tr')` 找所在行
- `nextElementSibling` 查找并校验 `.metadata-detail-row` 匹配，不匹配则 `querySelector` 兜底
- 切换 `display: none` ↔ `display: table-row`
- 按钮文字切换：`元数据 ▸` ↔ `元数据 ▾`

### CSS

- `.metadata-detail-row td`：移除外层 padding，内部自控
- 详情行加浅背景色（`bg-light`），与活动行区分
- `.metadata-table`：`margin-bottom: 0`，独立于 `ui-table`

## 改动范围

- `app/templates/reports/traceability.html`：说明列简化 + 详情行模板 + 字段映射宏
- `app/static/css/ui.css`：新增 `.metadata-detail-row` 和 `.metadata-table` 样式

## 验收标准

- 展开/收起元数据后，主表（生命周期、时间、数量、来源、目标状态、操作人、说明）列宽不变
- 只影响当前行的详情行，其他行不受影响
- 所有可见文本为中文业务名称，无裸露 `snake_case`
- 列表/字典类型 metadata 值有稳定可读展示
- 长文本在详情行内正常换行，不撑破表格
- 元数据切换按钮不可触发表单提交
