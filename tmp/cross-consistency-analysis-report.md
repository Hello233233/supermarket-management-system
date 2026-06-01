# 超市管理系统 — SQL 生成脚本与应用程序一致性分析报告

**日期**: 2026-06-01  
**分析范围**:  
- SQL 脚本: `sql/001_core_schema.sql`, `sql/002_constraints_and_reference_data.sql`, `sql/003_seed_minimal_data.sql`, `sql/005_acceptance_sample_data.sql`, `sql/006_comprehensive_seed_data.sql`  
- 应用代码: `app/models/`, `app/services/`（ID 生成逻辑）  
- 种子脚本: `scripts/seed_realistic_data.py`  
- 测试文件: `tests/`（contract, integration, unit）

---

## 一、ID 前缀/格式不一致

### 1.1 促销策略 ID：`DIS` vs `PRO`（严重不一致）

| 来源 | 格式 | 示例 |
|------|------|------|
| `sql/001_core_schema.sql` | — (仅定义 NVARCHAR(32)) | — |
| `sql/003_seed_minimal_data.sql` | `DIS{YYYY}-{NN}` | `DIS2026-01` |
| `sql/006_comprehensive_seed_data.sql` | `DIS{YYYY}-{NN}` | `DIS2026-01` ~ `DIS2026-15` |
| `app/services/promotion_admin_service.py:470` | `DIS{year}-{seq:02d}` | `DIS2026-01` |
| **`scripts/seed_realistic_data.py:1031`** | **`PRO{index:04d}`** | **`PRO0001`**, `PRO0002` |
| `tests/` 全部测试文件 | `PROMO-{DESC}` | `PROMO-GOLD`, `PROMO-PROD`, `PROMO-ACTIVE` |
| `sql/005_acceptance_sample_data.sql` | `ACC-PROMO-{DESC}` | `ACC-PROMO-MILK-90` |

**结论**:  
- SQL 006 种子数据与应用代码（`promotion_admin_service.py`）约定使用 `DIS{年份}-{序号}` 格式。  
- **`scripts/seed_realistic_data.py` 错误地使用了 `PRO{index:04d}` 格式**（无年份信息、无连字符分隔）。这导致该脚本生成的促销策略 ID 与真实应用完全不一致，在多源数据合并时会产生歧义。  
- `sql/005` 验收数据使用 `ACC-PROMO-` 前缀，与其用途一致（验收/测试隔离），无兼容问题。  
- 所有测试文件使用 `PROMO-` 前缀，与 005 类似，属于隔离数据，但若将来需要与 006/应用做交叉验证则会产生命名冲突风险。  

### 1.2 商品批次 ID：日期位数不足（严重不一致）

| 来源 | 格式 | 位数 | 示例 |
|------|------|------|------|
| `sql/006` | `BAT{YYYYMMDD}{XXXX}` | **15 位** (3+8+4) | `BAT202605120001` |
| `app/services/product_batch_service.py:30` | `BAT{YYYYMMDD}{XXXX}` | **15 位** (3+8+4) | `BAT202605310001` |
| **`scripts/seed_realistic_data.py:565`** | **`BAT{YYYYMM}{XXXX}`** | **13 位** (3+6+4) | **`BAT2025010001`** |
| `sql/005` | `ACC-BAT-{DESC}-{YYYYMMDD}` | 变长 | `ACC-BAT-MILK-20260401` |

**差异详情**:  
- 应用代码 `ProductBatchService.get_next_batch_id()` 生成 `BAT` + 8位完整日期(YYYYMMDD) + 4位序号 = 共15字符。  
- **种子脚本使用 `BAT` + 仅6位年月(YYYYMM) + 4位序号 = 共13字符，缺少2位日期(`DD`)**。  
- 后果：同一月内不同日创建的批次会产生相同前缀，导致批次号辨识度降低；API 消费者若按15位长度解析会出错。

### 1.3 商品 ID：日期位数不足（严重不一致）

| 来源 | 格式 | 示例 |
|------|------|------|
| `sql/006` | `PRD{YYYYMMDD}{XXXX}` | `PRD202605270001` |
| `app/services/product_service.py:106` | `PRD{YYYYMMDD}{XXXX}` | `PRD202605310001` |
| **`scripts/seed_realistic_data.py:531`** | **`PRD{YYYYMM}{XXXX}`** | **`PRD2025010001`** |

### 1.4 会员 ID：日期位数不足（严重不一致）

