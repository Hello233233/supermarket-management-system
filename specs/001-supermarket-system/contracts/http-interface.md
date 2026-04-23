# HTTP Interface Contract: 超市进销存管理系统

## Contract Conventions

- 页面路由用于服务端渲染，数据写入接口用于提交业务动作
- 所有受保护接口都必须执行服务端 RBAC
- 所有关键写接口都必须写入 `SystemLogs`
- 所有涉及订单、库存、积分的关键写接口都必须在事务内执行

## Auth & Staff

| Method | Path | Purpose | Roles |
|--------|------|---------|-------|
| GET | `/login` | 登录页 | 公共 |
| POST | `/login` | 员工登录 | 公共 |
| POST | `/logout` | 员工登出 | 已登录员工 |
| GET | `/staff` | 员工管理列表页 | 管理员 |
| POST | `/staff` | 新增员工 | 管理员 |
| PATCH | `/staff/{staffId}` | 修改角色、密码、在职状态 | 管理员 |

## Product, Batch, Supplier, Member

| Method | Path | Purpose | Roles |
|--------|------|---------|-------|
| GET | `/products` | 商品与批次列表页 | 管理员、仓储员 |
| POST | `/products` | 新增商品与批次 | 管理员、仓储员 |
| PATCH | `/products/{productId}` | 修改商品资料与状态 | 管理员、仓储员 |
| GET | `/suppliers` | 供应商列表页 | 管理员、仓储员、财务 |
| POST | `/suppliers` | 新增供应商 | 管理员 |
| PATCH | `/suppliers/{supplierId}` | 修改或停用供应商 | 管理员 |
| GET | `/members` | 会员列表页 | 管理员、收银员 |
| POST | `/members` | 新增会员 | 管理员、收银员 |
| PATCH | `/members/{memberId}` | 修改会员信息 | 管理员、收银员 |
| DELETE | `/members/{memberId}` | 删除无消费记录会员 | 管理员、收银员 |

## Inventory Operations

| Method | Path | Purpose | Roles |
|--------|------|---------|-------|
| GET | `/inventory/inbound` | 入库登记页 | 仓储员、管理员 |
| POST | `/inventory/inbound` | 执行入库 | 仓储员、管理员 |
| POST | `/inventory/inbound/{recordId}/revert` | 入库回退 | 仓储员、管理员 |
| POST | `/inventory/scrap` | 执行报废 | 仓储员、管理员 |
| GET | `/shelf` | 货架管理页 | 仓储员、管理员 |
| POST | `/shelf/putaway` | 上架 | 仓储员、管理员 |
| POST | `/shelf/transfer` | 货架转移 | 仓储员、管理员 |
| POST | `/shelf/remove` | 下架或暂存 | 管理员、仓储员 |

## Promotions

| Method | Path | Purpose | Roles |
|--------|------|---------|-------|
| GET | `/promotions` | 促销管理页 | 财务、管理员 |
| POST | `/promotions` | 新增促销策略 | 财务、管理员 |
| PATCH | `/promotions/{strategyId}` | 修改促销策略 | 财务、管理员 |
| GET | `/promotions/active` | 当前生效促销查询 | 收银员、财务、管理员 |

## POS & Sales

| Method | Path | Purpose | Roles |
|--------|------|---------|-------|
| GET | `/pos` | 收银台页面 | 收银员、管理员 |
| GET | `/api/pos/products` | 按商品编号查询可售批次候选 | 收银员、管理员 |
| GET | `/api/pos/batches/{batchId}` | 按批次查询商品信息 | 收银员、管理员 |
| GET | `/api/members/search` | 按手机号查询会员 | 收银员、管理员 |
| POST | `/api/pos/checkout` | 提交结账事务 | 收银员、管理员 |
| GET | `/sales` | 销售流水页 | 收银员、财务、管理员 |
| GET | `/sales/{orderId}` | 查看订单详情 | 收银员、财务、管理员 |
| POST | `/sales/{orderId}/void-request` | 发起作废申请 | 收银员、管理员 |
| POST | `/sales/{orderId}/void-approve` | 批准作废 | 管理员 |
| POST | `/sales/{orderId}/void-reject` | 驳回作废 | 管理员 |

## Alert, Traceability, Reporting, System

