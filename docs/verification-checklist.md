# Phase 7 验收核对表

## 使用方式

- 自动化证据：填写对应 pytest 文件、SQL 脚本执行记录或探针输出
- 人工证据：填写截图、订单号、批次号、导出文件名、日志编号等
- 结果：填写 `通过 / 不通过 / 阻塞`
- 备注：补充问题定位、环境差异或修复说明

## 一、环境与基础检查

| 项目 | 目标 | 自动化证据 | 人工证据 | 结果 | 备注 |
| --- | --- | --- | --- | --- | --- |
| Python 环境 | Python 3.11+ 可运行 | `python --version` | 版本截图 |  |  |
| SQL Server 连通性 | 应用可连接 `SupermarketDB` | `tests/sql_connection_probe.py` 输出 | 服务器名 / 登录名 |  |  |
| 数据库脚本 | 结构、约束、索引已执行 | `sql/001` `sql/002` `sql/003_performance_indexes.sql` | 执行日志 |  |  |
| 自动化测试 | 全量 pytest 通过 | `pytest` 结果 | 结果截图 |  |  |

## 二、US2 批次库存与货架流转

| 场景 | 目标 | 自动化证据 | 人工证据 | 结果 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 商品与批次边界 | 商品编辑只维护商品主信息；商品卡片提供“新增批次”；批次行提供“编辑批次”；普通批次编辑不修改库存 | `tests/contract/test_inventory_contract.py`, `tests/contract/test_product_pages_contract.py` | 商品卡片截图、批次行入口截图、商品编辑页无批次字段截图、批次编辑页 `BatchID` 只读截图 |  |  |
| 入库 | 选择已有商品和已有批次，只填写数量与备注；仓库库存增加且写入 `stock.inbound` 日志 | `tests/contract/test_inventory_contract.py` | 入库记录号、入库日志截图 |  |  |
| 货架作业台 | 可按批次、商品、货位和可售状态筛选，并从批次行进入专用作业页执行动作；批次作业页按当前库存禁用不可用动作、预选当前货位、提交后在当前页反馈且不跳转原始 JSON | `tests/contract/test_inventory_contract.py` | `/shelf` 筛选结果截图、批次行“选择批次”入口截图、`/shelf/{batchId}/edit` 批次摘要截图、库存为 0 的动作禁用原因截图、当前货位预选截图、提交成功/失败反馈截图 |  |  |
| 上架 | `WarehouseStock` 减少、`ShelfStock` 增加 | `tests/integration/test_inventory_flow.py` | 批次号、货架位 |  |  |
| 转移 | 货架位置可更新且保留日志 | `tests/integration/test_inventory_flow.py` | 转移前后位置 |  |  |
| 报废/下架 | 不可售库存减少并可追溯 | `tests/integration/test_inventory_flow.py` | 报废原因 / 下架记录 |  |  |

## 三、US1 收银结账与会员积分

| 场景 | 目标 | 自动化证据 | 人工证据 | 结果 | 备注 |
| --- | --- | --- | --- | --- | --- |
| FEFO 选批 | 按商品编号时默认取最近到期可售批次 | `tests/contract/test_pos_contract.py` | 批次列表截图 |  |  |
| 扫码直达批次 | 按 `BatchID` 可直接结账 | `tests/integration/test_checkout_flow.py` | 订单号 / 批次号 |  |  |
| 促销顺序 | 商品促销 → 会员折扣取优 → 整单满减 | `tests/unit/test_promotion_engine.py` | 结账结果截图 |  |  |
| 结账事务 | 订单、明细、库存、积分、促销记录一致 | `tests/integration/test_checkout_flow.py` | 订单号 / 积分变化 |  |  |

## 四、US3 销售查询与作废审批

