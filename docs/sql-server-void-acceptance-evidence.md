# SQL Server 作废验收记录

## 执行信息

| 项目 | 记录 |
| --- | --- |
| 任务 | T056 Execute and record SQL Server void acceptance evidence |
| 执行时间 | 2026-04-22 18:02:19 Asia/Shanghai |
| SQL Server | MARTIX |
| Database | SupermarketDB |
| Login | MARTIX\C |
| 结果 | 通过 |

本次验收在真实 SQL Server 业务库执行，不使用 pytest SQLite 数据库。验收通过应用路由完成结账、作废申请、批准作废、重复批准、驳回作废等动作，并使用 `Orders`、`OrderDetails`、`ProductBatches`、`Members`、`SystemLogs` 复核结果。

说明：本文保留 2026-04-22 验收时 SQL Server `DECIMAL(18,3)` 字段的原始显示值（例如 `2.000`）。Phase 11 后业务输入和页面控件已收紧为正整数，`.000` 仅表示数据库字段精度，不表示允许小数销售或库存动作。

测试数据前缀：`T560422180219`

## 验收数据

| 数据 | 值 |
| --- | --- |
| 管理员 StaffID / Account | `T560422180219A` / `t560422180219_admin` |
| 收银员 StaffID / Account | `T560422180219C` / `t560422180219_cashier` |
| 供应商 SupplierID | `T560422180219SUP` |
| 批准样本 ProductID / BatchID / MemberID | `T560422180219PA` / `T560422180219BA` / `T560422180219MA` |
| 驳回样本 ProductID / BatchID / MemberID | `T560422180219PR` / `T560422180219BR` / `T560422180219MR` |

## 批准作废样本

订单号：`ORD-59A7101C8F11`

| 检查点 | Orders.OrderStatus | ProductBatches.ShelfStock | Members.Points | 结果 |
| --- | --- | --- | --- | --- |
| 结账前 | N/A | `10.000` | `100.00` | 基线记录 |
| 结账后 | `0` | `8.000` | `125.00` | 订单已完成，货架库存扣减 `2.000`，积分增加 `25.00` |
| 提交作废后 | `1` | `8.000` | `125.00` | 待作废审批，不提前回滚 |
| 批准作废后 | `2` | `10.000` | `100.00` | 库存和积分回到结账前基线 |
| 重复批准后 | `2` | `10.000` | `100.00` | HTTP 409，未二次回滚 |

订单明细：

| OrderDetailID | BatchID | Quantity | SalesPrice |
| --- | --- | --- | --- |
| `4` | `T560422180219BA` | `2.000` | `12.50` |

批准响应摘要：

| 字段 | 值 |
| --- | --- |
| `status` | `voided` |
| `pointsRolledBack` | `25.00` |
| `restoredBatches` | `T560422180219BA / 2.000` |

重复批准响应：

| 字段 | 值 |
| --- | --- |
| HTTP status | `409` |
| error | `只有待作废审批的订单才能批准作废。` |

相关 `SystemLogs` 计数：

| OperationType | Count |
| --- | ---: |
| `checkout.complete` | 1 |
| `points.accrue` | 1 |
| `points.rollback` | 1 |
| `stock.rollback_sale` | 1 |
| `stock.sale` | 1 |
| `void.approve` | 1 |
| `void.pending_review` | 1 |
| `void.request` | 1 |

## 驳回作废样本

订单号：`ORD-BF2D712BABC5`

| 检查点 | Orders.OrderStatus | ProductBatches.ShelfStock | Members.Points | 结果 |
| --- | --- | --- | --- | --- |
| 结账前 | N/A | `10.000` | `200.00` | 基线记录 |
| 结账后 | `0` | `9.000` | `212.50` | 订单已完成，货架库存扣减 `1.000`，积分增加 `12.50` |
| 提交作废后 | `1` | `9.000` | `212.50` | 待作废审批，不提前回滚 |
| 驳回作废后 | `3` | `9.000` | `212.50` | 保留原销售效果，不回滚库存和积分 |
| 驳回后再批准 | `3` | `9.000` | `212.50` | HTTP 409，仍不回滚 |

订单明细：

| OrderDetailID | BatchID | Quantity | SalesPrice |
| --- | --- | --- | --- |
| `5` | `T560422180219BR` | `1.000` | `12.50` |

驳回响应摘要：

| 字段 | 值 |
| --- | --- |
| `status` | `void_rejected` |
| `reason` | `T056 rejected` |

驳回后再批准响应：

| 字段 | 值 |
| --- | --- |
| HTTP status | `409` |
| error | `只有待作废审批的订单才能批准作废。` |

相关 `SystemLogs` 计数：

| OperationType | Count |
| --- | ---: |
| `checkout.complete` | 1 |
| `points.accrue` | 1 |
| `stock.sale` | 1 |
| `void.pending_review` | 1 |
| `void.reject` | 1 |
| `void.request` | 1 |

该驳回订单没有 `stock.rollback_sale` 或 `points.rollback` 成功日志。

## 有效销售口径

对 `ORD-59A7101C8F11` 和 `ORD-BF2D712BABC5` 按 `OrderStatus <> 2` 统计有效销售额，结果为 `12.50`。这证明已作废订单 `ORD-59A7101C8F11` 被排除，审批驳回订单 `ORD-BF2D712BABC5` 仍保留销售口径。

## 结论

- 已批准作废订单完成 `Orders.OrderStatus=2`、原始 `BatchID` 货架库存回滚、会员积分回滚和作废日志记录。
- 重复批准返回冲突错误，库存与积分未发生第二次变化，`void.approve`、`stock.rollback_sale`、`points.rollback` 均只记录一次。
- 审批驳回订单完成 `Orders.OrderStatus=3`，库存和积分保持原销售效果，且没有库存/积分回滚日志。
- 已作废订单不计入有效销售额，审批驳回订单仍计入有效销售额。
