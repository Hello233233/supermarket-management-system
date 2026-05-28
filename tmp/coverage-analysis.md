# 超市管理系统 — 全覆盖种子数据维度分析

> **用途**: 为编写一份"中等量级、覆盖全部约束情况"的 SQL INSERT 种子脚本提供分析基础。
> **范围**: 除 HelpDoc（由 004_helpdoc_seed.sql 覆盖）外的 10 张核心业务表。
> **约束来源**: 数据库 DDL CHECK/FK/UNIQUE + SQLAlchemy 模型列定义 + 后端服务验证规则 + 前端表单控件限制。
> **命名策略**: 全部使用生产环境真实 ID 格式（见各表 ID 生成模式）。

---

## 全局数据一致性规则

这些规则必须在所有表的数据间同时成立：

| # | 规则 | 来源 |
|---|------|------|
| R1 | 所有 FK 引用必须存在于被引用表 | DDL FOREIGN KEY |
| R2 | `Orders.TotalAmount = SUM(OrderDetails.Quantity × OrderDetails.SalesPrice)` 对该订单 | 业务语义 |
| R3 | `Orders.ActualAmount = TotalAmount - SUM(PromotionRelations.DiscountAmount)` 对该订单 | 业务语义 |
| R4 | `ManufactureDate ≤ ExpiryDate` | CK_ProductBatches_DateOrder |
| R5 | `WarehouseStock ≥ 0 AND ShelfStock ≥ 0` | CK_ProductBatches_Stocks |
| R6 | `Quantity > 0` (OrderDetails) | CK_OrderDetails_QuantityAndPrice |
| R7 | `RetailPrice ≥ 0, PurchasePrice ≥ 0, SalesPrice ≥ 0, DiscountAmount ≥ 0` | 各 CHECK 约束 |
| R8 | `Points ≥ 0` (Members) | CK_Members_Points |
| R9 | `Staff.Account` UNIQUE, `Members.MemberPhone` UNIQUE | DDL UNIQUE |
| R10 | PromotionStrategies: `IsPermanent=1 ⟹ EndTime IS NULL`; `IsPermanent=0 ⟹ EndTime IS NOT NULL AND EndTime ≥ StartTime` | CK_PromotionStrategies_IsPermanent_EndTime |
| R11 | `StartTime` 不超过今天+1年（前端DatePicker max） | promotion_admin_service + 前端 |

---

## 1. Staff（员工）

### 当前生产 ID 格式
`M` + 自增数字（最小4位），从 M1001 起，**全局不重置**。

### 推荐种子 ID
`M1001` ~ `M1010`

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **StaffAuth** | 0=管理员 | 2人 | 至少1人是 EmploymentStatus=1（系统须保留≥1活跃管理员） |
| | 1=收银员 | 2人 | |
| | 2=仓库员 | 2人 | |
| | 3=财务 | 2人 | |
| **EmploymentStatus** | 1=Active | 6人 | 大多数 |
| | 0=Inactive | 2人 | 离职员工，分布在非管理员角色 |
| **StaffPhone** | 有值（11位手机号） | 7人 | 格式仅 `0123456789+-() ` 字符，≤20字符 |
| | NULL | 1人 | |
| **Account** | 拼音/英文 | 8人 | 全部唯一，≤50字符 |
| **Password** | scrypt hash | 8人 | 使用 Werkzeug generate_password_hash，明文长度≥8 |

### 覆盖要点
- 4种角色 × 各2人 = 8人
- 离职员工放在 Cashier 和 Warehouse（不能是仅剩的管理员）
- 至少1个 Admin 是 Active（满足"系统至少1个活跃管理员"约束）
- 可以安排1个 Inactive 的 Admin（只要有另一个 Active Admin）

---

## 2. Suppliers（供应商）

### 当前生产 ID 格式
默认前缀 `SUP` + 自增数字（最小4位），**用户可自定义**。系统自动取已有最大编号的同前缀值+1。

### 推荐种子 ID
`SUP0001` ~ `SUP0006`

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **BusinessStatus** | 0=Active | 4家 | 正常合作的供应商 |
| | 1=Disabled | 2家 | 已停用 |
| **Address** | 有值 | 5家 | 含省市区街道信息 |
| | NULL | 1家 | |
| **供应商类型（隐含）** | 乳制品/生鲜 | 1家 | 如"内蒙古XX乳业股份有限公司" |
| | 烘焙食品 | 1家 | 如"上海XX面包食品有限公司" |
| | 饮料/水 | 1家 | 如"广东XX饮料有限公司" |
| | 日化/日用 | 1家 | 如"江苏XX日化有限公司" |
| | 粮油调味 | 1家 | 如"中粮XX粮油有限公司" |
| | 休闲零食 | 1家 | 如"福建XX食品有限公司" |

