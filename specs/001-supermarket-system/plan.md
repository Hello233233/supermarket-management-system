# Implementation Plan: 库存数量整数化展示与序列化修复

**Branch**: `001-supermarket-system` | **Date**: 2026-05-11 | **Spec**: [spec.md](./spec.md)
**Input**: 调查结论 — 验证/输入已为整数，但 JSON 序列化与页面展示仍携带 `.000` 尾数

## Summary

修复库存数量在后端 JSON 序列化和前端模板展示中残留的小数尾数问题（如 `5.000` → `5`）。
后端统一增加 `format_quantity()` 辅助函数，替换各 service 中分散的 `f"{value:.3f}"` 序列化；
前端模板将 `"%.3f"|format` 改为直接整数展示。保留现有整数校验逻辑，不修改 SQL schema。

## Technical Context

**Language/Version**: Python 3.x + Flask  
**Primary Dependencies**: Flask, SQLAlchemy (Mapped), Jinja2, Bootstrap 5  
**Storage**: SQL Server — `DECIMAL(18,3)` 字段保持不变（历史兼容设计）  
**Testing**: pytest  
**Target Platform**: Web 应用 (Flask + Jinja2 SSR)  
**Project Type**: web-service  
**Constraints**: 不改 SQL schema，不放松现有 `_normalize()` 整数校验  
**Scale/Scope**: ~8 service 文件、~10 模板文件、若干测试文件

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Technology Stack | ✅ PASS | 纯 Flask/Jinja2 变更，不引入新框架 |
| II. RBAC Permission | ✅ N/A | 展示层变更，不影响权限逻辑 |
| III. Batch-Based Inventory | ✅ PASS | 不改库存模型，仅改序列化方式 |
| IV. Transaction Consistency | ✅ PASS | 不改业务逻辑，仅改输出格式 |
| V. System Logging | ✅ N/A | 展示层变更，不涉及状态变更操作 |

**Gate Result**: ALL PASS — 无违规，可直接进入 Phase 0。

## Project Structure

```text
app/
├── services/
│   ├── stock_service.py          # _normalize(), 序列化 :.3f → format_quantity()
│   ├── checkout_service.py       # _qty(), 序列化 :.3f → format_quantity()
│   ├── shelf_service.py          # 序列化 :.3f → format_quantity()
│   ├── inbound_service.py        # 序列化 :.3f → format_quantity()
│   ├── scrap_service.py          # 序列化 :.3f → format_quantity()
│   ├── pos_catalog_service.py    # 序列化 :.3f → format_quantity()
│   ├── traceability_service.py   # 序列化 :.3f → format_quantity()
│   ├── alert_service.py          # 序列化 :.3f → format_quantity()
│   └── common.py                 # [NEW] format_quantity() 共享辅助函数
├── utils/
│   └── formatting.py             # [NEW 备选] 或放在 utils 下
├── templates/
│   ├── sales/detail.html         # "%.3f"|format → 整数
│   ├── pos/checkout_result.html  # "%.3f"|format → 整数
│   └── (其余模板已验证 — 使用 {{ var }} 无格式化，依赖后端序列化)
└── static/js/
    └── pos.js                    # toWholeStock 已有 Math.floor，无需改动

tests/
├── unit/
│   └── test_format_quantity.py   # [NEW] format_quantity 单元测试
├── contract/
│   └── test_inventory_contract.py    # 补充断言: JSON 中数量不含 .000
│   └── test_product_pages_contract.py# 补充断言
└── integration/
    └── test_inventory_flow.py        # 补充断言
```

**Structure Decision**: 在 `app/services/common.py` 新增 `format_quantity()` 函数，所有 service 统一引用。

## Complexity Tracking

> 无违规，无需记录。

## Phase 15 Plan Addendum: Promotion Permanent Effect and Status Filtering

本段补充 Phase 15 的促销策略缺陷收口计划，不替换前述库存数量整数化计划。Phase 15 的目标是补齐促销列表状态筛选、状态颜色标识、永久生效表达和开始时间上限的规格与实现边界。

**Scope**:
- 促销列表新增状态筛选口径，至少支持全部、启用、停用；`Status=1` 显示启用，`Status=0` 显示停用/失效，状态栏带颜色标识。
- 促销新增和编辑表单支持永久生效，但不修改 SQL schema，不新增 `IsPermanent`、`Permanent` 或等价字段。
- 永久生效使用固定远期 `EndTime=9999-12-31 23:59:59` 表达；`StartTime` 仍为真实开始时间，永久生效只影响 `EndTime`。
- 取消永久生效不恢复旧 `EndTime`，结束时间默认今天后 30 天，用户可重新编辑。
- 新增和编辑促销策略时，`StartTime` 不能超过今天后推 1 年。

**Constraints**:
- 不修改 `sql/` schema 和 `PromotionStrategies` 表字段。
- HTTP 契约只描述 `GET /promotions` 的 `q`/`status` 查询参数，以及 `POST`/`PATCH` 的 `permanent`/`permanent_effect`/`end_time` 语义；T128 不实现代码。
- 后续实现任务必须先写聚焦测试，再修改 route/service/template，且不得把永久生效误建模为新数据库列。