| 来源 | 格式 | 示例 |
|------|------|------|
| `sql/006` | `VIP{YYYYMMDD}{XXXX}` | `VIP202605010001` |
| `app/services/member_service.py:84` | `VIP{YYYYMMDD}{XXXX}` | `VIP202605310001` |
| **`scripts/seed_realistic_data.py:620`** | **`VIP{YYYYMM}{XXXX}`** | **`VIP2025010001`** |

### 1.5 订单 ID、员工 ID、供应商 ID（一致）

| 实体 | sql/006 | App 生成器 | seed_realistic_data.py | 结论 |
|------|---------|-----------|----------------------|------|
| 订单 | `ORD{YYYYMMDD}{XXXX}` | `ORD{YYYYMMDD}{XXXX}` | `ORD{YYYYMMDD}{XXXX}` | ✅ 一致 |
| 员工 | `M{1001+}` | `M{max+1:04d}` | `M{1000+idx:04d}` | ✅ 一致 |
| 供应商 | `SUP{XXXX}` | `SUP{max+1:04d}` | `SUP{index:04d}` | ✅ 一致 |

### 1.6 ID 格式差异对照总表

```
实体         | sql/006           | App 服务层        | seed_realistic   | 是否一致
-------------+-------------------+-------------------+------------------+----------
Staff        | M1001             | M{max+1:04d}      | M{1000+idx:04d}  | ✅
Supplier     | SUP0001           | SUP{max+1:04d}    | SUP{idx:04d}     | ✅
Product      | PRD{YYYYMMDD}XXXX | PRD{YYYYMMDD}XXXX | PRD{YYYYMM}XXXX  | ❌ 缺2位日期
ProductBatch | BAT{YYYYMMDD}XXXX | BAT{YYYYMMDD}XXXX | BAT{YYYYMM}XXXX  | ❌ 缺2位日期
Member       | VIP{YYYYMMDD}XXXX | VIP{YYYYMMDD}XXXX | VIP{YYYYMM}XXXX  | ❌ 缺2位日期
Order        | ORD{YYYYMMDD}XXXX | ORD{YYYYMMDD}XXXX | ORD{YYYYMMDD}XXXX| ✅
Promotion    | DIS{YYYY}-{NN}    | DIS{YYYY}-{NN}    | PRO{NNNN}        | ❌ 完全不同
```

---

## 二、SQL Schema vs ORM 模型类型差异

### 2.1 `DATETIME2` vs `DateTime()`（类型精度不一致）

| 表 | 列 | SQL 类型 | ORM 模型类型 | 影响 |
|----|-----|---------|-------------|------|
| Orders | TransactionTime | `DATETIME2` | `DateTime()` | DATETIME 精度 ~3.33ms；DATETIME2 精度 100ns |
| PromotionStrategies | StartTime | `DATETIME2` | `DateTime()` | 同上 |
| PromotionStrategies | EndTime | `DATETIME2` | `DateTime()` | 同上 |
| SystemLogs | OperationTime | `DATETIME2` | `DateTime()` | 同上 |

**详情**: SQLAlchemy 的 `DateTime()` 默认映射到 SQL Server 的 `DATETIME` 类型（精度约为 1/300 秒），而非 `DATETIME2`（精度可达 100 纳秒）。SQL 建表脚本使用 `DATETIME2`，但 ORM 模型未指定 `DATETIME2`，这会导致：
- 插入的时间戳精度被截断
- ORM 自动建表和现有 SQL 脚本定义不一致

**位置**:  
- `app/models/order.py:47` — 使用 `DateTime()`  
- `app/models/promotion.py:46-47` — 使用 `DateTime()`  
- `app/models/system_log.py:26` — 使用 `DateTime()`  
- `sql/001_core_schema.sql:90,123,162` — 使用 `DATETIME2`

### 2.2 缺少 SQL DEFAULT 约束（模型有默认值，SQL 无）

| 表 | 列 | 模型默认值 | SQL 是否有 DEFAULT | 风险 |
|----|-----|----------|------------------|------|
| Products | ProductStatus | `int(ProductStatus.ACTIVE)` = 0 | ❌ 无 | 应用层插入不指定时正常，SQL 直插报错 |
| Staff | StaffAuth | `int(StaffRole.CASHIER)` = 1 | ❌ 无 | 同上 |
| Staff | EmploymentStatus | `int(EmploymentStatus.ACTIVE)` = 1 | ❌ 无 | 同上 |
| Suppliers | BusinessStatus | `int(BusinessStatus.ACTIVE)` = 0 | ❌ 无 | 同上 |
| Members | Points | `Decimal("0.00")` | ❌ 无 | 同上 |
| Orders | OrderStatus | `0` | ❌ 无 | 同上 |
| Members | MemberLevel | `"standard"` | ❌ 无 | 同上 |