| 场景 | 目标 | 自动化证据 | 人工证据 | 结果 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 销售查询 | 可按时间、员工、状态筛选订单 | `tests/contract/test_sales_contract.py` | 查询条件截图 |  |  |
| 发起作废 | 仅已完成订单可提交作废申请 | `tests/unit/test_order_state_machine.py` | 订单状态截图 |  |  |
| 审批通过 | 回滚原始批次库存与会员积分 | `tests/integration/test_void_flow.py` | 订单号 / 批次号 / 积分变化 |  |  |
| 审批驳回 | 不回滚库存与积分，保留原销售效果 | `tests/integration/test_void_flow.py` | 驳回说明截图 |  |  |
| 整单限制 | 禁止部分作废 | `tests/unit/test_order_state_machine.py` | 异常提示截图 |  |  |

### SQL Server 作废专项验收

以下步骤必须在真实 SQL Server 业务库中执行并留存证据。建议为本轮验收记录一个已批准作废订单号、一个驳回作废订单号、相关 `BatchID`、`MemberID`、审批管理员 `StaffID`，并在每一步保存 SSMS 查询截图或导出的结果。

| 步骤 | 操作 | SQL Server 查询证据 | 预期字段值 |
| --- | --- | --- | --- |
| 1. 创建订单 | 使用收银台完成一笔绑定会员的结账，记录 `@ApproveOrderId`、`@BatchId`、`@MemberId`、销售数量 `@Qty`、结账前后货架库存和会员积分 | 查询 `Orders`、`OrderDetails`、`ProductBatches`、`Members`：`Orders.OrderID=@ApproveOrderId`；`OrderDetails.OrderID=@ApproveOrderId`；`ProductBatches.BatchID=@BatchId`；`Members.MemberID=@MemberId` | `Orders.OrderStatus=0`；`OrderDetails.BatchID=@BatchId`；`OrderDetails.Quantity=@Qty`；`ProductBatches.ShelfStock` 已按销售数量扣减；`Members.Points` 已按订单实付金额增加 |
| 2. 提交作废 | 对 `@ApproveOrderId` 发起作废申请 | 查询 `Orders` 和 `SystemLogs`：`Orders.OrderID=@ApproveOrderId`；`SystemLogs.OperationType='void.request'` 且内容或结构化元数据包含该订单号 | `Orders.OrderStatus=1`；存在一条作废申请日志，`SystemLogs.StaffID` 为发起人，`OperationTime` 在本次验收窗口内 |
| 3. 批准作废 | 管理员批准 `@ApproveOrderId` 作废 | 查询 `Orders`、`ProductBatches`、`Members`、`SystemLogs` | `Orders.OrderStatus=2`；`ProductBatches.ShelfStock` 回到该订单结账前基线；`Members.Points` 回到该订单结账前基线；存在 `void.approve`、`stock.rollback_sale`、会员订单应存在 `points.rollback` 日志 |
| 4. 重复批准拒绝 | 再次对 `@ApproveOrderId` 执行批准作废，或用两个管理员窗口同时审批同一待审批订单 | 查询第二次请求响应、`Orders`、`ProductBatches`、`Members`、`SystemLogs` | 第二次请求返回冲突错误；`Orders.OrderStatus` 仍为 `2`；`ProductBatches.ShelfStock` 不再增加；`Members.Points` 不再减少；`void.approve`、`stock.rollback_sale`、`points.rollback` 对该订单不出现第二组成功日志 |
| 5. 创建驳回样本 | 另建一笔绑定会员订单并提交作废，记录 `@RejectOrderId`、`@RejectBatchId`、`@RejectMemberId` 和基线库存/积分 | 查询 `Orders`、`OrderDetails`、`ProductBatches`、`Members` | 提交作废后 `Orders.OrderStatus=1`；订单明细落到 `@RejectBatchId`；库存和积分仍保持原销售效果 |
| 6. 驳回作废 | 管理员驳回 `@RejectOrderId` 的作废申请 | 查询 `Orders`、`ProductBatches`、`Members`、`SystemLogs` | `Orders.OrderStatus=3`；`ProductBatches.ShelfStock` 不回滚；`Members.Points` 不回滚；存在 `void.reject` 日志，不存在针对该订单的 `stock.rollback_sale` 或 `points.rollback` 成功日志 |
| 7. 重复提交拒绝 | 对已作废订单和审批驳回订单再次提交作废申请 | 查询请求响应和 `Orders` | 请求返回冲突错误；已作废订单保持 `OrderStatus=2`；审批驳回订单保持 `OrderStatus=3` |
| 8. 有效销售口径 | 按报表或销售查询口径核对已作废订单是否排除 | 查询 `Orders` 或销售报表 SQL：统计时排除 `OrderStatus=2`，并保留 `OrderStatus IN (0,1,3)` | `@ApproveOrderId` 不计入有效销售额；`@RejectOrderId` 仍计入有效销售额；历史订单和明细仍可查询 |
| 9. 审计完整性 | 汇总本轮作废相关日志 | 查询 `SystemLogs`，按 `OperationTime`、`StaffID`、`OperationType` 和订单号筛选 | 至少包含 `void.request`、`void.approve`、`stock.rollback_sale`、会员订单的 `points.rollback`、`void.reject`；每条日志能定位操作人、操作时间、目标订单或批次 |

