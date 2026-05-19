# Implementation Plan: 库存数量整数化展示与序列化修复

**Branch**: `001-supermarket-system` | **Date**: 2026-05-11 | **Spec**: [spec.md](./spec.md)
**Input**: 调查结论 — 验证/输入已为整数，但 JSON 序列化与页面展示仍携带 `.000` 尾数

## Summary

修复库存数量在后端 JSON 序列化和前端模板展示中残留的小数尾数问题（如 `5.000` → `5`）。
后端统一增加 `format_quantity()` 辅助函数，替换各 service 中分散的 `f"{value:.3f}"` 序列化；
前端模板将 `"%.3f"|format` 改为直接整数展示。保留现有整数校验逻辑，不修改 SQL schema。

**Phase 22 Supersession**: Phase 22 将数量字段从 `DECIMAL(18,3)` 收口为 `INT`，因此本段的“不修改 SQL schema”仅描述 Phase 20 以前的展示修复范围，不再约束 Phase 22 的 schema convergence。

## Technical Context

**Language/Version**: Python 3.x + Flask  
**Primary Dependencies**: Flask, SQLAlchemy (Mapped), Jinja2, Bootstrap 5  
**Storage**: SQL Server — Phase 22 后库存/销售数量字段收口为 `INT`；金额、价格、折扣率继续保留 `DECIMAL`
**Testing**: pytest  
**Target Platform**: Web 应用 (Flask + Jinja2 SSR)  
**Project Type**: web-service  
**Constraints**: Phase 22 之前的展示修复不改 SQL schema；Phase 22 允许受控增量 schema 演进，且不放松现有 `_normalize()` 整数校验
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

本段补充 Phase 15 的促销策略缺陷收口计划，不替换前述库存数量整数化计划。Phase 15 的目标是补齐促销列表业务状态筛选、状态颜色标识、永久生效表达和开始时间上限的规格与实现边界。

**Scope**:
- 促销列表新增业务状态筛选口径，支持全部、启用、停用、已过期、未生效；状态展示由 `Status`、`StartTime`、`EndTime` 共同派生，避免 `Status=1` 但已过期或尚未开始的策略仍显示为“启用”。
- 促销列表“仅看永久生效”复选框点击后立即应用或取消筛选，并保留当前关键词、状态和日期筛选条件，不再等待用户点击筛选按钮。
- 促销新增和编辑表单支持永久生效；Phase 22 起通过 `IsPermanent=1` 且 `EndTime=NULL` 表达，不再使用 `9999-12-31` 哨兵值。
- `StartTime` 仍为真实开始时间；永久生效不得放宽 `StartTime`，未来开始的永久促销仍显示为未生效。
- 取消永久生效不恢复旧 `EndTime`，且非永久促销必须显式填写结束时间；缺失时后端返回校验错误，不再静默默认今天后 30 天。
- 新增和编辑促销策略时，`StartTime` 不能超过今天后推 1 年。

**Constraints**:
- Phase 22 允许对 `PromotionStrategies` 做受控增量 schema 演进：新增 `IsPermanent`，并将 `EndTime` 改为 nullable。
- HTTP 契约只描述 `GET /promotions` 的 `q`/`status` 查询参数，以及 `POST`/`PATCH` 的 `permanent`/`permanent_effect`/`end_time` 语义；T128 不实现代码。
- 后续实现任务必须先写聚焦测试，再修改 route/service/template；永久生效必须使用 `IsPermanent` 字段和 `EndTime=NULL` 的一致语义。

## Phase 17 Plan Addendum: 促销策略字段语义与百分比输入一致性修正

本段补充 Phase 17 的促销策略字段语义一致性修正计划，不替换前述计划。Phase 17 的目标是解决跨前端表单、后端校验、编辑回显、详情展示、列表展示的 DiscountValue / ThresholdAmount / ProductID 字段语义不一致问题，并统一折扣百分数输入语法。

