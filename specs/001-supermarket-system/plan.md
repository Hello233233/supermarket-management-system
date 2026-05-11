# Implementation Plan: 超市进销存管理系统

**Branch**: `001-supermarket-system` | **Date**: 2026-04-11 | **Spec**: [spec.md](./spec.md)  
**Input**: Feature specification from `/specs/001-supermarket-system/spec.md`

**Note**: 本文档是实现计划，不包含 tasks 分解，也不包含实现代码。

## Summary

本计划面向一个基于 Flask + Jinja2 + Bootstrap 5 + SQL Server 的 B/S
超市进销存管理系统。计划重点围绕四条主线展开：严格 RBAC 权限控制、
批次级库存追踪、订单/库存/会员积分事务一致性，以及关键业务操作全量审计日志。

在当前已澄清的业务约束下，系统实现不存在致命技术不可行点，但存在若干需要在设计层
显式约束的数据库与业务边界：订单状态必须严格使用已澄清的四态枚举；作废是业务撤销
而不是真实退款；促销引擎必须使用固定执行顺序；库存追踪在现有表结构下需要以批次为
库存原子，并以结构化 `SystemLogs` 作为非销售库存动作的审计骨架。

## Technical Context

**Language/Version**: Python 3.11+, HTML/CSS/JavaScript（Jinja2 服务端渲染）  
**Primary Dependencies**: Flask, Jinja2, Bootstrap 5, SQL Server access layer, WTForms or equivalent form validation, QR code generation library, Excel export library  
**Storage**: SQL Server  
**Testing**: pytest, Flask test client, transaction scenario validation, manual business flow validation  
**Target Platform**: Browser/Server web application for campus/lab or intranet deployment  
**Project Type**: Server-rendered web application  
**Performance Goals**: 常规查询与列表筛选应在 2 秒内返回；结账、上架、报废、作废审批等关键事务在单次事务提交内完成；支持单门店日常并发操作  
**Constraints**: 固定技术栈；所有库存必须基于 BatchID；当前版本销售与库存动作数量统一为正整数，不支持称重/散装小数商品；仅支持整单作废；不接支付网关；数据库初始化由外部 SQL Server 脚本执行；本计划不生成 tasks、不写代码  
**Scale/Scope**: 单门店级业务系统，数百到数千商品及批次、几十名员工账号、长期保留订单和日志历史

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- Approved stack compliance: PASS。计划仅使用 Python + Flask、HTML/CSS/JS +
  Jinja2 + Bootstrap 5、SQL Server。
- RBAC enforcement: PASS。所有模块均以服务端 RBAC 为入口约束，角色覆盖管理员、
  收银员、仓储员、财务。
- Audit logging: PASS。所有关键状态变更均经 `SystemLogs` 留痕，尤其覆盖登录、
  权限调整、入库、上架、报废、结账、作废审批、备份与恢复。
- Batch traceability: PASS（带设计约束）。所有库存以批次为原子，销售、上架、
  报废、作废回滚都必须落到具体 `BatchID`；非销售库存动作通过结构化日志保持追踪。
- Transactional consistency: PASS。结账与审批通过单事务边界同时处理订单、库存、
  会员积分与日志。

**Post-design gate result**: PASS。未发现需要违反 constitution 的实现选择。

## Feasibility Analysis

### 技术可行性

- 不存在致命技术不可实现部分。登录鉴权、服务端渲染页面、批次库存管理、订单事务、
  QR 批次编码、Excel 报表导出、日志审计和在线帮助均可在既定技术栈内实现。
- “作废不等于真实退款”的澄清显著降低了集成复杂度，因为系统不需要接支付网关、
  对账回调或第三方退款状态同步。
- 促销引擎虽然存在多规则组合，但在“商品级促销唯一命中 + 会员折扣与商品级促销取优 +
  整单满减最后执行”的约束下，可以通过确定性规则流水线实现。

### 数据库设计冲突分析

- 不存在导致项目无法落地的致命数据库冲突，但存在 3 个必须在实现计划中约束的设计点：
- `OrderStatus` 的业务语义必须以 clarify 结论为准，即 `0=已完成`、
  `1=待作废审批`、`2=已作废`、`3=审批驳回`。任何示例数据或旧说明若与此冲突，
  均以澄清结果覆盖。
- `ProductBatches` 只有一个 `ShelfLocation` 字段，这意味着在当前表结构下，
  一个批次在任一时刻只维护一个“当前货架位置”。因此本期设计约束为：
  单批次单活跃货架位置；若发生转移，更新当前位置并在日志中保留历史轨迹。
  当前不新增独立货架位置表；页面通过区域、货架、层位选择器生成规范化
  `ShelfLocation` 文本，服务端按同一位置组件规则校验后再写入批次与日志。