| Method | Path | Purpose | Roles |
|--------|------|---------|-------|
| GET | `/alerts` | 库存预警页面 | 仓储员、管理员 |
| GET | `/traceability/{batchId}` | 批次生命周期追踪 | 仓储员、管理员、财务 |
| GET | `/reports/sales` | 销售报表页 | 财务、管理员 |
| GET | `/reports/inventory` | 库存报表页 | 财务、仓储员、管理员 |
| GET | `/reports/export` | 报表导出 | 财务、管理员 |
| GET | `/system/logs` | 系统日志页 | 财务、管理员 |
| GET | `/system/logs/export` | 系统日志导出 | 财务、管理员 |
| POST | `/system/backup` | 生成 SQL Server `.bak` 备份 | 管理员 |
| POST | `/system/restore` | 以维护模式执行 SQL Server `.bak` 恢复 | 管理员 |
| GET | `/api/help/{moduleName}` | 获取在线帮助 | 已登录员工 |

## Contract Notes

- `/api/pos/checkout` 必须输出最终使用的 `BatchID` 列表、订单号、金额汇总与已应用促销结果。
- 作废审批接口必须只允许管理员访问，并严格校验订单当前状态。
- 所有删除接口都必须先执行“是否存在历史业务记录”的服务端校验。
- `/reports/export?report=inventory` 必须使用与 `/reports/inventory` 一致的筛选参数和结果口径。
- 预警商品报表导出本轮不进入实现，当前 `/alerts` 页面不显示导出按钮。规格决策为后续采用独立 `GET /alerts/export`，不扩展 `/reports/export`；未来仅管理员、仓储员可见/可调用，筛选参数与 `/alerts` 一致，至少包含预警类型/分类、商品编号、供应商编号、批次号、货架位置、到期日前、低库存阈值和是否包含过期批次；Excel 字段至少包含预警类型、紧急程度、批次号、商品编号、商品名称、供应商、仓库库存、货架库存、货架位置、到期日期、剩余天数、触发阈值和处理建议；导出范围为当前筛选条件下全部结果，而非当前分页。

### Online Help Contract Notes

- `/api/help/{moduleName}` 必须根据当前登录员工身份返回帮助内容，并支持按角色追加差异化说明。
- 帮助标题和帮助正文必须优先来自 SQL Server `HelpDoc` 表，`moduleName` 必须稳定映射到 `HelpDoc.ModuleFileName`。
- 代码默认帮助文案只能作为兜底；课程验收时，任一已登录页面缺少对应 `HelpDoc` 数据都视为在线帮助覆盖缺口。
- 所有已登录可访问页面必须提供统一前端帮助入口，例如右下角圆形帮助按钮；点击后应调用 `/api/help/{moduleName}` 并以弹窗展示 `HelpTitle` 与 `HelpContent`。
- 在线帮助验收必须逐页确认：页面有按钮、按钮可点击、弹窗可展示、当前页面 `moduleName` 有 SQL 数据支持。

### Database Backup and Restore Contract Notes

- `/system/backup` 的当前目标语义为管理员触发 SQL Server 完整 `.bak` 备份；不得将 `.mdf` 或 `.ldf` 文件复制、下载或取出定义为 Web 管理功能。
- `/system/backup` 必须只允许管理员访问，并在成功或失败后记录 `SystemLogs`；成功响应应包含备份文件名或路径、生成时间和结果状态。
- `/system/restore` 的当前目标语义为管理员通过 Web 管理界面导入 SQL Server `.bak` 文件或选择服务器可访问的 `.bak` 路径，并以真实 SQL Server 恢复覆盖当前业务库；不得仅以“读取 manifest 并登记日志”宣称真实恢复。
- `/system/restore` 必须只允许管理员访问，必须要求强确认，并必须在恢复前自动触发当前业务库安全备份；安全备份成功后才允许继续恢复。
- `/system/restore` 必须进入维护模式，阻止新的登录、结账、入库、作废审批、报表导出等业务请求，关闭或断开应用数据库连接，并在 SQL Server 获得恢复所需独占访问后执行恢复。
- `/system/restore` 的成功响应必须包含恢复来源、恢复完成时间、恢复前安全备份文件名或路径、连接重建结果和结果状态；失败响应必须包含失败阶段、失败原因和恢复前安全备份信息。
- `/system/restore` 的成功、失败、取消、维护模式进入/退出、安全备份和连接重建结果都必须写入 `SystemLogs`。