## 五、US4 促销、预警、报表与系统监督

| 场景 | 目标 | 自动化证据 | 人工证据 | 结果 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 促销管理 | 生效期内促销可维护和查询 | `tests/contract/test_reporting_system_contract.py` | 促销页面截图 |  |  |
| 促销状态筛选 | 促销列表支持全部、启用、停用、已过期、未生效状态筛选；状态栏按 `Status`、`StartTime`、`EndTime` 派生展示启用/停用/已过期/未生效并带颜色标识 | `tests/contract/test_promotion_pages_contract.py` | `/promotions?status=all`、`/promotions?status=active`、`/promotions?status=inactive`、`/promotions?status=expired`、`/promotions?status=not_started` 截图，状态颜色截图 |  |  |
| 促销永久生效筛选 | 促销列表“仅看永久生效”复选框点击后立即应用或取消筛选，并保留当前关键词、状态和日期条件 | `tests/contract/test_promotion_pages_contract.py` | 勾选和取消“仅看永久生效”后的 URL 与列表结果截图 |  |  |
| 促销永久生效 | 按当前实现口径核对永久生效策略的页面展示、筛选和保存结果；历史 `EndTime=9999-12-31` 与“不新增 IsPermanent”口径只作为旧验收记录，不作为 Phase 28 新增约束 | `tests/contract/test_promotion_pages_contract.py`, `tests/unit/test_promotion_engine.py` | 新增/编辑表单截图、数据库中促销生效字段查询截图 |  |  |
| 取消永久生效 | 编辑页取消永久生效后不恢复旧 `EndTime`，结束时间默认今天后 30 天，且用户可重新编辑保存 | `tests/contract/test_promotion_pages_contract.py` | 取消开关后的默认结束时间截图、重新编辑后的详情页截图 |  |  |
| 促销开始时间上限 | 新增和编辑促销策略时，`StartTime` 不能超过今天后推 1 年；永久生效的远期 `EndTime` 不放宽该限制 | `tests/contract/test_reporting_system_contract.py`, `tests/unit/test_promotion_engine.py` | 超过一年后的错误提示截图、一年内开始时间保存成功截图 |  |  |
| 库存预警 | 低库存、临期、过期批次可区分显示 | `tests/integration/test_reporting_system_flow.py` | 预警页面截图 |  |  |
| 批次溯源 | 可串联入库、上架、销售、报废、作废回滚 | `tests/integration/test_reporting_system_flow.py` | 批次生命周期截图 |  |  |
| 报表导出 | 销售/库存报表与页面口径一致；销售报表员工号、批次号支持部分编号模糊匹配，导出使用同一口径 | `tests/integration/test_reporting_system_flow.py` | 销售报表部分编号筛选截图、导出文件名 |  |  |
| 系统日志 | 可按时间、部分操作员编号、操作类型筛选审计日志，并按当前筛选条件导出 | `tests/integration/test_reporting_system_flow.py` | 日志部分操作员编号筛选截图、导出文件名 |  |  |
| 数据库维护 | 管理员可在独立数据库维护页生成 SQL Server `.bak` 备份，并在维护模式下执行真实 `.bak` 恢复；非管理员不可调用，恢复前自动安全备份且恢复期间拒绝新业务 | `tests/contract/test_reporting_system_contract.py` `tests/integration/test_reporting_system_flow.py` | 备份文件名或路径、恢复演练记录、维护模式截图、日志截图 |  |  |
| 在线帮助 | 同一路由可按角色显示差异化帮助 | `tests/contract/test_reporting_system_contract.py` | 帮助面板截图 |  |  |