- 当前显式核心表中没有独立的“库存流水表/入库记录表/报废记录表/作废申请表”。
  为满足追溯与审计，计划采用“业务主表 + 结构化 `SystemLogs`”组合来承载非销售
  动作历史。这不是致命问题，但会提高报表与追溯查询的实现复杂度。
- `PromotionStrategies` 的字段设计足以支持折扣、减免与受约束的买一送一，但
  “买一送一”的精确语义不能仅靠 `DiscountValue` 字段表达，因此需要在服务规则中
  固定其业务解释。

### 业务逻辑冲突分析

- 订单、库存、促销三者在当前澄清后不存在致命逻辑冲突。
- 库存侧冲突已通过以下规则解除：销售只扣减 `ShelfStock`，按商品编号加入购物车时
  采用“先到期先出”，订单明细必须保存实际 `BatchID`，审批通过作废时回滚原始批次。
- 数量侧边界已收紧为课程版本整数模型：土豆、面粉等按预包装商品处理，
  商品单位可以表达 `500g/瓶`、`30个/箱` 等包装规格，但必须由受控字段组合生成规范化文本；
  SQL 数量字段可保留 `DECIMAL(18,3)`，但业务层不开放小数输入。
- 订单侧冲突已通过状态机解除：仅允许“已完成 -> 待作废审批 -> 已作废/审批驳回”，
  并禁止重复提交待审批或已作废订单。
- 促销侧冲突已通过固定优先级解除：商品级促销先算，会员折扣与商品级促销二选一，
  最后再执行整单满减。

### 结论

整体结论为 **可实现，且不存在致命阻断项**。主要设计压力集中在库存追踪、事务边界、
促销规则解释和并发防护，而非基础技术可达性。

## System Architecture

### 架构风格

系统采用 **Flask 模块化单体架构**。前后端不拆分为独立 SPA 与 API 项目，而是以
一个统一的 Flask 应用承载：

- 服务端 RBAC、会话认证与业务事务控制
- Jinja2 页面渲染与 Bootstrap 5 交互界面
- 统一的数据访问层、服务层、日志与审计能力

这种结构更适合当前项目的约束：页面与业务逻辑耦合较强、事务一致性要求高、团队规模
有限、且不存在必须拆分为多服务的吞吐与集成压力。

### 模块划分与职责

| 模块 | 核心职责 | 主要读取 | 主要写入 |
|------|----------|----------|----------|
| Auth & Staff | 登录、登出、员工管理、角色校验、在职状态控制 | Staff | Staff, SystemLogs |
| Product & Batch | 商品档案、批次主数据、批次二维码、商品状态；不承载真实库存入库数量变更 | Products, ProductBatches | Products, ProductBatches, SystemLogs |
| Supplier | 供应商展示、修改、停用、受限删除 | Suppliers | Suppliers, SystemLogs |
| Member & Loyalty | 会员新增、查询、修改、删除限制、积分与等级 | Members | Members, SystemLogs |
| Inventory Operations | 对已有批次执行入库、入库回退、报废、库存位置来源校验 | Products, ProductBatches, Suppliers | ProductBatches, SystemLogs |
| Shelf Management | 上架、转移、下架、货架位置维护 | ProductBatches, Products | ProductBatches, SystemLogs |
| Promotion Engine | 会员等级、商品促销、整单满减、促销判定与折扣计算 | PromotionStrategies, Members, Products | PromotionStrategies, PromotionRelations |
| POS Checkout | 购物车、商品批次选择、会员绑定、结账 | Products, ProductBatches, Members, PromotionStrategies | Orders, OrderDetails, ProductBatches, Members, PromotionRelations, SystemLogs |
| Sales & Voiding | 销售流水查询、订单详情、作废申请、审批与回滚 | Orders, OrderDetails, Members, ProductBatches | Orders, ProductBatches, Members, SystemLogs |
| Alert & Traceability | 临期/低库存预警、批次生命周期查询 | ProductBatches, Orders, OrderDetails, SystemLogs | SystemLogs |
| Reporting | 销售、库存、供应商、批次维度报表与导出 | Orders, OrderDetails, ProductBatches, Suppliers, PromotionRelations, SystemLogs | SystemLogs |
| System & Help | 系统日志查询、独立数据库维护页备份恢复、在线帮助 | SystemLogs, HelpDoc | SystemLogs |

### 模块之间的数据流

1. **认证流**  
   员工登录后，`Auth & Staff` 将角色上下文写入会话，所有后续模块通过该会话上下文
   执行服务端 RBAC。

