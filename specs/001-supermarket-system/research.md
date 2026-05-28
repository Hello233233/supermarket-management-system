# Research: 超市进销存管理系统

## Decision 1: 系统在当前约束下整体可实现

**Decision**: 采用既定技术栈实现当前 feature，不存在致命技术不可实现部分。  
**Rationale**: 登录鉴权、批次库存、促销判定、订单事务、日志审计、二维码生成、
Excel 导出都属于 Flask + SQL Server 的常规实现范围；作废不处理真实退款也消除了
外部支付集成阻断。  
**Alternatives considered**:  
- 引入第三方支付退款流程：超出当前范围，且不符合已澄清约束。  
- 拆分为多个服务分别处理库存、订单、促销：增加复杂度，不利于事务一致性。  

## Decision 2: 采用 Flask 模块化单体而非前后端分离

**Decision**: 以单一 Flask 应用承载页面、鉴权、事务控制和数据访问。  
**Rationale**: 本项目的关键复杂性不在富前端交互，而在订单、库存、积分和日志的
一致性。服务端渲染结构更利于保持 RBAC、事务边界和页面流程一致。  
**Alternatives considered**:  
- SPA + 后端 API：前后端边界更复杂，增加状态同步与权限泄漏风险。  
- 多服务拆分：不适合单门店、实验性项目范围。  

## Decision 3: 库存真值以批次为原子，非销售库存历史以结构化日志补足

**Decision**: 所有库存变更统一围绕 `ProductBatches` 进行，非销售库存动作通过结构化
`SystemLogs` 记录动作类型、BatchID、数量、来源单据与操作人。  
**Rationale**: 当前核心表清单中没有独立库存流水表，但需求又要求库存变更可追溯。
在不扩展核心表结构的前提下，`ProductBatches` 提供当前库存真值，`SystemLogs`
提供行为轨迹，是最现实的折中。  
**Alternatives considered**:  
- 新增库存流水表：从建模角度更理想，但与“严格遵循既定数据库结构”的约束冲突。  
- 仅依赖订单与批次表：无法覆盖入库、转移、报废、下架等非销售动作。  

## Decision 4: 单批次仅维护一个当前货架位置

**Decision**: 当前计划将 `ProductBatches.ShelfLocation` 解释为“该批次当前活跃货架位置”。  
**Rationale**: 既有结构只有一个 `ShelfLocation` 字段，不支持同一批次同时分布在多个货架。
因此本期设计约束为单批次单活跃货架位置，转移时更新当前位置并通过日志保留历史。  
**Alternatives considered**:  
- 允许一批次多货架分布：需要独立货架明细表支持。  
- 用文本拼接多个货架位置：查询、校验和库存一致性都不可控。  

## Decision 5: 订单状态采用固定四态状态机

**Decision**: `OrderStatus` 采用 `0=已完成`、`1=待作废审批`、`2=已作废`、
`3=审批驳回`，并只允许已澄清的状态迁移。  
**Rationale**: 订单状态是库存回滚、报表统计、日志审计和权限控制的共同基础，必须固定。
澄清后的四态模型足以覆盖当前范围且无退款网关依赖。  
**Alternatives considered**:  
- 继续沿用“已付/退款处理中/已退款”口径：与当前“业务作废而非真实退款”的定义冲突。  
- 增加更多中间态：当前范围无必要，会增加查询和状态管理复杂度。  

## Decision 6: 促销引擎使用确定性流水线

**Decision**: 促销执行顺序固定为“商品级促销 -> 会员折扣 -> 整单满减”，其中
会员折扣与商品级促销互斥取优。  
**Rationale**: 促销相关争议往往来自叠加顺序与重复优惠。采用固定流水线可以让 POS、
报表、作废回滚和日志都复用同一组规则。  
**Alternatives considered**:  
- 允许多商品级促销叠加：会显著放大校验难度和争议。  
- 让前端决定促销优先级：会破坏服务端一致性。  

## Decision 7: 买一送一采用受约束语义

**Decision**: 买一送一仅适用于按件售卖、可按整数数量计算的商品行；赠送规则由
`DiscountType=买赠` 的服务逻辑解释，不依赖 `DiscountValue` 单字段表达完整语义。  
**Rationale**: 当前课程版本已收紧为正整数数量模型，不支持称重或散装小数商品；买一送一继续
限定在可按整数数量计算的销售行，可以避免与包装规格文本产生业务歧义。
**Alternatives considered**:  
- 对称重商品也执行买一送一：业务语义不清且计算结果不可解释。  
- 通过单个 `DiscountValue` 表达复杂买赠规则：不足以表示全部约束。  

## Decision 8: 开发顺序以“数据库语义 -> 权限 -> 库存 -> 促销 -> POS”为主线

**Decision**: 实施顺序遵循先基础约束、再真值数据、再交易入口、最后分析与运维。  
**Rationale**: POS、作废审批、报表和预警都依赖统一的库存真值、状态机和权限模型。
若先做页面或报表，会导致后续大量返工。  
**Alternatives considered**:  
- 先做 POS 页面：会被库存和促销规则反复打断。  
- 先做报表：缺少稳定业务真值来源。  

## Decision 9: 数量整数化展示通过统一格式化函数实现

**Decision**: 新建 `app/services/common.py`，暴露 `format_quantity(value: Decimal) -> str`，
返回 `str(int(value))`。所有 service 的 JSON 序列化和模板上下文构建统一调用此函数，
替换分散的 `f"{value:.3f}"`。前端模板删除 `"%.3f"|format`，改为直接 `{{ var }}`。

**Rationale**: 业务层已通过 `StockService._normalize()` 和 `CheckoutService._aggregate_items()`
保证数量为整数，`int()` 转换安全且精确。集中化管理避免未来新增 service 时重复犯错。

**Alternatives considered**:
- 在 ORM 模型层添加 `@property` 返回 int: 侵入数据模型，且 ORM 延迟加载时行为不一致
- 修改 `Decimal.__str__` 全局行为: 影响所有 Decimal 字段（价格、积分），不精确
- 只在模板层处理: 无法解决 JSON API 返回值中的小数尾数问题