### 覆盖要点
- 4家 Active 供应商覆盖不同行业
- 2家 Disabled 供应商：其中1家有历史商品（供应商停用前创建的商品仍可保留），1家完全没有商品（彻底停用）
- **注意**：后端 product_service 拒绝为 Disabled 供应商创建新产品。种子中 Disabled 供应商的产品只能作为"历史遗留"存在，如果直接 INSERT 则 DB 层允许。为体现真实场景，安排1个下架商品挂在 Disabled 供应商下。

---

## 3. Products（商品）

### 当前生产 ID 格式
`PRD` + `YYYYMMDD` + 4位自增序号（每日重置）。

### 推荐种子 ID
`PRD20260501xxxx` ~ `PRD20260519xxxx`（分布在5月不同日期）

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **ProductStatus** | 0=Active | 12-14个 | 正常销售中 |
| | 1=Inactive | 3-4个 | 已下架 |
| **Category（自由文本）** | 乳制品 | 2个 | 纯牛奶、酸奶 |
| | 烘焙食品 | 2个 | 全麦面包、吐司 |
| | 饮料 | 2个 | 矿泉水、果汁/茶 |
| | 日用品 | 2个 | 抽纸、洗洁精 |
| | 粮油调味 | 2个 | 大米、食用油 |
| | 休闲零食 | 2个 | 巧克力、饼干 |
| | 方便食品 | 2个 | 方便面、火腿肠 |
| | 冷冻食品 | 1-2个 | 速冻水饺 |
| | 酒水 | 1个 | 啤酒 |
| **Unit** | `250ml/盒` | 1个 | 规格+包装 复合格式 |
| | `500ml/瓶` | 1个 | |
| | `500g/桶` | 1个 | |
| | `5kg/袋` | 1个 | |
| | `袋` | 1个 | 纯包装格式 |
| | `盒` | 1个 | |
| | `瓶` | 1个 | |
| | `30个/箱` | 1个 | |
| | `100g/盒` | 1个 | |
| | `1.5L/瓶` | 1个 | |
| | `罐` | 1个 | |
| **RetailPrice** | <5元 | 3-4个 | 低价（水、小零食） |
| | 5-20元 | 5-6个 | 中价（牛奶、面包、方便面） |
| | 20-60元 | 3-4个 | 中高价（大米、油、纸箱） |
| | >60元 | 1-2个 | 高价 |
| **供应商分布** | Active 供应商 | 13-15个 | 大多数商品 |
| | Disabled 供应商 | 1-2个 | 历史遗留，标记为 Inactive |

### 覆盖要点
- 至少16个商品覆盖8+品类，每品类≥2个
- 3个已下架商品（ProductStatus=1）：可以是季节商品、停产商品、或挂在 Disabled 供应商下的历史商品
- Unit 格式必须符合正则 `^(?:([1-9]\d*)(g|kg|ml|L|个|片|支)/)?(瓶|箱|袋|盒|包|个|件|罐|杯|桶)$`
- RetailPrice 覆盖从1元到100+元的范围

---

## 4. ProductBatches（商品批次）

### 当前生产 ID 格式
`BAT` + `YYYYMMDD` + 4位自增序号（每日重置）。

### 推荐种子 ID
`BAT20260501xxxx` ~ `BAT20260519xxxx`

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **BatchStatus** | 1=Active | 20-25个 | 正常可操作的批次 |
| | 0=Archived | 3-4个 | 已归档（零库存后归档） |
| **库存分布** | 仅仓库有货 (W>0, S=0) | 3个 | 尚未上架 |
| | 仅货架有货 (W=0, S>0) | 4个 | 全部上架完毕 |
| | 双库存 (W>0, S>0) | 9-12个 | 正常状态 |
| | 零库存 (W=0, S=0) | 3-4个 | 售罄/已归档 |
| **日期状态（相对于2026-05-19）** | 已过期 (ExpiryDate < 2026-05-19) | 2-3个 | 可能是临期未售完 |
| | 临期 (ExpiryDate 在7天内) | 2-3个 | 需促销处理 |
| | 正常效期 (ExpiryDate > 1个月) | 12-15个 | |
| | 远效期 (ExpiryDate > 1年) | 3-4个 | 如矿泉水、纸巾 |
| | 边界: MfgDate = ExpiryDate（当天生产当天到期） | 1个 | 测试日期约束边界 |
| **ShelfLocation** | 有货架位（如 `A-03-02`） | 15-18个 | 格式 `[A-Z]-\d{2}-\d{2}`，区域∈{A,B,C,D,H,R,S}，架号01-30，层01-07 |
| | NULL | 6-8个 | 未上架或仅仓库有货 |
| **同商品多批次** | 同一 ProductID 2-3个不同批次 | 3-4组 | FEFO 出库验证 |
| **PurchasePrice** | 同商品不同批次进价不同 | 2组 | 体现采购价波动 |