2. **收银流**  
   `POS Checkout` 读取 `Product & Batch` 的商品与批次信息、`Member & Loyalty`
   的会员信息、`Promotion Engine` 的促销规则，生成 `Orders`/`OrderDetails`，
   同时修改 `ProductBatches.ShelfStock`、`Members.Points` 并写入 `SystemLogs`。

3. **库存流**  
   `Inventory Operations` 和 `Shelf Management` 以 `ProductBatches` 为库存真值来源，
   在仓库库存和货架库存之间执行数量迁移或扣减，并通过 `SystemLogs` 留存结构化动作。

4. **作废流**  
   `Sales & Voiding` 读取历史订单与明细，按原始 `BatchID` 回退 `ShelfStock`，
   按原始订单积分结果回退 `Members.Points`，同时修改 `Orders.OrderStatus` 与报表口径。

5. **分析流**  
   `Alert & Traceability` 与 `Reporting` 聚合订单、库存、促销和日志数据形成预警、
   生命周期视图与导出结果，但不直接改写业务真值。

## Key Design Decisions

### 库存扣减与回滚机制

- **库存真值单位**：库存以 `BatchID` 为唯一业务原子，不允许只按商品编号扣减库存。
- **数量模型**：当前版本不支持称重/散装小数商品。所有销售数量、仓库库存、货架库存、
  入库、上架、下架、报废与作废回滚数量均按正整数校验。
- **商品单位模型**：`Products.Unit` 暂不拆表，继续存储规范化文本；新增/编辑页面通过规格数量、
  规格单位、包装单位等受控字段生成 `500g/瓶`、`30个/箱`、`袋` 等展示值，服务端再次校验。
- **库存位置模型**：`WarehouseStock` 表示仓库库存，`ShelfStock` 表示货架库存。
  销售只允许扣减 `ShelfStock`，入库只允许增加 `WarehouseStock`。
- **商品/批次/库存边界**：商品编辑只维护商品主信息；批次新增与编辑只维护批次主数据。
  普通商品编辑和普通批次编辑不得直接修改 `WarehouseStock` 或 `ShelfStock`；
  新批次默认库存为 0，真实到货必须通过入库登记写入 `stock.inbound` 日志。
- **上架机制**：上架本质是同一批次下的仓库库存向货架库存转移，同时更新当前货架位置。
- **暂存不可售机制**：当前表结构没有独立不可售库存字段，因此暂存不可售按
  `ShelfStock -> WarehouseStock` 迁移保存总库存，并通过 `SystemLogs` 元数据记录
  `held_unavailable`、原因、来源货位与不可售效果；POS 只销售 `ShelfStock`，重新销售必须经过明确上架。
- **按商品编号添加商品**：系统先筛选“可售、未过期、货架库存大于零”的候选批次，
  再按先到期先出排序选定默认批次；如有多个候选批次，可允许人工覆盖默认结果。
- **扫码添加商品**：扫码直接指定 `BatchID`，结账不得再次改写为其他批次。
- **回滚机制**：仅审批通过的整单作废才触发库存回滚；回滚必须基于原始
  `OrderDetails` 中的 `BatchID` 与数量，将库存回加到同一批次的 `ShelfStock`，
  不重新执行 FEFO。
- **非销售库存动作**：入库、入库回退、报废、下架、转移和后续库存校正等动作统一通过库存服务入口处理，
  以避免商品或批次主数据模块绕过一致性规则直接写库存字段。

### 订单状态机实现方式

- **状态集合**：`0=已完成`、`1=待作废审批`、`2=已作废`、`3=审批驳回`。
- **合法迁移**：
  - `已完成 -> 待作废审批`
  - `待作废审批 -> 已作废`
  - `待作废审批 -> 审批驳回`
- **非法迁移防护**：
  - `待作废审批` 不得再次提交作废申请
  - `已作废` 不得再次提交作废申请
  - 本项目不支持部分作废
- **业务语义**：
  - `已完成`：有效销售结果
  - `待作废审批`：保留原销售效果，等待管理员决策
  - `已作废`：业务撤销，库存与积分已回滚，不计入有效销售额
  - `审批驳回`：保留原销售效果，不回滚库存和积分

### 促销计算模型

- **规则流水线**：
  1. 先计算商品级促销
  2. 再比较会员折扣与商品级促销，二者不可叠加，取优惠更大者
  3. 最后在上一步结果基础上执行整单满减
- **商品级促销唯一命中**：同一商品、同一时刻只能应用一种商品级促销，避免重复折扣。
- **买一送一约束**：为避免与按重量销售冲突，买一送一只适用于按件销售且可按整数数量
  结算的商品行；对重量类商品使用折扣或减免策略而非买赠。
- **订单记录策略**：`PromotionRelations` 记录“订单与策略”的关联以及该策略在整单上的
  实际优惠金额。由于当前关系表没有 `OrderDetailID` 字段，商品级优惠在存储时需要按订单
  维度汇总到策略级金额。

