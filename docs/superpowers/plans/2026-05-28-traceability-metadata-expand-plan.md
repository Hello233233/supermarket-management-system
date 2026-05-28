# 批次追溯页元数据展开修复 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复批次追溯页元数据展开后表格被挤压的问题，并将裸后端字段名映射为中文业务名称。

**Architecture:** 将元数据从"说明"列内的 `<details>` 移到独立详情行（`<tr class="metadata-detail-row" colspan="7">`），主表列宽不再受展开内容影响。字段名经 Jinja 映射表转换后展示，未映射字段归入"其他信息"按序号显示。

**Tech Stack:** Jinja2 模板 + Bootstrap 5 + 少量 inline JS + CSS

---

## File Structure

| 文件 | 改动类型 | 职责 |
|------|---------|------|
| `app/templates/reports/traceability.html` | 修改 | 字段映射宏 + 详情行模板 + 切换按钮 + JS |
| `app/static/css/ui.css` | 修改 | `.metadata-detail-row` 和 `.metadata-table` 样式 |

---

### Task 1: CSS — 新增详情行和内嵌表格样式

**Files:**
- Modify: `app/static/css/ui.css` (追加到文件末尾)

- [ ] **Step 1: 在 ui.css 末尾追加样式**

```css
/* ── 批次追溯元数据详情行 ────────────────────────────────── */

.metadata-detail-row td {
  padding: 0;
  background: var(--bs-light);
  border-top: 0;
}

.metadata-detail-inner {
  padding: 0.75rem 1rem;
}

.metadata-table {
  margin-bottom: 0;
  font-size: 0.88rem;
  width: auto;
  min-width: 20rem;
  max-width: 100%;
  table-layout: auto;
}

.metadata-table th {
  color: var(--bs-secondary-color);
  font-weight: 600;
  white-space: nowrap;
  width: 1%;
  padding: 0.3rem 0.75rem 0.3rem 0;
  vertical-align: top;
}

.metadata-table td {
  padding: 0.3rem 0;
  white-space: normal;
  word-break: break-word;
  vertical-align: top;
}

.metadata-section-label {
  font-weight: 600;
  color: var(--bs-secondary-color);
  font-size: 0.82rem;
  padding-top: 0.4rem;
  padding-bottom: 0.2rem;
}

.metadata-other-section {
  padding-top: 0.5rem;
  margin-top: 0.5rem;
  border-top: 1px solid var(--bs-border-color);
}

.metadata-btn {
  display: inline-block;
  padding: 0;
  border: 0;
  background: none;
  color: var(--bs-secondary-color);
  font-size: 0.82rem;
  cursor: pointer;
}

.metadata-btn:hover,
.metadata-btn:focus-visible {
  color: var(--bs-primary);
}
```

- [ ] **Step 2: 提交**

```bash
git add app/static/css/ui.css
git commit -m "feat: add metadata detail row styles for traceability page"
```

---

### Task 2: 模板 — 字段映射宏 + 详情行 + JS 切换

**Files:**
- Modify: `app/templates/reports/traceability.html`

- [ ] **Step 1: 在模板顶部（`{% block content %}` 之后第一行）添加字段映射宏**

替换第 4 行 `{% block content %}` 之后的内容。实际上我们把宏放在 `{% block content %}` 内部最前面。

在第 4 行 `{% block content %}` 之后插入：

```jinja2
{# ── 元数据字段名 → 中文映射 ── #}
{% set metadata_field_map = {
    'batch_id': '批次号',
    'quantity': '数量',
    'source': '来源',
    'record_id': '记录ID',
    'target_status': '目标状态',
    'order_id': '订单号',
    'staff_id': '员工ID',
    'restored_batches': '恢复的批次',
    'shelf_location': '货架位置',
    'reason': '原因',
    'note': '备注',
    'previous_status': '原状态',
    'void_request_id': '作废申请ID',
    'approver_id': '审批人ID',
} %}
```

- [ ] **Step 2: 添加渲染辅助宏（紧跟映射表之后）**