### 覆盖要点
- 每个 Active 商品至少1-2个批次
- Inactive 商品也保留1个批次（已过期 + 零库存 + Archived）
- 注意归档前置条件：total_stock = 0 且 batch_status = 1 → 可归档为 batch_status = 0
- ShelfLocation 必须匹配格式：区域 A/B/C/D/H/R/S，货架号 01-30，层 01-07
- 零库存+已过期 → 可归档；已过期但仍有库存 → 不可归档（仍为 Active 但已过期）

---

## 5. Members（会员）

### 当前生产 ID 格式
`VIP` + `YYYYMMDD` + 4位自增序号（每日重置）。

### 推荐种子 ID
`VIP20260501xxxx` ~ `VIP20260519xxxx`

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **MemberLevel** | standard（积分 0-199） | 2人 | 含1个0积分新会员 |
| | bronze（积分 200-499） | 2人 | 含1个边界值200 |
| | silver（积分 500-999） | 2人 | 含1个边界值500 |
| | gold（积分 1000-2999） | 2人 | |
| | platinum（积分 3000-5999） | 2人 | |
| | diamond（积分 ≥6000） | 2人 | |
| **Birthday** | 有值（不大于今天） | 10人 | 前端 max=today |
| | NULL | 2人 | |
| **Points 边界** | =0.00 | 1人 | 刚注册 |
| | 恰好=199.00（standard上限） | 1人 | |
| | 恰好=200.00（bronze门槛） | 1人 | |
| | 恰好=500.00（silver门槛） | 1人 | |
| | 恰好=1000.00（gold门槛） | 1人 | |
| | 恰好=3000.00（platinum门槛） | 1人 | |
| | 恰好=6000.00（diamond门槛） | 1人 | |
| | 远高于门槛 | 5人 | 如 8888.88 |
| **MemberPhone** | 11位手机号 | 12人 | 全部唯一，格式数字 |

### 覆盖要点
- 共12人，6个等级 × 各2人
- 积分可以手动设置（种子绕过自动计算），但要确保积分与等级的逻辑对应关系合理（或故意设置不一致的数来测试自动修正场景——但纯种子数据建议保持一致）
- 积分可以带小数（DECIMAL(18,2)）
- Birthday 不能有未来日期

---

## 6. Orders（订单）

### 当前生产 ID 格式
`ORD` + `YYYYMMDD` + 4位自增序号（每日重置）。

### 推荐种子 ID
`ORD20260501xxxx` ~ `ORD20260519xxxx`

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **OrderStatus** | 0=Completed | 4-5单 | 正常完成 |
| | 1=PendingVoid | 2-3单 | 待审批作废 |
| | 2=Voided | 2-3单 | 已作废（库存已回滚） |
| | 3=VoidRejected | 2单 | 作废被驳回 |
| **MemberID** | 有会员 | 8-10单 | 大部分 |
| | NULL（散客） | 2-3单 | 无会员的现金交易 |
| **StaffID** | 收银员1 | 5-6单 | 主要操作人 |
| | 收银员2 | 3-4单 | 分担 |
| | 其他角色 | 1-2单 | 特殊情况 |
| **订单行数** | 1个明细 | 3-4单 | 单品购买 |
| | 2-3个明细 | 4-5单 | 正常 |
| | 4-5个明细 | 2-3单 | 大单 |
| **使用促销** | 无促销 | 4-5单 | |
| | 单一促销 | 3-4单 | |
| | 多个促销叠加 | 2-3单 | 一张单同时用折扣+满减 |
| **金额验证** | TotalAmount 与明细一致 | 全部 | 强制性规则 |
| | ActualAmount 与折扣一致 | 全部 | 强制性规则 |
| **TransactionTime** | 分散在5月1-19日 | — | 覆盖多日 |