### Phase 28 全站 UI 验收路径

Phase 28 人工验收需按角色覆盖工作台、商品与批次、会员、收银台、小票摘要、销售列表与详情、库存预警、追溯、促销、系统日志、帮助面板和 `/system/database-maintenance`。每页核对 `ui-page-header`、`ui-data-card`、表格、空状态、分页或操作区是否与共享 UI 保持一致，并在 390px 窄屏下确认标题、按钮、筛选区、购物车、维护表单和帮助面板不重叠、不横向溢出。

数据库维护页只验收真实 SQL Server `.bak` 能力：备份必须生成 SQL Server 可恢复的 `.bak` 文件；恢复必须使用上传文件或服务器路径中的真实 `.bak`，记录恢复原因、强确认、维护模式状态、最近备份结果和最近恢复结果。不得用 manifest、模拟文件或仅写日志替代真实 SQL Server 备份/恢复。

### 全页面在线帮助专项验收

登录页是未登录公共页面，本轮在线帮助验收明确排除。下表只覆盖已登录可访问页面；验收前必须先在真实 SQL Server 业务库执行 `sql/004_helpdoc_seed.sql`，并确认每个 `moduleName` 都能在 `HelpDoc.ModuleFileName` 中查到。任一页面缺少帮助按钮、弹窗、当前页面 `moduleName`、SQL HelpDoc 数据或角色说明差异时，本项不得通过。

后续若新增任何已登录页面，必须同步更新页面清单、`app/services/help_service.py` 的 `moduleName` 映射、`sql/004_helpdoc_seed.sql` 的幂等 upsert 数据和本验收表。促销管理本期已决定拆分为列表、详情、新增和编辑页面；实现时若具备真实 SQL Server 连接与权限，应在用户确认后直接对真实业务库执行 HelpDoc upsert；若无法连接或权限不足，必须提供可复制到 SSMS 新建查询执行的 SQL，并由人工执行后在下表记录证据。

