# Data Model: 超市进销存管理系统

## Modeling Principles

- 以 `BatchID` 为库存与销售的最小可追踪原子。
- `WarehouseStock` 与 `ShelfStock` 是同一批次在两个业务位置上的数量真值。
- 当前 SQL 结构没有独立“不可售库存”字段；暂存不可售数量从 `ShelfStock` 移回 `WarehouseStock`，并通过结构化 `SystemLogs` 记录 `held_unavailable` 状态、原因和来源货位。
- 入库、上架、转移、下架/暂存、报废、入库回退、销售、作废回滚和后续库存校正都必须通过明确的业务动作改变库存，并写入可追踪的结构化日志。
- 有历史业务记录的主数据实体不得物理删除，应通过状态字段停用。
- 当前课程版本最终不支持称重或散装小数数量商品；所有销售数量、库存数量和库存动作数量按正整数处理，并在 Phase 22 将相关数量列收口为 `INT`。
- 金额、价格、采购价、优惠金额、折扣率和门槛金额仍保留 `DECIMAL` 语义；数量整数化不得误改财务金额类字段。
- `Products.Unit` 仍保存文本，但必须是由受控单位组件生成的规范化展示值，例如 `500g/瓶`、`30个/箱`、`袋`。该文本描述每个整数销售单位的包装规格，不代表可按 0.5 瓶、0.25 箱等小数数量销售。
- Phase 22 不修改 `DATETIME2` 精度；`DATETIME2` 列继续保留数据库层小数秒存储能力。应用层按业务语义控制写入和展示精度：促销配置时间写入秒级，永久促销使用 `IsPermanent=1` 且 `EndTime=NULL`，销售业务时间未来写入秒级，系统日志/审计/追溯保留小数秒写库能力；所有用户可见 `datetime` 输出必须经过统一格式化 helper，不得裸输出 `datetime.isoformat()`。

## Core Entities

### Staff

| 字段 | 说明 | 约束 |
|------|------|------|
| StaffID | 工号 | 主键，唯一 |
| StaffName | 员工姓名 | 必填 |
| StaffAuth | 角色 | 0 管理员 / 1 收银员 / 2 仓储员 / 3 财务 |
| Account | 登录账号 | 唯一 |
| Password | 密码哈希 | 不存明文 |
| EmploymentStatus | 在职状态 | 0 离职 / 1 在职 |
| StaffPhone | 员工手机号 | 可校验唯一或业务唯一 |

**关系**:
- `Staff` 1:N `Orders`
- `Staff` 1:N `SystemLogs`

**状态规则**:
- 离职员工不得登录
- 权限修改与在职状态变更必须记录日志

### Suppliers

| 字段 | 说明 | 约束 |
|------|------|------|
| SupplierID | 供应商编号 | 主键 |
| CompanyName | 公司名称 | 必填 |
| ContactPerson | 联系人 | 必填 |
| ContactPhone | 联系电话 | 必填 |
| BusinessStatus | 经营状态 | 0 营运 / 1 停用 |
| Address | 地址 | 可为空但建议完整 |

**关系**:
- `Suppliers` 1:N `Products`

**状态规则**:
- 停用供应商不可参与新入库
- 有历史进货记录的供应商不得物理删除

### Products

| 字段 | 说明 | 约束 |
|------|------|------|
| ProductID | 商品编号 | 主键 |
| SupplierID | 供应商编号 | 外键 -> `Suppliers` |
| ProductName | 商品名称 | 必填 |
| Unit | 零售单位/包装规格 | 必填；保存规范化文本，如 `500g/瓶`、`30个/箱`、`袋`，不得自由手写非规范表述 |
| RetailPrice | 零售价 | >= 0 |
| ProductStatus | 商品状态 | 0 在售 / 1 下架或停用 |
| Category | 分类 | 必填 |

**关系**:
- `Products` 1:N `ProductBatches`
- `Products` 1:N `PromotionStrategies`

**状态规则**:
- 下架商品不得新增销售
- 有历史销售或库存记录的商品不得物理删除
- 商品单位必须由规格数量、规格单位、包装单位等受控字段组合并规范化后保存；不得保存 `30个每箱`、`30/箱`、`三十个每盒` 等自由文本变体

### ProductBatches

| 字段 | 说明 | 约束 |
|------|------|------|
| BatchID | 批次编号 | 主键 |
| ProductID | 商品编号 | 外键 -> `Products` |
| ManufactureDate | 生产日期 | <= ExpiryDate |
| ExpiryDate | 到期日期 | >= ManufactureDate |
| PurchasePrice | 进货单价 | >= 0 |
| WarehouseStock | 仓库库存 | `INT NOT NULL`，>= 0 |
| ShelfStock | 货架库存 | `INT NOT NULL`，>= 0 |
| ShelfLocation | 当前货架位置 | 单批次仅一个活跃位置 |
| BatchStatus | 批次状态 | `SMALLINT NOT NULL DEFAULT 1 CHECK (BatchStatus IN (0,1))`；1=活跃，0=已完结/已归档 |

**关系**:
- `ProductBatches` 1:N `OrderDetails`