**Scope**:
- BOGO / 买赠：ThresholdAmount 可空或 0，后端归一化为 0 入库；DiscountValue 存 NULL；ProductID 必填；不触发"门槛金额必须大于 0"。
- REDUCTION / 满减：ThresholdAmount 必须填写且 > 0；DiscountValue 必须填写且 > 0。
- DISCOUNT / 单品折扣（ProductID ≠ NULL）：ThresholdAmount 可为空。
- DISCOUNT / 会员等级折扣（MemberLevelReq ≠ NULL, ProductID = NULL）：ThresholdAmount 可为空，不得误判为普通全场折扣。
- DISCOUNT / 普通全场折扣（ProductID = NULL, MemberLevelReq = NULL）：ThresholdAmount 必须 > 0。
- 折扣百分数输入：用户输入 1-100 的优惠百分数，后端 ÷100 入库；编辑回显时 DB 小数 ×100 展示；用户输入 0.xx 小数时直接拒绝并提示输入 1-100。
- 前端表单联动：BOGO 下禁用 ThresholdAmount 和 DiscountValue；REDUCTION 下明确提示必填门槛金额；DISCOUNT 下输入框限 min=1 max=100 step=1。
- 展示层：详情页和列表页按类型格式化优惠值（discount → 优惠 X%、reduction → 减免 ￥X、bogo → 买一送一）。

**Constraints**:
- 不修改 `sql/` schema 和 `PromotionStrategies` 表字段。
- 引擎 `_compute_discount` 的 `base_amount * discount_value` 乘法语义保持不变。
- 种子数据 `ACC-PROMO-BREAD-BOGO`（DV=NULL, TA=0.00, PID≠NULL）和 `ACC-PROMO-BRONZE-97-OFF`（DV=0.03 表示优惠 3%）作为验收参考，不做迁移。
- 校验重构集中在 `promotion_admin_service.py` 的 `_validate` 和 `_apply_payload`，不扩展新 service 或 repository 方法。
- 后续实现任务必须先写聚焦测试（单元+契约），再修改 service/template，且不得破坏已有种子数据的语义。

## Phase 18 Plan Addendum: POS 购物车促销预览修复

本段补充 Phase 18 的 POS 购物车促销预览缺陷收口计划，不替换前述计划。Phase 18 的目标是修复收银台提交前无法看到会员折扣、整单满减和应付金额的问题，同时明确空购物车下的会员绑定边界。

**Scope**:
- 新增只读预览能力：`POST /api/pos/preview` 接收与 `/api/pos/checkout` 一致的 `member_id` 和 `items` 结构，返回当前购物车的 `items`、`totals` 和 `appliedPromotions`。
- 预览计算复用现有 `PromotionEngine`、会员查询、批次可售校验、正整数数量校验和库存上限校验，避免前端重新实现促销规则。
- `/pos` 页面在购物车行变化、数量变化、移除商品、绑定会员后刷新预览，显示原始金额、优惠金额、应付金额和命中促销列表。
- 空购物车时仍允许绑定会员并显示会员 chip，但预览区显示“添加商品后计算优惠”，提交结账仍被阻止。

**Constraints**:
- 不修改 `sql/` schema，不新增购物车或预览持久化表。
- 预览接口必须是无副作用读模型：不得创建订单、订单明细、促销关联、库存扣减、积分变更或结账日志。
- 预览接口仍是受保护接口，必须沿用管理员、收银员服务端 RBAC。
- 购物车草稿继续只保存 `batchId` 和 `quantity`，不得保存会员绑定状态或预览结果。
- 结账接口仍是唯一会落库订单、库存、积分和 `SystemLogs` 的路径；预览成功不代表最终结账一定成功，最终提交仍必须重新校验库存和促销。

## Phase 19 Plan Addendum: 批次二维码标签展示

本段补充 Phase 19 的批次二维码标签前端展示与 API 获取计划，不替换前述计划。Phase 19 的目标是将已有的 `BatchLabelService.build_data_uri()` 生成的二维码 Data URI 通过新 API 端点暴露给前端，并在编辑批次页提供可折叠懒加载的二维码查看与下载能力。