| 页面 | moduleName | 访问角色 | 帮助按钮 | 弹窗打开 | 使用当前 moduleName | SQL HelpDoc 数据 | 角色说明可区分 | 人工证据 | 结果 | 备注 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 工作台 | `dashboard` | 管理员、收银员、仓库员、财务 |  |  |  |  |  |  |  |  |
| 员工管理列表 | `staff.list` | 管理员 |  |  |  |  |  |  |  |  |
| 员工新增/编辑表单 | `staff.form` | 管理员 |  |  |  |  |  |  |  |  |
| 供应商管理列表 | `suppliers.list` | 管理员、仓库员、财务 |  |  |  |  |  |  |  |  |
| 供应商新增/编辑表单 | `suppliers.form` | 管理员 |  |  |  |  |  |  |  |  |
| 商品与批次列表 | `products.list` | 管理员、仓库员 |  |  |  |  |  |  |  |  |
| 商品新增/编辑表单 | `products.form` | 管理员、仓库员 | 只维护商品主信息，不包含批次维护字段 |  |  |  |  |  |  |  |
| 批次新增/编辑表单 | `products.batch.form` | 管理员、仓库员 | 独立维护批次主数据，`BatchID` 编辑时只读，库存和当前货位只读或不提交；货位变更只能走货架作业 |  |  |  |  |  |  |  |
| 会员管理列表 | `members.list` | 管理员、收银员 |  |  |  |  |  |  |  |  |
| 会员新增/编辑表单 | `members.form` | 管理员、收银员 |  |  |  |  |  |  |  |  |
| 收银台 | `pos.index` | 管理员、收银员 |  |  |  |  |  |  |  |  |
| 小票摘要 | `pos.checkout_result` | 管理员、收银员 |  |  |  |  |  |  |  |  |
| 销售订单列表 | `sales.list` | 管理员、收银员、财务 |  |  |  |  |  |  |  |  |
| 销售订单详情 | `sales.detail` | 管理员、收银员、财务 |  |  |  |  |  |  |  |  |
| 入库登记 | `inventory.inbound` | 管理员、仓库员 |  |  |  |  |  |  |  |  |
| 库存报废 | `inventory.scrap` | 管理员、仓库员 |  |  |  |  |  |  |  |  |
| 货架管理 | `inventory.shelf` | 管理员、仓库员 |  |  |  |  |  |  |  |  |
| 批次货架作业 | `inventory.shelf.edit` | 管理员、仓库员 | 核对批次摘要、库存为 0 的动作禁用说明、当前货位预选、页面内成功/错误反馈，不出现原始 JSON 页面 |  |  |  |  |  |  |  |
| 库存预警 | `reports.alerts` | 管理员、仓库员 |  |  |  |  |  |  |  |  |
| 批次追溯查询 | `reports.traceability_lookup` | 管理员、仓库员、财务 |  |  |  |  |  |  |  |  |
| 批次追溯详情 | `reports.traceability` | 管理员、仓库员、财务 |  |  |  |  |  |  |  |  |
| 销售报表 | `reports.sales` | 管理员、财务 |  |  |  |  |  |  |  |  |
| 库存报表 | `reports.inventory` | 管理员、仓库员、财务 |  |  |  |  |  |  |  |  |
| 促销策略列表 | `promotions.list` | 管理员、财务 |  |  |  |  |  |  |  | 覆盖 `/promotions`，只承载搜索、筛选、列表和页面入口。 |
| 促销策略新增表单 | `promotions.form` | 管理员、财务 |  |  |  |  |  |  |  | 覆盖 `/promotions/new`。 |
| 促销策略详情 | `promotions.detail` | 管理员、财务 |  |  |  |  |  |  |  | 覆盖 `/promotions/{strategyId}`，必须展示完整策略字段并提供编辑入口。 |
| 促销策略编辑表单 | `promotions.form` | 管理员、财务 |  |  |  |  |  |  |  | 覆盖 `/promotions/{strategyId}/edit`。 |
| 系统日志 | `system.logs` | 管理员、财务 |  |  |  |  |  |  |  |  |
| 数据库维护 | `system.database_maintenance` | 管理员 |  |  |  |  |  |  |  |  |

## 六、Phase 7 收尾项

| 项目 | 目标 | 自动化证据 | 人工证据 | 结果 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 单元测试 | 高风险规则已被直接覆盖 | `tests/unit/test_promotion_engine.py` `tests/unit/test_order_state_machine.py` `tests/unit/test_stock_service.py` | pytest 输出 |  |  |
| 性能脚本 | 已生成索引脚本并在目标库执行 | `sql/003_performance_indexes.sql` | SQL 执行记录 |  |  |
| 运维说明 | 软删除、备份恢复、事务边界、作废边界均有文档 | `docs/operations.md` | 文档评审记录 |  |  |
| 验收材料 | Quickstart 与本核对表已更新 | `specs/001-supermarket-system/quickstart.md` | 评审截图 |  |  |