**核心规则**:
- 销售只扣减 `ShelfStock`
- 入库只增加 `WarehouseStock`
- 上架是 `WarehouseStock -> ShelfStock` 的批次内转移
- 暂存不可售是 `ShelfStock -> WarehouseStock` 的批次内转移，并以日志元数据标识不可售效果；它不同于报废，不减少总库存
- 作废回滚返回原始 `BatchID` 的 `ShelfStock`
- 销售、入库、上架、下架、报废、作废回滚涉及的数量均必须为正整数
- 新增批次只创建批次主数据，`WarehouseStock` 与 `ShelfStock` 默认均为 0；真实到货数量必须通过入库登记增加 `WarehouseStock`
- 普通批次编辑不得直接修改 `WarehouseStock`、`ShelfStock` 或 `ShelfLocation`；`ShelfLocation` 是当前货架作业结果，只能通过上架、货架转移、下架/清空货架库存等库存作业变更并写入结构化日志；如未来需要管理员库存校正，必须走独立库存校正动作并写入审计日志
- 过期、下架或无 `ShelfStock` 的批次不得参与结账
- 仅 `WarehouseStock + ShelfStock = 0` 的活跃批次允许归档；归档只设置 `BatchStatus=0`，不删除批次主数据和历史记录
- 已归档批次默认从商品批次列表、库存报表、预警、入库/报废下拉、货架工作台和 POS 可售批次候选中隐藏，但追溯仍可按 `BatchID` 查询
- 已归档批次不得参与入库、入库回退、报废、上架、转移、下架、销售或作废回滚等库存写入

### Members

| 字段 | 说明 | 约束 |
|------|------|------|
| MemberID | 会员编号 | 主键 |
| MemberName | 会员姓名 | 必填 |
| Birthday | 生日 | 可选 |
| MemberPhone | 手机号 | 业务唯一 |
| Points | 积分值 | >= 0，若业务允许负数需另行说明 |
| MemberLevel | 会员等级 | 由积分区间或配置决定 |

**关系**:
- `Members` 1:N `Orders`

**状态规则**:
- 有消费记录的会员不得删除
- 会员信息变更不得影响历史订单原始结果

### Orders

| 字段 | 说明 | 约束 |
|------|------|------|
| OrderID | 流水号 | 主键 |
| StaffID | 收银员工号 | 外键 -> `Staff` |
| MemberID | 会员编号 | 可空，外键 -> `Members` |
| TotalAmount | 原始总金额 | >= 0 |
| ActualAmount | 实付金额 | >= 0 |
| TransactionTime | 交易时间 | 必填；未来新生成销售业务时间写入秒级精度；历史小数秒记录保留 |
| OrderStatus | 订单状态 | 0 已完成 / 1 待作废审批 / 2 已作废 / 3 审批驳回 |

**关系**:
- `Orders` 1:N `OrderDetails`
- `Orders` 1:N `PromotionRelations`

**状态迁移**:
- `已完成 -> 待作废审批`
- `待作废审批 -> 已作废`
- `待作废审批 -> 审批驳回`

**业务规则**:
- 本项目仅支持整单作废
- `已作废` 不计入有效销售额
- `审批驳回` 保持原销售效果
- 销售列表、销售报表、销售导出和销售 JSON 的用户可见交易时间统一显示到秒
- 按日期筛选销售记录时使用半开区间 `>= 当天 00:00:00` 且 `< 次日 00:00:00`，不得使用 `23:59:59.999999` 作为结束边界；该筛选必须覆盖历史已有小数秒记录

### OrderDetails

| 字段 | 说明 | 约束 |
|------|------|------|
| OrderDetailID | 订单明细编号 | 主键 |
| OrderID | 流水号 | 外键 -> `Orders` |
| BatchID | 批次编号 | 外键 -> `ProductBatches` |
| Quantity | 销售数量 | `INT NOT NULL`，> 0 |
| SalesPrice | 销售单价 | >= 0 |

**核心规则**:
- 订单明细必须落到实际 `BatchID`
- 按商品编号加入购物车时，系统默认按先到期先出选择批次
- 扫码时直接指定 `BatchID`
- 当前版本不支持同一销售行按称重小数拆分批次；土豆、面粉等按预包装盒/袋/包作为离散商品销售

### PromotionStrategies

| 字段 | 说明 | 约束 |
|------|------|------|
| StrategyID | 策略编号 | 主键 |
| StrategyName | 策略名称 | 必填 |
| DiscountType | 折扣类型 | 至少支持 折扣 / 减免 / 买赠 |
| DiscountValue | 折扣数值 | 对买赠可忽略或按约定解释 |
| ThresholdAmount | 门槛金额 | 整单满减使用；买赠类型下固定归一化为 0，表示金额门槛不适用 |
| MemberLevelReq | 会员等级要求 | 可为空 |
| StartTime | 生效开始时间 | 必填 |
| EndTime | 生效结束时间 | nullable；非永久促销必填且 >= StartTime；日期型结束时间写入当天 `23:59:59` |
| IsPermanent | 是否永久生效 | `BIT NOT NULL DEFAULT 0`；永久促销必须为 1 且 `EndTime IS NULL` |
| Status | 状态 | 0 失效 / 1 生效 |
| Remarks | 备注 | 承载额外业务说明 |
| ProductID | 商品编号 | 可空，指向商品级促销范围 |