**Scope**:
- 新增 `GET /products/{productId}/batches/{batchId}/qr` 端点，复用已有 `ProductBatchService.build_qr_label()` 返回 `{"batchId", "productId", "qrLabel"}`。
- 编辑批次页（`batch_form.html` 编辑模式）在当前库存只读卡片下方新增可折叠的二维码查看区域。
- 默认折叠，点击按钮后 fetch API 懒加载二维码图片，首次加载后 JS 变量缓存，收起后再展开不重复请求。
- 二维码区域包含批次号文字标注和 `<a download>` PNG 下载按钮。

**Constraints**:
- 不修改 `sql/` schema，不在 `ProductBatches` 表新增持久化二维码字段。
- 不修改 `BatchLabelService` 或 `ProductBatchService.build_qr_label()`（已有实现直接复用）。
- 二维码实时生成，不写入 `SystemLogs`（纯读取操作）。
- RBAC 与编辑批次页一致：ADMIN、WAREHOUSE。
- 不修改现有 POST/PATCH 批次端点返回的 `qrLabel` 字段。

**File Layout**:
```text
app/blueprints/products/routes.py      # +12 行：GET /.../qr 路由
app/templates/products/batch_form.html  # +40 行：折叠区 HTML + 内联 JS

tests/contract/test_products_contract.py  # +25 行：契约测试
tests/integration/test_products_flow.py   # +30 行：集成测试
```

## Phase 20 Plan Addendum: 时间精度与展示口径统一

本段补充 Phase 20 的时间精度收口计划，不替换前述计划。Phase 20 的目标是在不修改 SQL schema 的前提下，将促销配置时间、销售业务时间、系统日志/审计/追溯时间的写入、查询、页面展示、JSON 输出和 Excel 导出口径统一起来，避免 `DATETIME2(7)` 的存储精度直接泄露到业务界面。

**Scope**:
- 不修改 `sql/` schema，不修改 `DATETIME2` 列定义；数据库层继续具备小数秒存储能力，历史已生成的小数秒内容不批量清理。
- 促销策略属于业务配置时间：后端写入统一到秒；日期型 `EndTime` 写入当天 `23:59:59`；Phase 22 起永久生效写入 `IsPermanent=1` 且 `EndTime=NULL`；不再使用 `9999-12-31`、`time.max` 或 `23:59:59.999999`；列表、详情、编辑页和 API 不展示小数秒。
- 销售业务时间：用户可见层统一显示到秒；按日期筛选销售记录时使用半开区间 `>= 当天 00:00:00` 且 `< 次日 00:00:00`，覆盖历史已有小数秒记录；未来新生成的销售业务时间写入秒级精度。
- 系统日志、审计日志和追溯记录：原始存储继续保留 `DATETIME2` 小数秒能力，不强制截断写库时间；页面显示到小数点后 2 位；导出显示到小数点后 5 位；历史已有小数秒数据不清理。
- 全局用户可见输出：页面、JSON、Excel、报表、追溯和日志不得裸输出 `datetime.isoformat()`，必须使用统一时间格式化 helper。

**Constraints**:
- Phase 20 本身不做 schema migration；Phase 22 会新增 `IsPermanent`、允许 `PromotionStrategies.EndTime` 为 NULL，但不修改既有 `DATETIME2` 精度。
- 不批量改写历史订单、系统日志、审计日志或追溯来源记录；查询逻辑必须兼容历史小数秒。
- 销售日期筛选改为半开区间后，分页、导出和页面统计必须保持同一筛选口径。
- 日志页面与日志导出允许不同展示精度：页面 2 位小数秒，导出 5 位小数秒。
- 后续实现必须先写格式化 helper 和聚焦测试，再替换促销、销售、报表、日志和追溯中的裸 `datetime.isoformat()` 与 `time.max` 用法。