**对比**: `ProductBatches.BatchStatus` 在 SQL 中有 `DEFAULT 1`，模型也有 `default=1, server_default="1"` — 这是正确的模板。但其他表的类似状态/数值字段都没有遵循这个模式。

### 2.3 SQL 检查约束覆盖率

以下约束在 SQL 中定义（`002_constraints_and_reference_data.sql`），ORM 模型中无对应声明：

| 约束名 | 表 | 定义 | ORM 是否体现 |
|--------|-----|------|-------------|
| CK_Staff_StaffAuth | Staff | `IN (0,1,2,3)` | Enums 层面有 (`StaffRole` IntEnum)，ORM 无 CheckConstraint |
| CK_Staff_EmploymentStatus | Staff | `IN (0,1)` | 同上 (`EmploymentStatus`) |
| CK_Suppliers_BusinessStatus | Suppliers | `IN (0,1)` | 同上 (`BusinessStatus`) |
| CK_Products_ProductStatus | Products | `IN (0,1)` | 同上 (`ProductStatus`) |
| CK_Orders_OrderStatus | Orders | `IN (0,1,2,3)` | 同上 (`OrderStatus`) |
| CK_PromotionStrategies_Status | PromotionStrategies | `IN (0,1)` | 同上 (`RecordStatus`) |
| CK_PromotionStrategies_DiscountType | PromotionStrategies | `IN (N'discount',N'reduction',N'bogo')` | 同上 (`PromotionType` StrEnum) |
| CK_ProductBatches_DateOrder | ProductBatches | `ManufactureDate <= ExpiryDate` | ❌ 无 |
| CK_ProductBatches_Stocks | ProductBatches | `>= 0` | ❌ 无 |
| CK_Products_RetailPrice | Products | `>= 0` | ❌ 无 |
| CK_ProductBatches_PurchasePrice | ProductBatches | `>= 0` | ❌ 无 |
| CK_Members_Points | Members | `>= 0` | ❌ 无 |
| CK_Orders_Amounts | Orders | `>= 0` | ❌ 无 |
| CK_OrderDetails_QuantityAndPrice | OrderDetails | `> 0 AND >= 0` | ❌ 无 |
| CK_PromotionRelations_DiscountAmount | PromotionRelations | `>= 0` | ❌ 无 |
| CK_PromotionStrategies_IsPermanent_EndTime | PromotionStrategies | 永久↔EndTime NULL 逻辑 | 应用层 PromotionAdminService 有校验 |

**结论**: ORM 层面仅通过 Python Enum 类型约束枚举字段值，未在 SQLAlchemy 模型上声明 CheckConstraint。实际数据完整性由 SQL Server 层面的约束保证，但如果将来用 ORM 自动建表（`Base.metadata.create_all`），这些约束会丢失。

---

## 三、Seed 数据之间的格式差异

### 3.1 003 vs 005 vs 006 种子数据格式对照

| 表 | sql/003 | sql/005 | sql/006 |
|----|---------|---------|---------|
| Staff | `M1001` (同006格式) | `ACC-STF-ADMIN` (带连字符) | `M1001` |
| Supplier | `S00001` (旧格式) | `ACC-SUP-FRESH` | `SUP0001` |
| Product | `S00001` 引用旧供应商 | `ACC-PRD-MILK` | `PRD{YYYYMMDD}XXXX` |
| ProductBatch | 引用旧商品 | `ACC-BAT-{DESC}-{YYYYMMDD}` | `BAT{YYYYMMDD}XXXX` |
| Member | `VIP202212310001` (固定旧日期) | `ACC-MEM-BASIC` | `VIP{YYYYMMDD}XXXX` |
| Order | `ORD202604010001` (固定日期) | `ACC-ORD-{YYYYMMDD}-{XXX}` | `ORD{YYYYMMDD}XXXX` |
| Promotion | `DIS2026-01` | `ACC-PROMO-MILK-90` | `DIS{YYYY}-{NN}` |

