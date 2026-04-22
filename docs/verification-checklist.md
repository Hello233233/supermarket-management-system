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
| 入库 | 仓库库存增加且写入日志 | `tests/contract/test_inventory_contract.py` | 入库记录号 |  |  |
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

## 五、US4 促销、预警、报表与系统监督

| 场景 | 目标 | 自动化证据 | 人工证据 | 结果 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 促销管理 | 生效期内促销可维护和查询 | `tests/contract/test_reporting_system_contract.py` | 促销页面截图 |  |  |
| 库存预警 | 低库存、临期、过期批次可区分显示 | `tests/integration/test_reporting_system_flow.py` | 预警页面截图 |  |  |
| 批次溯源 | 可串联入库、上架、销售、报废、作废回滚 | `tests/integration/test_reporting_system_flow.py` | 批次生命周期截图 |  |  |
| 报表导出 | 销售/库存报表与页面口径一致 | `tests/integration/test_reporting_system_flow.py` | 导出文件名 |  |  |
| 系统日志 | 可按时间、操作员筛选并记录备份/恢复 | `tests/integration/test_reporting_system_flow.py` | 日志筛选截图 |  |  |
| 数据库备份 | 管理员可生成 SQL Server `.bak` 备份且非管理员不可调用 | `tests/contract/test_reporting_system_contract.py` | 备份文件名或路径、日志截图 |  |  |
| 数据库恢复 | 管理员可在维护模式下执行真实 `.bak` 恢复，恢复前自动安全备份且恢复期间拒绝新业务 | `tests/integration/test_reporting_system_flow.py` | 恢复演练记录、维护模式截图、日志截图 |  |  |
| 在线帮助 | 同一路由可按角色显示差异化帮助 | `tests/contract/test_reporting_system_contract.py` | 帮助面板截图 |  |  |

## 六、Phase 7 收尾项

| 项目 | 目标 | 自动化证据 | 人工证据 | 结果 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 单元测试 | 高风险规则已被直接覆盖 | `tests/unit/test_promotion_engine.py` `tests/unit/test_order_state_machine.py` `tests/unit/test_stock_service.py` | pytest 输出 |  |  |
| 性能脚本 | 已生成索引脚本并在目标库执行 | `sql/003_performance_indexes.sql` | SQL 执行记录 |  |  |
| 运维说明 | 软删除、备份恢复、事务边界、作废边界均有文档 | `docs/operations.md` | 文档评审记录 |  |  |
| 验收材料 | Quickstart 与本核对表已更新 | `specs/001-supermarket-system/quickstart.md` | 评审截图 |  |  |