**File Layout**:
```text
app/utils/formatting.py                     # + datetime 格式化与半开日期区间 helper
app/services/promotion_admin_service.py      # 秒级促销 EndTime 写入
app/repositories/promotion_repository.py      # 促销日期筛选边界
app/blueprints/promotions/routes.py          # 促销 JSON 时间输出
app/templates/promotions/list.html           # 促销列表时间展示
app/templates/promotions/detail.html         # 促销详情时间展示
app/templates/promotions/form.html           # 编辑页日期显示保持日期型
app/services/sales_query_service.py          # 销售日期筛选半开区间
app/services/checkout_service.py             # 新销售业务时间秒级写入
app/blueprints/sales/routes.py               # 销售 JSON 时间输出
app/services/report_service.py               # 销售报表时间输出与筛选
app/services/export_service.py               # 销售报表 Excel 时间输出
app/services/system_service.py               # 日志页面/导出时间输出
app/services/traceability_service.py          # 追溯活动时间输出

tests/unit/test_datetime_formatting.py
tests/contract/test_promotion_pages_contract.py
tests/contract/test_sales_contract.py
tests/contract/test_reporting_system_contract.py
tests/integration/test_reporting_system_flow.py
```

## Phase 22 Plan Addendum: SQL Schema Convergence / 数据库字段语义收口

本段补充 Phase 22 的 schema 语义收口计划，不替换前述业务功能范围。Phase 22 的目标是在保持 Flask/Jinja2/SQL Server 架构不变的前提下，将此前已由应用层约束但数据库表达不一致的字段收口到明确 schema 语义。

**Scope**:
- `ProductBatches.BatchStatus`：新增 `SMALLINT NOT NULL DEFAULT 1 CHECK (BatchStatus IN (0,1))`，其中 `1=活跃`，`0=已完结/已归档`。仅零库存批次允许归档；已归档批次默认从商品批次列表、库存报表、预警、入库/报废下拉和 POS 可售批次中隐藏，但追溯仍可查询；管理员和仓储员可恢复活跃。
- `PromotionStrategies.IsPermanent`：新增 `BIT NOT NULL DEFAULT 0`，以 `IsPermanent=1 AND EndTime IS NULL` 替代 `EndTime=9999-12-31 23:59:59` 哨兵值。非永久促销必须填写 `EndTime`，取消永久生效后若缺少 `EndTime` 必须返回校验错误。
- 促销业务展示状态按固定顺序派生：`inactive`、`not_started`、`permanent-active`、`expired`、`active`；启用筛选包含普通 `active` 与 `permanent-active`，未来开始的永久促销必须仍为 `not_started`。
- 数量字段整数化：`ProductBatches.WarehouseStock`、`ProductBatches.ShelfStock`、`OrderDetails.Quantity` 从 `DECIMAL(18,3)` 收口为 `INT`。金额、价格、折扣金额、折扣率和采购价等财务字段继续保留 `DECIMAL`，不得误改。

**Constitution Re-check**:

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Technology Stack | PASS | 仍使用 Python/Flask、Jinja2、Bootstrap 5 和 SQL Server，不引入替代框架或数据库。 |
| II. RBAC Permission | PASS | 新增批次归档/恢复端点仅允许管理员、仓储员；促销和报表权限沿用既有角色边界。 |
| III. Batch-Based Inventory | PASS | `BatchStatus` 不替代批次库存模型，只为批次生命周期增加显式状态；库存仍以 `BatchID`、`WarehouseStock`、`ShelfStock` 为真值。 |
| IV. Transaction Consistency | PASS | schema 收口要求库存写入路径在服务端拒绝已归档批次，归档/恢复通过事务和行锁执行。 |
| V. System Logging | PASS | 批次归档/恢复必须写入 `SystemLogs`，相关拒绝路径必须保留可审计痕迹；促销变更继续写日志。 |

**Gate Result**: PASS。Phase 22 是增量 schema 演进，不是破坏性重构：旧数据通过幂等迁移保留，永久促销从 9999 哨兵迁移为 `IsPermanent=1, EndTime=NULL`，历史整数数量经预检后转换为 `INT`，不删除订单、批次、促销或日志历史。

**Migration Strategy**:
- 同时维护新建库 schema 和旧库迁移路径。`sql/001_core_schema.sql` 必须在 `CREATE TABLE` 路径中直接声明最终列定义，也必须在已有库路径中使用 `sys.columns`、`sys.default_constraints`、`sys.check_constraints` 做幂等 `ALTER`。
- 每个 schema 变更必须包含预检、旧数据迁移、约束建立和重复执行安全验证。数量字段迁移在发现非整数或超出 `INT` 范围数据时必须阻断并报告具体表、列和原因。
- Phase 22 的 smoke test 必须比较新建库和旧库迁移后的最终 schema，覆盖列类型、nullable、default 和 CHECK 约束一致性。