```jinja2
{# ── 将 metadata 拆分为「已知字段」和「其他字段」两组 ── #}
{% macro render_metadata(metadata) -%}
  {% set known_items = [] %}
  {% set other_items = [] %}
  {% for key, value in metadata.items() %}
    {% if key in metadata_field_map %}
      {% do known_items.append((key, value)) %}
    {% else %}
      {% do other_items.append((key, value)) %}
    {% endif %}
  {% endfor %}

  <div class="metadata-detail-inner">
    {% if known_items %}
    <table class="table table-sm metadata-table">
      <tbody>
        {% for key, value in known_items %}
        <tr>
          <th data-field="{{ key }}">{{ metadata_field_map[key] }}</th>
          <td>{{ render_metadata_value(value) }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    {% endif %}

    {% if other_items %}
    <div class="metadata-other-section">
      <div class="metadata-section-label">其他信息</div>
      <table class="table table-sm metadata-table">
        <tbody>
          {% for key, value in other_items %}
          <tr>
            <th data-field="{{ key }}">字段 {{ loop.index }}</th>
            <td>{{ render_metadata_value(value) }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    {% endif %}
  </div>
{%- endmacro %}

{# ── 值类型稳定展示 ── #}
{% macro render_metadata_value(value) -%}
  {% if value is mapping %}
    <table class="table table-sm metadata-table mb-0">
      <tbody>
        {% for sub_key, sub_val in value.items() %}
        <tr>
          <th data-field="{{ sub_key }}">{{ metadata_field_map.get(sub_key, '字段 ' ~ loop.index) }}</th>
          <td>{{ render_metadata_value(sub_val) }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  {% elif value is iterable and value is not string %}
    {{ value | join('，') }}
  {% else %}
    {{ value }}
  {% endif %}
{%- endmacro %}
```

- [ ] **Step 3: 替换"说明"列内容**

将第 118-131 行原来的：

```html
            <td>
              <div>{{ item.message }}</div>
              {% if item.metadata %}
              <details class="small text-muted mt-2">
                <summary>元数据</summary>
                <dl class="row mb-0 mt-2">
                  {% for key, value in item.metadata.items() %}
                  <dt class="col-sm-4">{{ key }}</dt>
                  <dd class="col-sm-8">{{ value }}</dd>
                  {% endfor %}
                </dl>
              </details>
              {% endif %}
            </td>
```

替换为：

```html
            <td>
              <div>{{ item.message }}</div>
              {% if item.metadata %}
              <button class="metadata-btn mt-1" type="button" data-action="toggle-metadata">元数据 ▸</button>
              {% endif %}
            </td>
```

- [ ] **Step 4: 在活动行 `</tr>` 之后、循环 `{% endfor %}` 之前插入详情行**

注意：Jinja 模板中循环结构是 `{% for ... %}<tr>...</tr>{% endfor %}`。详情行需要插入在 `</tr>` 之后、`{% endfor %}` 之前。当前代码（第 132 行附近）的结构是：

```html
          {% for item in activities %}
          <tr>
            ...现有7列...
          </tr>
          {% else %}
```

需要在 `</tr>` 后、`{% else %}` 前插入：

```html
          {% if item.metadata %}
          <tr class="metadata-detail-row" style="display:none">
            <td colspan="7">
              {{ render_metadata(item.metadata) }}
            </td>
          </tr>
          {% endif %}
```

- [ ] **Step 5: 在 `{% endblock %}` 前添加 JS（使用 `extra_scripts` block）**

在第 175 行 `{% endblock %}` 之前，插入：

```jinja2
{% block extra_scripts %}
<script>
(function () {
  'use strict';

  function toggleMetadata(btn) {
    var row = btn.closest('tr');
    if (!row) return;

    var detailRow = row.nextElementSibling;
    if (!detailRow || !detailRow.classList.contains('metadata-detail-row')) {
      detailRow = row.parentNode.querySelector('.metadata-detail-row');
      // Ensure the detail row found belongs to this activity row
      if (!detailRow || detailRow.previousElementSibling !== row) {
        return;
      }
    }

    var isHidden = detailRow.style.display === 'none';
    detailRow.style.display = isHidden ? 'table-row' : 'none';
    btn.textContent = isHidden ? '元数据 ▾' : '元数据 ▸';
  }

  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-action="toggle-metadata"]');
    if (btn) {
      e.preventDefault();
      toggleMetadata(btn);
    }
  });
})();
</script>
{% endblock %}
```

- [ ] **Step 6: 提交**

```bash
git add app/templates/reports/traceability.html
git commit -m "feat: move traceability metadata to dedicated detail row with Chinese field labels"
```

---

### Task 3: 验证

- [ ] **Step 1: 启动应用**

```bash
python run.py
```

- [ ] **Step 2: 打开批次追溯页面**

访问 `http://127.0.0.1:5000/reports/traceability?batch_id=<已知批次号>`，确认：
- 主表 7 列（生命周期、时间、数量、来源、目标状态、操作人、说明）列宽正常
- 点击"元数据 ▸"后详情行展开，主表列宽不变
- 点击"元数据 ▾"后详情行收起
- 字段名显示为中文（批次号、数量、来源等）
- 无裸露的 `snake_case` 字段名
- 长文本在详情行内正常换行
- 多个活动的元数据互不干扰

- [ ] **Step 3: 验证多个元数据行展开/收起独立**

确保展开第 1 行的元数据不影响第 2 行的元数据按钮状态和布局。

- [ ] **Step 4: 提交（如有微调）**

```bash
git add -A
git commit -m "chore: final verification pass for traceability metadata expand"
```