### 订单金额验证说明
```
TotalAmount   = Σ(line.Quantity × line.SalesPrice)
ActualAmount  = TotalAmount - Σ(rel.DiscountAmount)
```
且 `TotalAmount ≥ 0`, `ActualAmount ≥ 0`, 不允许 ActualAmount > TotalAmount。

### 状态转换约束
```
COMPLETED(0) → PENDING_VOID(1) → VOIDED(2)
                               → VOID_REJECTED(3)
VOIDED(2)     → (终止)
VOID_REJECTED(3) → (终止)
```
违反此流程的数据会被 order_state_machine 拒绝。

---

## 7. OrderDetails（订单明细）

### ID 格式
`BIGINT IDENTITY(1,1)` — 数据库自动生成，种子脚本不指定。

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **Quantity** | =1 | 12-15行 | 单品买1件 |
| | 2-5 | 10-12行 | 正常多件 |
| | ≥6 | 3-4行 | 批量购买 |
| **SalesPrice** | =Product.RetailPrice | 大多数 | 按零售价销售 |
| | ≠Product.RetailPrice | 2-3行 | 降价销售/促销价（历史原因） |
| **跨订单批次** | 同一 BatchID 出现在多个 OrderID | 3-4组 | 同一批货多次售出 |
| **同订单多行** | 同一 OrderID 多个 Detail | 见 Orders | |
| **关联 OrderStatus** | Completed 订单的明细 | 较多 | |
| | PendingVoid 订单的明细 | 有 | |
| | Voided 订单的明细 | 有 | 库存已在 Void 时回滚 |
| | VoidRejected 订单的明细 | 有 | 库存未回滚 |

---

## 8. PromotionStrategies（促销策略）

### 当前生产 ID 格式
`DIS` + `YYYY` + `-` + 2位自增序号（每年重置，最多99个）。

### 推荐种子 ID
`DIS2026-01` ~ `DIS2026-15`

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **DiscountType** | `discount`（百分比折扣） | 4-5个 | 含单品折扣、会员折扣 |
| | `reduction`（满减） | 3-4个 | 含不同门槛 |
| | `bogo`（买赠） | 3个 | 必须指定 ProductID |
| **Status** | 1=Active | 10-12个 | |
| | 0=Inactive | 2-3个 | 被手动停用 |
| **IsPermanent** | 1=永久生效 (EndTime=NULL) | 3-4个 | |
| | 0=临时 (EndTime有值) | 9-11个 | |
| **时间状态** | 未开始 (StartTime在未来) | 1-2个 | 预约型促销 |
| | 进行中 (StartTime≤now，EndTime≥now或永久) | 8-10个 | |
| | 已过期 (EndTime < now，非永久) | 2个 | 但 Status 保持为1 |
| **ProductID** | 指定商品（单品促销） | 6-8个 | bogo必须指定 |
| | NULL（整单/等级促销） | 5-6个 | |
| **MemberLevelReq** | NULL（不限等级） | 7-9个 | |
| | bronze | 1个 | |
| | silver | 1个 | |
| | gold | 1个 | |
| | platinum | 1个 | |
| | diamond | 1个 | |
| **ThresholdAmount** | NULL或0（无门槛） | 6-8个 | bogo强制无门槛 |
| | >0（有门槛） | 5-6个 | reduction必须有门槛 |
| **DiscountValue** | discount: 0.05~0.30 | 4-5个 | 存储为小数（0.05=5%，0.30=30%），UI中显示为5-30 |
| | reduction: 5.00~20.00 | 3-4个 | 满减金额 |
| | bogo: NULL | 3个 | bogo 强制 NULL |

### critical 跨字段约束（来自 promotion_admin_service._validate）

| # | 规则 | 违反后果 |
|---|------|---------|
| P1 | BOGO **必须**指定 ProductID | ValidationError |
| P2 | REDUCTION **必须**有 ThresholdAmount > 0 | ValidationError |
| P3 | DISCOUNT 无 ProductID 且无 MemberLevelReq 时，ThresholdAmount > 0 | ValidationError |
| P4 | DISCOUNT/REDUCTION 的 DiscountValue 必须 > 0 | ValidationError |
| P5 | DISCOUNT 的 DiscountValue 必须在 (0, 1] 之间（即 1%-100%） | ValidationError |
| P6 | 非永久促销 EndTime 必须 ≥ StartTime | DB CHECK 约束 |
| P7 | StartTime ≤ 今天+1年 | 前端/后端双验证 |
| P8 | 至少需满足 ProductID / MemberLevelReq / ThresholdAmount 三者之一 | ValidationError |