**File Layout**:
```text
sql/001_core_schema.sql                 # 新建库 schema + 旧库 ALTER 迁移入口
sql/002_constraints_and_reference_data.sql # 约束审计与必要 CHECK 调整
app/models/product_batch.py             # BatchStatus + INT stock fields
app/models/promotion.py                 # IsPermanent + nullable EndTime
app/models/order_detail.py              # INT Quantity
app/repositories/product_batch_repository.py
app/repositories/promotion_repository.py
app/services/product_batch_service.py
app/services/stock_service.py
app/services/inbound_service.py
app/services/promotion_admin_service.py
app/services/report_service.py
app/services/alert_service.py
app/blueprints/products/routes.py
app/blueprints/promotions/routes.py
app/blueprints/inventory/routes.py
app/blueprints/reports/routes.py
app/templates/products/list.html
app/templates/promotions/list.html
app/templates/promotions/detail.html
app/templates/promotions/form.html
app/templates/inventory/inbound.html
app/templates/inventory/scrap.html
app/templates/inventory/shelf.html
app/templates/reports/inventory.html
tests/unit/test_product_batch_service.py
tests/unit/test_promotion_admin_service.py
tests/unit/test_stock_service.py
tests/contract/test_product_pages_contract.py
tests/contract/test_promotion_pages_contract.py
tests/contract/test_inventory_contract.py
tests/integration/test_checkout_flow.py
tests/integration/test_schema_migration.py
```

## Phase 23 Plan Addendum: 库存预警商品聚合、到期批次处理入口与导出契约

本段补充 Phase 23 的库存预警页职责收口计划，不替换前述库存、货架和报表能力。Phase 23 的目标是在不修改 SQL schema、不引入多货位分布模型的前提下，将 `/alerts` 从普通批次列表调整为商品聚合预警入口，并补齐到期风险批次处理入口与独立 Excel 导出契约。

**Scope**:
- `/alerts` 主视图按商品聚合。同一商品下所有活跃批次的 `WarehouseStock`、`ShelfStock` 汇总为仓库库存总和、货架库存总和和总库存；主表展示阈值、预警类型、严重程度和处理建议。
- 普通低库存等非到期预警只保留商品级汇总和处理建议，不展开所有批次，不显示商品汇总行级别的“去下架 / 去报废”入口。
- 临期或已过期批次保留批次级处理入口。单个到期风险批次可直接跳转 `/shelf/{batchId}/edit` 和 `/inventory/scrap?batch_id={batchId}`；多个到期风险批次必须通过“查看到期批次”或展开列表逐批展示处理入口。
- `/alerts` 不直接执行库存写入。下架继续由批次货架作业页处理，报废继续由库存报废页和 `POST /inventory/scrap` 处理；报废页新增 `batch_id` 查询参数预选逻辑但不得替代最终服务端校验。
- 新增独立 `GET /alerts/export`，不复用 `/reports/export`。导出主 sheet 为“商品预警汇总”；如需到期批次依据，第二个 sheet 为“到期批次明细”，且只包含临期或已过期风险批次。

**Constitution Re-check**:

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Technology Stack | PASS | 仍使用 Python/Flask、Jinja2、Bootstrap 5、SQL Server 和 openpyxl，不引入替代框架。 |
| II. RBAC Permission | PASS | `/alerts` 与 `/alerts/export` 均限定管理员、仓储员；财务仍通过库存报表和追溯完成核对。 |
| III. Batch-Based Inventory | PASS | 库存真值仍来自 `ProductBatches`，商品聚合仅是读模型；到期处理入口仍绑定具体 `BatchID`。 |
| IV. Transaction Consistency | PASS | `/alerts` 只导航不写库存；下架、报废继续复用既有事务服务。 |
| V. System Logging | PASS | Phase 23 不新增库存写入路径；既有下架、报废日志规则保持不变。 |