**关键问题**:
1. `sql/003` 使用了旧的供应商 ID 格式 `S00001`，与当前 App（`SUP0001`）和 006 不兼容。
2. `sql/003` 中的会员 ID `VIP202212310001` 使用硬编码的 2022 年日期，在日期相关测试中会产生偏差。
3. `sql/005` 对所有实体使用了完全不同的命名约定（带连字符的语义化ID：`ACC-` 前缀），适合独立验收环境，但不能与 006 混用。
4. `sql/006` 与 App 代码最一致，但日期动态生成（依赖 `GETDATE()`），不能直接与固定日期的 003 合并。

---

## 四、已废弃的 ref 字典表清理

`sql/002_constraints_and_reference_data.sql` 第 1-42 行执行了以下清理操作：

```sql
DROP TABLE IF EXISTS dbo.RefPromotionType;
DROP TABLE IF EXISTS dbo.RefOrderStatus;
DROP TABLE IF EXISTS dbo.RefProductStatus;
DROP TABLE IF EXISTS dbo.RefBusinessStatus;
DROP TABLE IF EXISTS dbo.RefEmploymentStatus;
```

同时删除了所有指向这些表的 FK 约束。这些 ref 字典表的职能已由 `CK_*` CHECK 约束和 Python 枚举（`app/models/enums.py`）接管。

**结论**: 这是正确的架构演进，但需注意：
- 任何引用 `Ref*` 表的旧代码或第三方报表工具将失效
- `git commit e088128` 中已记录此变更

---

## 五、测试数据命名约定

所有测试文件（`tests/contract/`, `tests/integration/`, `tests/unit/`）中的促销策略 ID 使用 `PROMO-` 前缀：

```
PROMO-GOLD, PROMO-MILK, PROMO-ORDER, PROMO-PROD, PROMO-ACTIVE,
PROMO-STATUS, PROMO-PERM, PROMO-BOGO, PROMO-DISC-35, ...
```

而 `sql/006` 使用 `DIS2026-{NN}` 格式。测试不会直接引用种子数据 ID，因此当前无冲突，但：

- 若将来需要编写以 006 种子数据为基础的端到端测试，需做适配
- 测试中未覆盖 `DIS{年份}-{序号}` 的 ID 解析逻辑

---

## 六、汇总与建议

### 6.1 需立即修复（会导致数据不一致）

| 编号 | 问题 | 严重度 | 涉及文件 |
|------|------|--------|---------|
| 1 | 促销 ID 前缀 `PRO` → 应为 `DIS{YYYY}-` | 🔴 严重 | `scripts/seed_realistic_data.py` |
| 2 | 批次号日期 6位 → 应为 8位 (`BAT{YYYYMMDD}`) | 🔴 严重 | `scripts/seed_realistic_data.py` |
| 3 | 商品号日期 6位 → 应为 8位 (`PRD{YYYYMMDD}`) | 🔴 严重 | `scripts/seed_realistic_data.py` |
| 4 | 会员号日期 6位 → 应为 8位 (`VIP{YYYYMMDD}`) | 🔴 严重 | `scripts/seed_realistic_data.py` |

### 6.2 建议修复（提升一致性）

| 编号 | 问题 | 严重度 | 建议 |
|------|------|--------|------|
| 5 | DateTime() → 应为 DATETIME2 | 🟡 中等 | 在模型中使用 `from sqlalchemy.dialects.mssql import DATETIME2` |
| 6 | SQL 缺少 DEFAULT 约束 | 🟡 中等 | 在 SQL schema 中补充 DEFAULT 与模型默认值对齐 |
| 7 | ORM 缺少 CheckConstraint 声明 | 🟡 中等 | 在模型中添加 `__table_args__` 声明 CheckConstraint |
| 8 | sql/003 使用旧供应商格式 `S00001` | 🟠 较低 | 更新 003 以匹配当前约定或标注为仅用于旧版本兼容 |

### 6.3 无需修复（有意设计）

| 编号 | 说明 |
|------|------|
| 9 | sql/005 使用 `ACC-` 前缀 — 这是验收数据隔离设计，正确 |
| 10 | 测试使用 `PROMO-` 前缀 — 测试隔离设计，正确 |
| 11 | ref 字典表已删除 — git e088128 确认的有意清理 |

---

*报告由自动化对照分析生成，涵盖 SQL 建表脚本、ORM 模型、种子数据脚本、测试文件四个维度。*