## Risk Identification

| 风险 | 说明 | 影响 | 主要缓解措施 |
|------|------|------|--------------|
| 库存一致性风险 | 同一批次可能同时被结账、上架、下架、报废或作废回滚操作修改 | 高 | 所有批次扣减与回滚都必须在单事务内执行，并在提交前重新校验当前库存 |
| 并发更新风险 | 多个收银员或仓储员同时处理同一批次，可能导致超卖或覆盖写入 | 高 | 在事务中对目标批次行加锁；服务端以最终数据库值为准，不信任前端缓存 |
| 事务回滚风险 | 订单、库存、会员积分、日志若分散提交，容易产生部分成功 | 高 | 结账、作废审批、入库回退等关键动作必须使用统一事务边界 |
| 追溯能力不足风险 | 当前核心表缺少独立库存流水表，非销售动作历史查询复杂 | 中 | 采用结构化 `SystemLogs` 规范，统一记录 `BatchID`、动作类型、数量、来源单据与操作人 |
| 促销正确性风险 | 多种促销组合容易出现重复折扣或顺序错误 | 中 | 固化促销执行顺序，建立场景矩阵，先以服务规则统一再进入实现 |
| 货架位置表达风险 | `ProductBatches` 仅支持一个当前 `ShelfLocation` | 中 | 本期约束为“单批次单活跃货架位置”，`ShelfLocation` 由区域、货架、层位选择器生成规范化文本；如未来需要多货架分布或货位主数据，应扩展表结构 |
| 报表口径偏差风险 | 待审批、已作废、驳回三类订单若统计口径不清，财务报表会失真 | 中 | 明确只有 `已作废` 不计入有效销售额，`待作废审批` 与 `审批驳回` 保持原销售口径 |

## Project Structure

### Documentation (this feature)

```text
specs/001-supermarket-system/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── http-interface.md
└── tasks.md             # 本阶段不生成
```

### Source Code (repository root)

```text
app/
├── __init__.py
├── blueprints/
│   ├── auth/
│   ├── staff/
│   ├── pos/
│   ├── products/
│   ├── members/
│   ├── suppliers/
│   ├── inventory/
│   ├── promotions/
│   ├── sales/
│   ├── reports/
│   ├── system/
│   └── help/
├── services/
├── repositories/
├── models/
├── policies/
├── templates/
├── static/
└── utils/

tests/
├── unit/
├── integration/
└── contract/

sql/
docs/
specs/
```

**Structure Decision**: 采用单体 Flask 应用而非前后端分离。原因是 Jinja2 模板渲染、
RBAC、事务边界与数据库交互都强耦合在同一个业务进程中，单体结构更利于保证订单、
库存和积分的一致性，也更适合当前课程实验与单门店范围。

## Development Sequence

1. **数据库约束对齐与基础字典约定**
   明确状态枚举、日志结构化字段约定、促销类型语义、`ShelfLocation`
   单活跃位置约束，为后续所有模块提供统一口径。

2. **认证与 RBAC 基础能力**
   先完成员工登录、登出、角色校验、在职状态控制与权限拦截，因为后续所有模块都依赖
   统一的身份上下文。

3. **主数据模块**
   按依赖顺序完成员工、供应商、商品、批次、会员等主数据维护，因为库存、POS、促销、
   报表都要依赖这些基础对象。

4. **库存核心服务**
   优先实现入库、入库回退、上架、转移、下架、报废等库存真值写入逻辑，并统一批次、
   仓库库存、货架库存、日志记录的修改入口。

5. **促销引擎**
   在库存真值与商品/会员主数据稳定后，落地促销策略判定、会员等级规则和促销计算顺序，
   为 POS 结账提供确定性折扣结果。

6. **POS 结账**
   基于前面四层能力实现购物车、批次选择、会员绑定、结账事务、订单明细落批次、
   积分增加与日志记录。

7. **销售流水与作废审批**
   在订单生成稳定后实现订单查询、状态流转、整单作废审批与库存/积分回滚。

8. **预警、追溯与报表**
   基于已有订单、库存、促销和日志数据构建库存预警、批次生命周期视图以及报表导出。

9. **系统日志、备份恢复、在线帮助**
   最后完善系统运维能力、日志检索下载和帮助文档，因为它们依赖全局模块最终定型后的
   路由、操作类型和日志规范。

## Planned Artifacts

- `research.md`: 可行性与关键约束研究结论
- `data-model.md`: 核心实体、关系、校验规则、状态转换
- `contracts/http-interface.md`: 计划中的页面/接口合同
- `quickstart.md`: 面向开发与验收的场景验证路径

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| None | N/A | Constitution gates pass without exception |