**Gate Result**: PASS。Phase 23 是读模型、页面入口和导出契约收口，不修改 SQL schema，不改变库存动作事务边界，不放宽已归档批次过滤或正整数库存规则。

**File Layout**:
```text
specs/001-supermarket-system/spec.md
specs/001-supermarket-system/contracts/http-interface.md
specs/001-supermarket-system/tasks.md
sql/004_helpdoc_seed.sql

app/services/alert_service.py              # 商品聚合预警读模型 + 到期风险批次明细
app/services/export_service.py             # 独立 alerts workbook 生成或委托新 helper
app/blueprints/reports/routes.py           # GET /alerts/export
app/blueprints/inventory/routes.py         # GET /inventory/scrap?batch_id=... 预选上下文
app/templates/reports/alerts.html          # 商品聚合主表、到期批次入口、导出按钮
app/templates/inventory/scrap.html         # batch_id 查询参数预选和预检触发
app/services/help_service.py               # 若默认帮助仍含旧预警导出描述则同步修正

tests/contract/test_reporting_system_contract.py
tests/contract/test_inventory_contract.py
tests/integration/test_reporting_system_flow.py
```

## Phase 25 Plan Addendum: Business Reachability Remediation / 业务可达性核验修正与改进项收口

本段补充 Phase 25 的业务可达性核验修正计划，不替换前述库存、时间格式、预警聚合、数据库维护和 HelpDoc 计划。Phase 25 的目标是根据 `tmp/业务可达性分析报告.md`（2026-05-19 二次核验修订版）修复已确认的真实缺陷和规格偏差，并把报告中降级为体验或维护性问题的项目作为受控改进项收口。

**Scope**:
- 销售报表结束日期筛选继续采用半开区间 `>= 当天 00:00:00` 且 `< 次日 00:00:00`，修复报表服务对等于结束边界订单的误包含，并保证页面和 Excel 导出口径一致。
- 促销策略 JSON、页面展示和编辑回填继续遵守统一 datetime helper，业务配置时间写入秒级精度，不向用户可见输出泄漏 `DATETIME2` 小数秒。
- 已归档批次在入库预览、入库/报废下拉、货架工作台、库存报表、预警和 POS 可售候选中默认隐藏；服务端库存写入路径必须继续校验 `BatchStatus=1`。
- SQL Server `.bak` 备份继续归属管理员数据库维护页；Phase 25 只增强同秒多次备份的文件名唯一性，不改变备份/恢复流程、不复制 `.mdf`/`.ldf`。
- 会员手机号查询增加基础防枚举控制，但不得破坏管理员和收银员的正常低频绑定会员流程。
- 库存预警的 `stock.shelf_remove` 日志扫描做性能收敛：以活跃批次集合和每批最新相关状态为边界，不能因为纯日期截断丢失仍有效的暂存不可售状态。
- 货架工作台增加分页和用例专属的活跃批次加载路径，避免 `list_all()` 在入库/报废等页面无条件拉取全部批次。
- POS、结账小票、追溯状态标签、货架转移文案、HelpDoc 缺失兜底、date helper、员工更新字段级审计和维护模式 session role fallback 作为改进项处理。
- 订单作废状态机保持现有宪法和规格约束：仅允许 `已完成 -> 待作废审批`，以及 `待作废审批 -> 已作废/审批驳回`；审批驳回是终态之一，不允许再次提交作废申请。原 T264 的“驳回后重提”改进项不实施。

**Constraints**:
- 不引入新的后端框架、前端渲染框架、CSS 框架或数据库；继续使用 Python/Flask、Jinja2、Bootstrap 5 和 SQL Server。
- Phase 25 不新增 SQL schema；如实现需要临时状态或限流计数，优先使用进程内轻量结构或现有日志/服务边界，并在任务中记录重启后的退化行为。
- 所有受保护接口必须执行服务端 RBAC；新增或强化的会员查询、备份、日志、库存和报表能力必须声明并保持既有角色边界。
- 库存相关读写必须继续以 `BatchID`、`WarehouseStock`、`ShelfStock` 和 `BatchStatus` 为真值；商品聚合、分页和预警仅是读模型，不得替代批次级追溯。
- 订单、库存和会员积分的一致性规则不得被改弱。作废批准仍必须在事务中回滚库存和积分；审批驳回只改变订单状态，不回滚库存和积分，也不允许重新进入待审批。
- 关键业务操作和安全拦截必须保留 `SystemLogs` 或等价可审计痕迹，尤其是权限调整、员工资料更新、备份、归档批次拒绝、会员查询限流和作废请求拒绝。
- 后续实现必须遵守测试先行：先补聚焦失败测试，再做最小实现，最后运行 Phase 25 聚焦回归、相关全量回归和 `ruff check .`。