**核心规则**:
- 同一商品同一时刻只允许命中一种商品级促销
- 整单满减可与商品级促销共存
- 会员折扣与商品级促销不可叠加，取优惠更大者
- 买一送一仅适用于按件计数的商品行
- 永久生效通过 `IsPermanent=1` 且 `EndTime=NULL` 表达，不得再使用 `9999-12-31` 或其他远期日期哨兵值。
- 非永久促销通过 `IsPermanent=0` 且 `EndTime IS NOT NULL` 表达；取消永久生效后若未提交有效 `EndTime`，应用层必须返回校验错误。
- `PromotionStrategies` 必须具备约束：`(IsPermanent = 1 AND EndTime IS NULL) OR (IsPermanent = 0 AND EndTime IS NOT NULL AND EndTime >= StartTime)`。
- `StartTime` 始终是真实开始时间；永久生效不得读取、改写或放宽 `StartTime`。
- 新增和编辑促销策略时，`StartTime` 不得超过今天后推 1 年。
- 促销策略不得使用 `time.max`、`23:59:59.999999` 或 `9999-12-31` 哨兵表达结束日；列表、详情、编辑页和 JSON API 不展示小数秒。
- `Status` 仍只表达数据库启停标记：`Status=1` 表示启用配置，`Status=0` 表示停用配置。列表页业务展示状态按顺序派生：`inactive`（停用）、`not_started`（未来开始）、`permanent-active`（永久且已开始）、`expired`（已过期）、`active`（普通启用）。状态筛选支持全部、启用、停用、已过期、未生效，其中启用筛选包含 `active` 和 `permanent-active`。
- 列表页“仅看永久生效”筛选使用 `IsPermanent=1` 判断，复选框点击后应立即应用或取消筛选。

### PromotionRelations

| 字段 | 说明 | 约束 |
|------|------|------|
| RelationID | 关联编号 | 主键 |
| OrderID | 流水号 | 外键 -> `Orders` |
| StrategyID | 策略编号 | 外键 -> `PromotionStrategies` |
| DiscountAmount | 本订单该策略优惠金额 | >= 0 |

**核心规则**:
- 记录粒度为“订单-策略”
- 同一策略在单笔订单中的优惠额按订单维度汇总

### SystemLogs

| 字段 | 说明 | 约束 |
|------|------|------|
| LogID | 日志编号 | 主键 |
| StaffID | 操作员工号 | 外键 -> `Staff` |
| OperationType | 操作类型 | 必填，建议标准化枚举 |
| OperationDescription | 操作描述 | 必填，建议结构化文本 |
| OperationTime | 操作时间 | 必填；保留 `DATETIME2` 小数秒写库能力 |

**核心规则**:
- 关键业务操作必须留痕
- 库存相关日志至少应包含 `BatchID`、数量变化、来源单据、动作类型、结果
- 系统日志、审计日志和追溯记录不批量清理历史小数秒；页面展示到小数点后 2 位，导出展示到小数点后 5 位。

### HelpDoc

| 字段 | 说明 | 约束 |
|------|------|------|
| ModuleFileName | 模块路由名或文件名 | 主键 |
| HelpTitle | 帮助标题 | 必填 |
| HelpContent | 帮助内容 | 必填 |

**核心规则**:
- 同一路由可根据角色呈现不同提示重点

## Key Relationships

- `Staff -> Orders -> OrderDetails -> ProductBatches -> Products`
- `Members -> Orders`
- `Products -> ProductBatches`
- `Suppliers -> Products`
- `PromotionStrategies -> PromotionRelations -> Orders`
- `Staff -> SystemLogs`

## Derived Domain Concepts

### CartLine

运行时购物车对象，不是数据库表。应至少包含：

- `ProductID`
- `BatchID`
- `Quantity`
- `RetailPrice`
- `AppliedPromotion`
- `DiscountAmount`

### StockMutationEvent

库存动作的业务事件，不一定是独立表，但必须能被追踪。至少应描述：

- 动作类型：入库、入库回退、上架、转移、下架、报废、销售、作废回滚
- 目标批次：`BatchID`
- 来源位置与目标位置
- 数量变化
- 关联单据编号
- 操作人

### VoidReview

订单作废审批的业务上下文，至少包含：

- 目标订单
- 当前状态
- 审批结果
- 库存回滚明细
- 积分回滚明细
- 审批日志

## State Summary

- `EmploymentStatus`: 在职 / 离职
- `BusinessStatus`: 营运 / 停用
- `ProductStatus`: 在售 / 下架或停用
- `BatchStatus`: 活跃 / 已完结归档
- `OrderStatus`: 已完成 / 待作废审批 / 已作废 / 审批驳回
- `PromotionStrategies.Status`: 生效 / 失效
- `PromotionBusinessStatus`: inactive / not_started / permanent-active / expired / active