---

## 9. PromotionRelations（促销关联）

### ID 格式
`BIGINT IDENTITY(1,1)` — 数据库自动生成，种子脚本不指定。

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **单订单多策略** | 同一 OrderID 关联多个 StrategyID | 2-3组 | 叠加促销 |
| **DiscountAmount** | 小金额 (1-10元) | 5-6条 | |
| | 中金额 (10-50元) | 3-4条 | |
| | 含BOGO（免一件价格） | 2-3条 | |
| **折扣金额一致性** | DiscountAmount ≤ TotalAmount（该订单） | 全部 | 不允许折扣超过总价 |

---

## 10. SystemLogs（系统日志）

### ID 格式
`BIGINT IDENTITY(1,1)` — 数据库自动生成，种子脚本不指定。

### 维度覆盖矩阵

| 维度 | 取值 | 种子数量 | 说明 |
|------|------|---------|------|
| **OperationType** | `stock.inbound` | 2条 | 入库 |
| | `stock.putaway` | 2条 | 上架 |
| | `stock.sale` | 2条 | 销售出库 |
| | `stock.scrap` | 1条 | 报废 |
| | `stock.rollback_sale` | 1条 | 作废回滚 |
| | `checkout.complete` | 2条 | 结账完成 |
| | `points.accrue` | 2条 | 积分累计 |
| | `promotion.create` | 1条 | 创建促销 |
| | `void.request` | 1条 | 作废申请 |
| | `void.approve` | 1条 | 作废批准 |
| | `void.reject` | 1条 | 作废驳回 |
| | `system.backup` | 1条 | 系统备份 |
| | `system.seed` | 1条 | 种子数据记录 |
| **StaffID 分布** | 仓库员 | 入库/上架/报废 |
| | 收银员 | 销售/结账/积分/作废申请 |
| | 管理员 | 作废批准/驳回 |
| | 财务 | 促销创建/系统备份 |
| **OperationDescription** | JSON 格式（带 metadata） | 10-12条 | |
| | 纯文本 | 4-6条 | |

---

## 汇总数据量级估算

| 表 | 预估行数 | 复杂度 |
|----|---------|--------|
| Staff | 8 | 4角色×2，含离职 |
| Suppliers | 6 | 4活跃+2停用 |
| Products | 16-18 | 8+品类，含3-4下架 |
| ProductBatches | 28-35 | 多批次/库存/效期组合 |
| Members | 12 | 6等级×2，含积分边界 |
| Orders | 10-13 | 4状态×2-3，含散客/促销叠加 |
| OrderDetails | 30-40 | 每单1-5行 |
| PromotionStrategies | 13-16 | 3类型×多种条件组合 |
| PromotionRelations | 10-14 | 部分订单关联1-2促销 |
| SystemLogs | 18-20 | 多种OperationType |
| **合计** | **~150-180行** | |

---

## 不纳入的数据类型（因被前后端或DB约束禁止）

| 情况 | 排除原因 |
|------|---------|
| HelpDoc 数据 | 已有 004_helpdoc_seed.sql 覆盖 |
| Product 创建时引用 Disabled 供应商 | product_service 拒绝（但 DB 允许直接 INSERT，可保留历史商品） |
| Member Birthday > today | 前端 DatePicker max=today |
| Promotion StartTime > today + 1 year | 前端+后端双重禁止 |
| Order 状态直接跳到 Voided（跳过 PendingVoid） | order_state_machine 禁止 |
| BOGO 无 ProductID | promotion_admin_service._validate 拒绝 |
| REDUCTION 无 ThresholdAmount | 同上 |
| IsPermanent=1 但 EndTime IS NOT NULL | DB CHECK 约束 |
| OrderDetail Quantity ≤ 0 | DB CHECK 约束 |
| 负库存 | DB CHECK 约束 |
| ManufactureDate > ExpiryDate | DB CHECK 约束 |
| 重复 Account 或 MemberPhone | UNIQUE 约束 |
| StaffAuth 不在 {0,1,2,3} | DB CHECK 约束 |
| 密码明文长度<8 | StaffCreateForm 验证 |