**Constitution Re-check**:

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Technology Stack | PASS | Phase 25 继续使用 Python/Flask、Jinja2、Bootstrap 5、SQL Server 和现有 pytest/ruff 工具链，不引入替代技术栈。 |
| II. RBAC Permission | PASS | 强化会员查询、备份、系统维护、报表和库存入口时必须保持管理员、收银员、仓储员、财务的服务端权限边界；session `staff_role` 只可用于数据库不可用维护模式 fallback。 |
| III. Batch-Based Inventory | PASS | 已归档批次处理、货架分页、预警扫描和追溯状态标签均以批次记录为真值；商品聚合和分页只改变读模型，不改变库存模型。 |
| IV. Transaction Consistency | PASS | Phase 25 不新增订单/库存/积分跨域写入路径；作废状态机保持既有迁移，不允许审批驳回订单再次提交作废申请。 |
| V. System Logging | PASS | 备份、员工更新、会员搜索限流和关键拒绝路径均要求可审计记录；不会实现无日志的关键状态变更。 |

**Gate Result**: PASS。Phase 25 是缺陷收口与可维护性增强，不改变总体架构、SQL Server 边界、批次库存真值或作废审批核心状态机。原“驳回后可再次提交作废申请”的想法与现有规格冲突，已明确不进入实现范围。

**File Layout**:
```text
specs/001-supermarket-system/spec.md
specs/001-supermarket-system/contracts/http-interface.md
specs/001-supermarket-system/tasks.md
specs/001-supermarket-system/quickstart.md
tmp/业务可达性分析报告.md
sql/004_helpdoc_seed.sql

app/services/report_service.py
app/services/promotion_admin_service.py
app/services/system_service.py
app/services/alert_service.py
app/services/shelf_service.py
app/services/traceability_service.py
app/services/help_service.py
app/services/staff_service.py
app/repositories/product_batch_repository.py
app/repositories/product_repository.py
app/blueprints/promotions/routes.py
app/blueprints/inventory/routes.py
app/blueprints/members/routes.py
app/blueprints/pos/routes.py
app/templates/pos/index.html
app/templates/pos/checkout_result.html
app/templates/inventory/inbound.html
app/templates/inventory/scrap.html
app/templates/inventory/shelf.html
app/templates/inventory/shelf_edit.html
app/templates/reports/traceability.html
app/templates/help/panel.html
app/static/js/pos.js
app/static/css/pos.css
app/utils/formatting.py
app/utils/security.py
app/__init__.py

tests/contract/test_reporting_system_contract.py
tests/contract/test_promotion_pages_contract.py
tests/contract/test_inventory_contract.py
tests/contract/test_member_pages_contract.py
tests/contract/test_pos_contract.py
tests/contract/test_sales_contract.py
tests/integration/test_reporting_system_flow.py
tests/unit/test_alert_service.py
tests/unit/test_staff_service.py
tests/unit/test_datetime_formatting.py
tests/unit/test_order_state_machine.py
```

**Execution Notes**:
- T240-T249 为测试先行任务；同一测试文件上的任务必须串行合并，避免 `[P]` 标记造成文件冲突。
- T250-T256 优先修复真实保留问题；T257-T263 与 T265 是改进项，可在真实缺陷修复稳定后推进。
- T264 保留为跳过记录或从执行队列中删除；不得实现 `VOID_REJECTED -> PENDING_VOID`。
- T266 只同步最终采纳的 Phase 25 行为，不得把驳回后重提写回规格或契约。
- T267-T270 完成聚焦回归、相关全量回归、浏览器/人工验收和报告闭环。
