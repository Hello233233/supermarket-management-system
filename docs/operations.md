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
- `APP_HOST` / `APP_PORT`: Flask 开发启动入口 `run.py` 使用的监听地址和端口，默认仅本机访问
- `LAN_HOST` / `LAN_PORT`: 局域网演示入口 `run_lan.py` 使用的监听地址和端口，默认 `0.0.0.0:5000`
- `LAN_THREADS`: Waitress 线程数，默认 `8`，面向 2-5 台设备课程演示
- `SQL_SERVER_HOST` / `SQL_SERVER_PORT`: SQL Server 地址
- `SQL_SERVER_DATABASE`: 默认数据库名，当前默认 `supermarket`
- `SQL_SERVER_USERNAME` / `SQL_SERVER_PASSWORD`: 应用数据库账号
- `SQL_SERVER_DRIVER`: ODBC 驱动，当前默认 `ODBC Driver 18 for SQL Server`
- `SQL_SERVER_TRUST_SERVER_CERTIFICATE`: 是否信任 SQL Server 证书，当前默认 `true`
- `SQL_SERVER_BACKUP_DIR`: SQL Server 备份文件目录，默认空值时由应用使用内置位置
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

1. 执行自动化测试：`.\.venv\Scripts\python.exe -m pytest`
2. 执行 SQL Server 连通性探针：`.\.venv\Scripts\python.exe tests\sql_connection_probe.py`
3. 启动模式二选一：
   - 本机开发验证：执行 `.\.venv\Scripts\python.exe run.py`，本机浏览器访问 `http://127.0.0.1:5000`
   - 局域网演示验证：执行 `.\.venv\Scripts\python.exe run_lan.py`，本机浏览器访问 `http://127.0.0.1:5000`，同局域网设备访问 `http://<本机局域网IPv4地址>:5000`
4. 按 `specs/001-supermarket-system/quickstart.md` 逐项验证关键业务流

`run.py` 和 `run_lan.py` 默认都使用端口 `5000`，不要同时运行；如需同时运行，必须先配置不同端口。

局域网演示目标为 2-5 台设备同时访问，不等同于正式生产压测。演示时 Flask 应用和 SQL Server 放在同一台 Windows 主机，其他设备只通过浏览器访问 Web 应用。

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

当前系统提供管理员 Web 管理界面的 SQL Server `.bak` 备份与恢复能力。`.bak` 备份通常可以在线执行；`.bak` 恢复覆盖当前业务库时必须视为维护操作，恢复期间不得继续处理普通业务请求。

当前行为：

- `/system/backup` 生成 SQL Server 完整 `.bak` 备份，不复制或下载 `.mdf`、`.ldf`
- `/system/backup` 成功或失败都记录备份文件名或路径、生成时间、操作人和结果状态
- `/system/restore` 通过管理员上传 `.bak` 文件或选择服务器可访问的 `.bak` 路径执行真实 SQL Server 恢复
- `/system/restore` 不得以读取 JSON manifest 或只登记日志冒充数据库恢复

恢复注意事项：

- 恢复前必须要求管理员强确认，并自动生成当前业务库的恢复前安全备份
- 恢复期间系统必须进入维护模式，拒绝新的登录、结账、入库、作废审批、报表导出等业务请求
- 恢复过程必须关闭或断开应用数据库连接，并在 SQL Server 获得恢复所需独占访问后执行
- 恢复成功后必须重新建立数据库连接；如果连接池或 WSGI worker 无法安全重连，页面必须明确提示管理员重启应用进程
- 恢复成功、失败、取消、维护模式进入/退出、安全备份和连接重建结果都必须保留审计日志

## 9. 性能建议

Phase 7 已补充以下高频查询索引：

- 订单状态/员工/时间筛选
- 订单明细按 `OrderID`、`BatchID` 的追溯查询
- 批次按商品、效期、库存的 FEFO 与预警查询
- 系统日志按操作类型、部分操作员编号、时间窗口筛选
- 促销生效窗口与订单促销关联查询

如果现场数据量增大，建议优先观察：

- 销售流水列表与销售报表响应时间
- 预警页与批次追溯页的 SQL 扫描量
- 系统日志筛选与导出耗时
- 导出任务是否需要拆分时间范围

## 10. 局域网演示注意事项

课堂演示使用 `run_lan.py`，该入口通过 Waitress 监听 `LAN_HOST` / `LAN_PORT`。默认 `LAN_HOST=0.0.0.0` 表示接受局域网内访问；其他设备不能使用 `127.0.0.1`，必须使用主机的局域网 IPv4 地址。

若其他设备打不开页面，按以下顺序排查：

- 确认主机已执行 `.\.venv\Scripts\python.exe run_lan.py`
- 确认访问地址是 `http://<本机局域网IPv4地址>:5000`
- 确认访问设备和主机在同一局域网
- 确认 Windows 防火墙允许所选端口入站访问
- 确认 SQL Server 已启动且 `.env` 中数据库连接参数正确

Waitress 以多线程处理请求。应用层只共享 SQLAlchemy `Engine` 和 `sessionmaker`；每个请求通过 Flask `g` 获取独立 `Session`，并在请求结束时关闭。不得在全局变量中缓存 SQLAlchemy `Session` 或原始 pyodbc 连接。

## 11. 故障排查建议

常见问题与排查方向：

- 无法登录：先检查账号密码，再检查员工是否已离职，最后检查角色权限
- 无法销售：先确认商品状态，再确认批次未过期且 `ShelfStock > 0`
- 无法回退入库：通常是原入库数量已被消耗，无法再安全回退
- 作废审批失败：优先检查订单状态是否处于 `待作废审批`
- 报表口径异常：优先核对订单状态，确认 `已作废` 订单是否已从有效销售额中剔除
- 日志缺失：检查关键写操作是否通过统一事务与 `AuditLogService` 入口提交
