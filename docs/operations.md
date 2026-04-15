# 超市进销存系统运维说明

## 1. 文档目的

本文档用于统一开发、部署、验收阶段对系统运行、数据库脚本、日志、备份恢复和业务边界的操作口径。Phase 7 完成后，项目交付时默认以本文档和 `specs/001-supermarket-system/quickstart.md` 作为运维与验收的主参考。

## 2. 运行环境基线

- Python: 3.11+
- Web: Flask + Jinja2 + Bootstrap 5
- Database: SQL Server
- 本地配置来源: `.env`
- 默认导出目录: `exports/`
- 默认日志目录: `logs/`

关键环境变量如下：

- `APP_ENV`: 运行环境，默认 `development`
- `SQL_SERVER_HOST` / `SQL_SERVER_PORT`: SQL Server 地址
- `SQL_SERVER_DATABASE`: 默认数据库名，当前约定为 `SupermarketDB`
- `SQL_SERVER_USERNAME` / `SQL_SERVER_PASSWORD`: 应用数据库账号
- `SQL_SERVER_DRIVER`: ODBC 驱动，当前默认 `ODBC Driver 17 for SQL Server`
- `EXPORT_DIR`: 报表、备份清单等导出目录
- `LOG_DIR`: 应用日志目录

## 3. 数据库脚本执行顺序

推荐执行顺序如下：

1. `sql/001_core_schema.sql`
2. `sql/002_constraints_and_reference_data.sql`
3. `sql/003_performance_indexes.sql`
4. `sql/003_seed_minimal_data.sql`（可选，仅用于演示或联调）

说明：

- 第 1、2 步是业务数据库的必需基线。
- 第 3 步为 Phase 7 补充的性能索引和统计信息更新脚本，应在结构稳定后执行。
- 第 4 步不是生产必需脚本，只用于快速构造演示数据。

## 4. 日常运行与健康检查

启动前检查：

- 确认 `.env` 中 SQL Server 连接参数正确。
- 确认 `exports/`、`logs/` 目录可写。
- 确认目标数据库已完成建表、约束和索引脚本。
- 确认使用的员工账号处于在职状态，否则登录会被拒绝。

建议的应用验证顺序：

1. 执行自动化测试：`pytest`
2. 执行 SQL Server 连通性探针：`.\.venv\Scripts\python.exe tests\sql_connection_probe.py`
3. 启动应用：`.\.venv\Scripts\python.exe run.py`
4. 按 `specs/001-supermarket-system/quickstart.md` 逐项验证关键业务流

## 5. 软删除、停用与历史保护策略

系统明确禁止对存在历史业务记录的主数据做物理删除，统一采用业务状态字段保留历史可追溯性。

- 员工：通过 `EmploymentStatus` 标记离职
- 供应商：通过 `BusinessStatus` 标记停用
- 商品：通过 `ProductStatus` 下架或停用
- 会员：存在消费记录时不可删除
- 订单：只允许业务作废，不允许删除

运维和验收时应特别确认以下边界：

- 停用/下架后的实体不能参与新的业务写入
- 历史订单、报表、日志仍应能正确关联到被停用实体
- 前端按钮隐藏不等于约束成立，最终以服务端校验和数据库关系为准

## 6. 事务一致性与库存边界

以下操作必须被视为单事务业务：

- 结账：订单主表、订单明细、促销关系、货架库存扣减、会员积分增加、审计日志
- 作废审批通过：订单状态更新、原始批次货架库存回滚、会员积分回滚、审计日志
- 入库回退：依据原入库日志恢复仓库库存并保留回退日志
- 报废、上架、转移、下架：批次库存与审计日志同时提交

库存口径必须遵守以下规则：

- `WarehouseStock` 与 `ShelfStock` 必须分离维护
- 销售只允许扣减 `ShelfStock`
- 入库只允许增加 `WarehouseStock`
- 作废回滚必须回到原始 `OrderDetails.BatchID`
- 本系统不支持部分作废，只支持整单作废

## 7. 作废与退款边界

本项目中的“作废”仅表示业务撤销，不等于真实支付退款。

必须统一对外说明：

- 系统不会调用支付网关
- 系统不会处理第三方退款状态
- 系统只回滚库存、积分、订单状态和报表口径
- `已作废` 订单不计入有效销售额
- `审批驳回` 订单保留原销售效果，不回滚库存和积分

## 8. 备份与恢复注意事项

当前系统提供的是“备份清单/恢复登记”能力，不是数据库物理备份工具替代品。

当前行为：

- `/system/backup` 会在 `EXPORT_DIR` 下生成 JSON manifest
- manifest 记录生成时间、原因和主要业务表计数
- `/system/restore` 会读取指定 manifest，并将本次恢复动作记录到 `SystemLogs`

运维注意事项：

- 正式生产备份仍应使用 SQL Server 官方备份方案
- 应将应用层 manifest 与数据库物理备份一起保存
- 恢复前先校验 manifest 路径、恢复原因和数据库版本一致性
- 恢复动作本身也必须保留审计日志

## 9. 性能建议

Phase 7 已补充以下高频查询索引：

- 订单状态/员工/时间筛选
- 订单明细按 `OrderID`、`BatchID` 的追溯查询
- 批次按商品、效期、库存的 FEFO 与预警查询
- 系统日志按操作类型、操作员、时间窗口筛选
- 促销生效窗口与订单促销关联查询

如果现场数据量增大，建议优先观察：

- 销售流水列表与销售报表响应时间
- 预警页与批次追溯页的 SQL 扫描量
- 系统日志筛选与导出耗时
- 导出任务是否需要拆分时间范围

## 10. 故障排查建议

常见问题与排查方向：

- 无法登录：先检查账号密码，再检查员工是否已离职，最后检查角色权限
- 无法销售：先确认商品状态，再确认批次未过期且 `ShelfStock > 0`
- 无法回退入库：通常是原入库数量已被消耗，无法再安全回退
- 作废审批失败：优先检查订单状态是否处于 `待作废审批`
- 报表口径异常：优先核对订单状态，确认 `已作废` 订单是否已从有效销售额中剔除
- 日志缺失：检查关键写操作是否通过统一事务与 `AuditLogService` 入口提交
