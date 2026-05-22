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
| GET | `/products/new` | 新增商品主数据页 | 管理员、仓储员 |
| POST | `/products` | 新增商品主数据 | 管理员、仓储员 |
| GET | `/products/{productId}/edit` | 编辑商品主数据页 | 管理员、仓储员 |
| PATCH | `/products/{productId}` | 修改商品主数据与状态 | 管理员、仓储员 |
| GET | `/products/{productId}/batches/new` | 为已有商品新增批次页 | 管理员、仓储员 |
| POST | `/products/{productId}/batches` | 为已有商品新增批次主数据 | 管理员、仓储员 |
| GET | `/products/{productId}/batches/{batchId}/edit` | 编辑批次主数据页 | 管理员、仓储员 |
| PATCH | `/products/{productId}/batches/{batchId}` | 修改批次主数据 | 管理员、仓储员 |
| GET | `/products/{productId}/batches/{batchId}/qr` | 获取批次二维码 Data URI | 管理员、仓储员 |
| POST | `/products/{productId}/batches/{batchId}/archive` | 完结归档零库存批次 | 管理员、仓储员 |
| POST | `/products/{productId}/batches/{batchId}/restore` | 恢复已归档批次为活跃 | 管理员、仓储员 |
| GET | `/suppliers` | 供应商列表页 | 管理员、仓储员、财务 |
| POST | `/suppliers` | 新增供应商 | 管理员 |
| PATCH | `/suppliers/{supplierId}` | 修改或停用供应商 | 管理员 |
| GET | `/members` | 会员列表页 | 管理员、收银员 |
| POST | `/members` | 新增会员 | 管理员、收银员 |
| PATCH | `/members/{memberId}` | 修改会员信息 | 管理员、收银员 |
| DELETE | `/members/{memberId}` | 删除无消费记录会员 | 管理员、收银员 |

Product contract notes:
- 商品新增/编辑页面不得要求用户自由填写完整 `Unit` 文本；必须通过规格数量、规格单位、包装单位等受控字段生成规范化单位，例如 `500g/瓶`、`30个/箱`、`袋`。
- 服务端必须校验并规范化商品单位组件后再保存到 `Products.Unit`；应拒绝 `30个每箱`、`30/箱`、`三十个每盒` 等非规范单位表述。
- 规范化商品单位只描述每个整数销售单位的规格，不改变当前版本 POS 和库存动作数量必须为正整数的约束。
- 商品编辑只维护供应商、状态、商品名称、规范化单位、零售价和分类等商品主信息；商品编辑页面和 `/products/{productId}` 提交路径不得承载 `batch_id`、生产日期、到期日期、采购价、货架位置、`WarehouseStock` 或 `ShelfStock`。

Batch contract notes:
- 批次新增和批次编辑必须使用商品下的独立批次入口；新增批次必须绑定已存在商品，`BatchID` 全局唯一，编辑批次时 `BatchID` 只读且不可修改。
- 批次新增/编辑不得接收或修改 `ShelfLocation`、`shelf_area`、`shelf_number`、`shelf_level` 等货位字段；商品与批次页面只读展示当前货位，货位变更必须通过 `/shelf` 上架、转移、下架等库存作业完成并写入结构化库存日志。
- 新增批次默认 `WarehouseStock=0` 且 `ShelfStock=0`；真实到货数量必须通过 `/inventory/inbound` 登记。普通批次编辑中的库存字段只读或不提交，不能绕过 `stock.inbound`、上架、下架、报废或后续库存校正流水。
- `POST /products/{productId}/batches/{batchId}/archive` 仅允许归档 `WarehouseStock + ShelfStock = 0` 且当前 `BatchStatus=1` 的批次；成功后写入 `SystemLogs`。
- `POST /products/{productId}/batches/{batchId}/restore` 仅允许恢复当前 `BatchStatus=0` 的批次；成功后写入 `SystemLogs`。
- 以下场景必须返回 409：非零库存归档、重复归档、重复恢复、批次不属于指定商品、已归档批次参与入库/入库回退/报废/上架/转移/下架/销售/作废回滚等库存写入。
- 已归档批次默认不出现在商品批次列表、入库/报废下拉、货架工作台、库存报表、库存预警和 POS 可售批次候选中；显式包含已归档的管理视图和追溯查询除外。

QR contract notes:
- `GET /products/{productId}/batches/{batchId}/qr` 返回 `batchId`、`productId` 和 `qrLabel`（Base64 PNG Data URI）。二维码内容为批次号本身，不包含 URL、价格或有效期。
- 二维码由 `BatchLabelService.build_data_uri()` 实时生成，不依赖数据库存储字段，也不在 `ProductBatches` 表新增持久化列。
- 端点不写入 `SystemLogs`（纯读取操作）。
- 批次不属于指定商品时返回 409；批次或商品不存在时返回 404。

## Inventory Operations

| Method | Path | Purpose | Roles |
|--------|------|---------|-------|
| GET | `/inventory/inbound` | 入库登记页 | 仓储员、管理员 |
| GET | `/inventory/inbound/batch-preview` | 入库前活跃批次预览 | 仓储员、管理员 |
| POST | `/inventory/inbound` | 执行入库 | 仓储员、管理员 |
| POST | `/inventory/inbound/{recordId}/revert` | 入库回退 | 仓储员、管理员 |
| GET | `/inventory/scrap` | 库存报废页，可通过 `batch_id` 查询参数预选批次 | 仓储员、管理员 |
| GET | `/inventory/scrap/preview` | 报废前批次预检 | 仓储员、管理员 |
| POST | `/inventory/scrap` | 执行报废 | 仓储员、管理员 |
| GET | `/shelf` | 货架管理页 | 仓储员、管理员 |
| GET | `/shelf/{batchId}/edit` | 批次货架作业页 | 仓储员、管理员 |
| POST | `/shelf/putaway` | 上架 | 仓储员、管理员 |
| POST | `/shelf/transfer` | 货架转移 | 仓储员、管理员 |
| POST | `/shelf/remove` | 下架或暂存 | 管理员、仓储员 |

Shelf operation contract notes:
- 当前版本所有库存动作数量必须为正整数；`/inventory/inbound`、`/inventory/scrap`、`/shelf/putaway`、`/shelf/remove` 不得接受小数、零或负数数量。
- 当前版本最终不支持称重商品、小数库存或小数销售量；库存动作、销售数量和库存余额均以整数处理。
- 所有返回库存数量的 JSON 接口（包括库存预览、入库确认、报废确认、上架/下架确认、POS 商品查询、结账结果、销售详情、库存报表、预警、追溯等）必须将数量序列化为整数形式（如 `"quantity": 5`），不得输出 `5.000`、`"5.000"` 等小数尾数格式。
- 所有服务端渲染页面中展示的库存数量、货架数量、销售数量、订单明细数量必须为整数形式，不得显示 `.000` 尾数。
- 后端通过统一的 `format_quantity()` 辅助函数处理所有数量到字符串/JSON 的转换，禁止各 service 分散使用 `:.3f` 等小数格式化。
- `/inventory/inbound` 页面必须提供商品到已有批次的选择关系；当服务端收到 `product_id` 且该商品只有一个批次时可自动解析批次，存在多个批次时必须要求显式选择。
- `/inventory/inbound` 不创建批次、不修改批次主数据，也不接收生产日期、到期日期、采购价或货架位置等批次维护字段；页面只允许输入入库数量和备注，成功后只增加目标批次 `WarehouseStock` 并写入 `stock.inbound` 结构化日志。
- `GET /inventory/inbound/batch-preview` 只允许预览活跃批次；批次不存在或 `BatchStatus != 1` 时必须返回 404/409 或等价错误，不得返回已归档批次的生产日期、到期日期、库存或货位详情。
- `GET /inventory/scrap?batch_id={batchId}` 必须在页面初始渲染时预选对应活跃批次，并触发现有报废预检展示批次、商品、仓库库存、货架库存、货架位置和到期日期；查询参数只能作为页面预填辅助，最终 `POST /inventory/scrap` 仍必须重新校验批次存在、未归档、库存位置、正整数数量和报废原因。
- `/inventory/scrap/preview` 必须在最终报废前返回批次、商品、仓库库存、货架库存、货架位置和到期日期；预检不能替代最终 POST 的事务校验。
- `GET /shelf` 必须作为批次/货位列表与筛选页提供批次、商品、仓库库存、货架库存、当前货位、到期日期、可售状态、分页和进入批次作业页的入口；页面不得渲染上架、转移、下架动作表单，也不得要求用户自由填写完整货架位置文本。
- `GET /shelf` 必须支持按 `batch_id`、`product_id`、区域/货架/层位组件和 `state` 筛选；`state` 至少支持 `all`、`sellable`、`unsellable`，其中 `sellable` 表示未过期且 `ShelfStock > 0`。
- `GET /shelf` 必须支持 `page` 和 `page_size` 或等价分页参数；分页链接必须保留当前筛选条件，结果不得一次性渲染全部批次。
- `GET /shelf` 不接受或依赖 `selected_batch_id` 展开操作区；批次行的动作入口必须链接到 `/shelf/{batchId}/edit`，并保留必要返回查询参数。
- `GET /shelf/{batchId}/edit` 必须展示批次上下文，并渲染上架、转移、下架/暂存表单；表单必须携带隐藏 `batch_id`、正整数数量字段（适用于上架和下架）、区域/货架/层位组件（适用于上架和转移）和暂存不可售原因字段。
- `POST /shelf/putaway` 与 `POST /shelf/transfer` 必须提交并校验区域、货架、层位组件，服务端统一规范化为 `ShelfLocation`（例如 `A-03-02`）后写入批次和结构化日志。货架转移表示移动该批次当前全部货架库存的位置，不提供数量输入；需要部分移出可售范围时必须使用下架/暂存表单。
- 直接提交非法区域、货架、层位或绕过选择器提交任意 `shelf_location` 文本时，服务端必须拒绝并返回明确错误。
- “暂存不可售”在当前 SQL 结构中不新增独立库存字段：下架数量从 `ShelfStock` 移回 `WarehouseStock`，并通过 `stock.shelf_remove` 日志中的 `target_status=held_unavailable`、原因、来源货位和 `availability_effect=not_sellable_until_putaway` 标识隔离口径；POS 仍只销售 `ShelfStock`。

## Promotions

| Method | Path | Purpose | Roles |
|--------|------|---------|-------|
| GET | `/promotions` | 促销策略列表页 | 财务、管理员 |
| GET | `/promotions/new` | 新增促销策略页 | 财务、管理员 |
| GET | `/promotions/{strategyId}` | 促销策略详情页 | 财务、管理员 |
| GET | `/promotions/{strategyId}/edit` | 编辑促销策略页 | 财务、管理员 |
| POST | `/promotions` | 新增促销策略 | 财务、管理员 |
| PATCH | `/promotions/{strategyId}` | 修改促销策略 | 财务、管理员 |
| GET | `/promotions/active` | 当前生效促销查询 | 收银员、财务、管理员 |

Promotion contract notes:
- `GET /promotions` 必须支持 `q`、`status` 和 `permanent` 查询参数。`q` 用于按策略编号、策略名称、优惠类型、商品编号等关键字搜索；`status` 必须支持 `all`、`active`、`inactive`、`expired`、`not_started`，分别表示全部、启用、停用、已过期、未生效；`active` 筛选必须包含普通 `active` 和 `permanent-active`；`permanent=1` 表示仅查看 `IsPermanent=1` 的策略。非法值的回退或拒绝方式应与现有列表参数风格保持一致。
- 促销列表中的状态是业务展示状态，不等同于单一 `PromotionStrategies.Status` 字段，派生顺序必须固定：`Status=0` → `inactive`；否则 `StartTime > now` → `not_started`；否则 `IsPermanent=1 AND EndTime IS NULL` → `permanent-active`；否则 `EndTime < now` → `expired`；否则 → `active`。HTML 和 JSON 列表筛选必须使用同一口径，状态栏必须使用颜色标识区分。
- 列表页“仅看永久生效”复选框必须在点击后立即通过 `GET /promotions` 应用或取消 `permanent=1` 筛选，并保留当前 `q`、`status`、`start`、`end` 查询参数；不得要求用户再点击“筛选”按钮。
- `POST /promotions` 与 `PATCH /promotions/{strategyId}` 可接收表单或 JSON 中的 `permanent` 或 `permanent_effect` 布尔语义字段，用于表达永久生效；保存后必须落为 `IsPermanent=1` 且 `EndTime=NULL`，不再写入 `9999-12-31` 哨兵值。
- 当 `permanent` 或 `permanent_effect` 为真时，服务端必须忽略普通 `end_time` 输入并保存 `IsPermanent=1, EndTime=NULL`；`StartTime` 仍保存真实开始时间，永久生效不得读取、改写或放宽 `StartTime`。
- 当 `permanent` 或 `permanent_effect` 为假，或用户在编辑页取消永久生效时，服务端不得恢复旧 `EndTime`；必须要求提交有效 `end_time`，缺失时返回 400 校验错误，不再静默默认今天后 30 天。
- `POST /promotions` 与 `PATCH /promotions/{strategyId}` 必须校验 `StartTime` 不超过今天后推 1 年；非永久促销必须同时校验 `StartTime <= EndTime`。
- 促销策略时间属于业务配置时间。服务端保存日期型 `end_time` 时必须写入当天 `23:59:59`，不得使用 `time.max`、`23:59:59.999999` 或 `9999-12-31` 哨兵值；促销列表、详情、编辑页和 JSON API 的 `startTime`/`endTime` 不得展示小数秒。
- 促销 JSON 序列化必须区分机器字段与展示字段：`isPermanent` 为 boolean；`endTime` 为秒级 ISO string 或 null，且不得返回中文字符串或小数秒；`endTimeDisplay` 为展示字符串。永久促销必须返回 `{"isPermanent": true, "endTime": null, "endTimeDisplay": "永久生效"}`。

## POS & Sales

| Method | Path | Purpose | Roles |
|--------|------|---------|-------|
| GET | `/pos` | 收银台页面 | 收银员、管理员 |
| GET | `/api/pos/products` | 按商品编号查询可售批次候选 | 收银员、管理员 |
| GET | `/api/pos/batches/{batchId}` | 按批次查询商品信息 | 收银员、管理员 |
| GET | `/api/members/search` | 按手机号查询会员 | 收银员、管理员 |
| POST | `/api/pos/preview` | 预览当前购物车优惠与应付金额 | 收银员、管理员 |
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
| GET | `/alerts/export` | 库存预警 Excel 导出 | 仓储员、管理员 |
| GET | `/traceability/{batchId}` | 批次生命周期追踪 | 仓储员、管理员、财务 |
| GET | `/reports/sales` | 销售报表页 | 财务、管理员 |
| GET | `/reports/inventory` | 库存报表页 | 财务、仓储员、管理员 |
| GET | `/reports/export` | 报表导出 | 财务、管理员 |
| GET | `/system/logs` | 系统日志页 | 财务、管理员 |
| GET | `/system/logs/export` | 系统日志导出 | 财务、管理员 |
| GET | `/system/database-maintenance` | SQL Server `.bak` 备份与恢复维护页 | 管理员 |
| POST | `/system/backup` | 生成 SQL Server `.bak` 备份 | 管理员 |
| POST | `/system/restore` | 以维护模式执行 SQL Server `.bak` 恢复 | 管理员 |
| GET | `/api/help/{moduleName}` | 获取在线帮助 | 已登录员工 |

## Contract Notes

- `/api/pos/checkout` 必须输出最终使用的 `BatchID` 列表、订单号、金额汇总与已应用促销结果。
- `/api/pos/preview` 必须复用 `/api/pos/checkout` 的购物车行、会员解析、正整数数量、可售批次、库存上限和促销计算规则，并输出金额汇总与已应用促销结果；该接口为只读预览，不得创建 `Orders`/`OrderDetails`/`PromotionRelations`，不得扣减 `ProductBatches.ShelfStock`，不得增加 `Members.Points`，也不得写入结账类 `SystemLogs`。
- `/api/pos/products` 与 `/api/pos/batches/{batchId}` 返回的可售批次用于整数数量购物车；当前版本不提供称重/散装小数数量销售能力。`/api/pos/products` 必须返回默认 FEFO 批次标识，前端在 `/pos` 渲染快速添加默认批次操作，并保留候选批次人工添加。
- `/api/pos/products`、`/api/pos/batches/{batchId}`、`/api/pos/preview` 和 `/api/pos/checkout` 必须排除或拒绝已归档批次；若客户端直接提交已归档批次，服务端必须返回 409。
- `/api/pos/checkout` 的每条商品数量必须为正整数；服务端必须拒绝小数、零或负数数量，不能只依赖前端输入控件。
- `/api/pos/preview` 仅用于非空购物车；空购物车状态由 `/pos` 前端显示“添加商品后计算优惠”并继续允许会员绑定显示，提交结账仍必须被阻止。
- `/pos` 前端购物车草稿只能使用 `sessionStorage` 保存当前标签页的未结算购物车行；结账成功必须清空，且不得跨标签页、浏览器重启或保存会员绑定状态；促销预览不得把会员绑定状态写入草稿。
- `/pos` 一键清空购物车只清空当前购物车行、当前标签页草稿和促销预览，不得自动取消当前页面已经绑定的会员。
- `/pos` 数量增减和提交结账前必须刷新相关批次的当前可售库存；库存变化导致不足时，应更新页面库存提示并阻止继续提交。
- `/pos/checkout-result/{orderId}` 必须展示订单明细行小计；会员订单必须展示本单获得积分，散客订单说明不产生积分。
- `/api/members/search` 必须对短窗口重复手机号查询执行防枚举频率限制；触发限制时返回 429 或等价 JSON 错误，并记录 `member.search_throttled` 或等价审计日志，metadata 可包含 actor、来源、窗口和次数，但不得记录批量手机号列表。
- `/sales` 必须支持姓名关键词筛选，默认匹配收银员工姓名和会员姓名；分页和详情返回路径必须保留该筛选口径。
- `/reports/sales` 与 `/reports/export?report=sales` 的 `staff_id` 和 `batch_id` 查询参数必须支持部分编号模糊匹配；`product_id`、`supplier_id`、`status`、`start`、`end` 继续保持既有筛选口径。
- `/sales`、`/reports/sales` 和 `/reports/export?report=sales` 的用户可见交易时间统一显示到秒；未来新生成的销售业务时间写入秒级精度。
- 销售按日期筛选时必须使用半开区间：开始日期为 `>= 当天 00:00:00`，结束日期为 `< 次日 00:00:00`；不得使用 `23:59:59.999999` 作为结束边界，且必须覆盖历史已有小数秒的 `TransactionTime` 记录。
- 作废审批接口必须只允许管理员访问，并严格校验订单当前状态。审批驳回订单不得再次提交作废申请；如产品后续要求重新提交，必须先显式修订规格、契约和状态机。
- 所有删除接口都必须先执行“是否存在历史业务记录”的服务端校验。
- `/reports/export?report=inventory` 必须使用与 `/reports/inventory` 一致的筛选参数和结果口径。
- `/reports/inventory` 和 `/reports/export?report=inventory` 必须支持一致的状态筛选口径：`all`、`sellable`、`unsellable`；`sellable` 表示未过期且 `ShelfStock > 0`，`unsellable` 表示已过期或 `ShelfStock = 0`。
- `/reports/inventory`、`/reports/export?report=inventory` 和 `/alerts` 默认排除已归档批次；若库存报表提供包含已归档开关，页面和导出必须使用同一口径。
- `/traceability/{batchId}` 是已归档批次可见性的显式例外；追溯详情必须显示批次活跃/已归档状态标签，并继续保留完整生命周期记录。
- `/system/logs` 与 `/system/logs/export` 的 `staff_id` 查询参数必须支持部分员工编号模糊匹配；`operation_type`、`start`、`end` 继续保持既有筛选口径。
- `/system/logs`、批次追溯页面和其他审计类页面展示系统日志/审计/追溯时间时，必须保留历史小数秒语义但显示到小数点后 2 位；`/system/logs/export` 和未来审计/追溯导出必须显示到小数点后 5 位。
- 页面、JSON、Excel、报表、追溯和日志中的 `datetime` 输出必须调用统一格式化 helper；不得裸输出 `datetime.isoformat()`。
- `/alerts` 是预警发现与处理入口，不得直接执行库存写入。页面和 JSON 主列表必须按商品聚合，汇总同一商品所有活跃批次的仓库库存、货架库存和总库存，并展示阈值、预警类型、严重程度和处理建议。普通低库存等非到期预警不得展开所有普通批次，也不得提供商品汇总行级别的下架/报废动作。若同一商品同时命中低库存、临期、已过期、暂存不可售或不可售等多个类型，JSON 必须返回结构化 `recommendations` 数组，兼容 `recommendation` 字段不得丢失任何命中类型；页面应渲染为多条短建议或等价紧凑元素。
- `/alerts` 仅对临期或已过期批次提供批次级处理入口：单个到期风险批次可直接提供 `/shelf/{batchId}/edit` 和 `/inventory/scrap?batch_id={batchId}` 链接；多个到期风险批次必须通过“查看到期批次”或展开式批次列表逐批提供入口。批次追溯链接仍可指向 `/traceability/{batchId}`，但不得迫使主列表回退为每批次一行。JSON 必须提供 `expiryRiskSummary` 或等价字段，按风险类型和位置输出临期仓库数量、临期货架数量、过期仓库数量、过期货架数量；页面必须在“到期批次”列使用紧凑摘要承载这些字段，不得新增四个独立主表列。展开批次明细必须显示仓库库存、货架库存、货位和到期日。
- `GET /alerts/export` 必须独立于 `/reports/export`。仅管理员、仓储员可见/可调用；未登录用户、收银员和财务不得看到按钮或成功调用接口。响应必须是 `.xlsx` 文件，主 sheet 为“商品预警汇总”，字段至少包含商品编号、商品名称、供应商、仓库库存总和、货架库存总和、总库存、阈值、预警类型、严重程度、到期风险批次数、最近到期日、最近到期批次号、临期仓库数量、临期货架数量、过期仓库数量、过期货架数量和处理建议。若提供第二个 sheet“到期批次明细”，只能包含临期或已过期风险批次，字段至少包含商品编号、商品名称、批次号、仓库库存、货架库存、货位、到期日、剩余天数和建议操作。导出范围为当前筛选条件下全部商品预警结果，而非当前分页。HelpDoc 或页面提示必须说明页面为紧凑摘要，完整风险数量字段可通过 Excel 核对。

### Online Help Contract Notes

- `/api/help/{moduleName}` 必须根据当前登录员工身份返回帮助内容，并支持按角色追加差异化说明。
- 帮助标题和帮助正文必须优先来自 SQL Server `HelpDoc` 表，`moduleName` 必须稳定映射到 `HelpDoc.ModuleFileName`。
- 代码默认帮助文案只能作为兜底；课程验收时，任一已登录页面缺少对应 `HelpDoc` 数据都视为在线帮助覆盖缺口。
- 缺少 SQL `HelpDoc` 记录时，兜底标题和正文必须是用户友好的缺口提示，不得向普通用户展示 `sql/004_helpdoc_seed.sql` 路径、SQL Server 错误或部署技术细节；接口或页面可保留缺失 `moduleName` 与 `missing=true` 用于管理员定位。
- 所有已登录可访问页面必须提供统一前端帮助入口，例如右下角圆形帮助按钮；点击后应调用 `/api/help/{moduleName}` 并以弹窗展示 `HelpTitle` 与 `HelpContent`。
- 在线帮助验收必须逐页确认：页面有按钮、按钮可点击、弹窗可展示、当前页面 `moduleName` 有 SQL 数据支持。
- 促销管理本期拆分页面边界：`promotions.list` 覆盖 `/promotions` 列表页，`promotions.detail` 覆盖 `/promotions/{strategyId}` 详情页，`promotions.form` 覆盖 `/promotions/new` 和 `/promotions/{strategyId}/edit` 表单页。
- 货架管理本期拆分页面边界：`inventory.shelf` 覆盖 `/shelf` 列表与筛选页，`inventory.shelf.edit` 覆盖 `/shelf/{batchId}/edit` 批次作业页。

### Database Backup and Restore Contract Notes

- `/system/backup` 的当前目标语义为管理员触发 SQL Server 完整 `.bak` 备份；不得将 `.mdf` 或 `.ldf` 文件复制、下载或取出定义为 Web 管理功能。
- `GET /system/database-maintenance` 是备份/恢复唯一页面入口；`GET /system/logs` 只承载日志筛选、查看和导出，不显示 `.bak` 表单、恢复强确认控件或开发态覆盖审计表。
- `/system/backup` 必须只允许管理员访问，并在成功或失败后记录 `SystemLogs`；成功响应应包含备份文件名或路径、生成时间和结果状态。
- `/system/backup` 生成的 `.bak` 文件名必须在同库同秒连续触发时仍唯一；文件名应保留数据库名、备份类型、时间戳和 `.bak` 后缀，并限制为安全字符。
- `/system/backup` 应优先使用 SQL Server 实例默认备份目录；若部署环境需要显式覆盖，可通过应用配置 `SQL_SERVER_BACKUP_DIR` 指向 SQL Server 服务账号可写的目录。只有在无法获得 SQL Server 备份目录且不处于真实 SQL Server 环境时，才允许退回应用 `EXPORT_DIR`。
- `/system/backup` 不得仅以“`BACKUP DATABASE` 未抛异常”就返回成功；必须在成功响应前完成服务端校验，至少确认 `RESTORE HEADERONLY` 可读取备份头，且 `RESTORE VERIFYONLY WITH CHECKSUM` 通过。
- `/system/backup` 必须通过专用的非事务 SQL Server 维护连接执行；不得复用处于 ORM/会话事务中的连接执行 `BACKUP DATABASE`，否则会触发 SQL Server 3021。
- `/system/restore` 的当前目标语义为管理员通过 Web 管理界面导入 SQL Server `.bak` 文件或选择服务器可访问的 `.bak` 路径，并以真实 SQL Server 恢复覆盖当前业务库；不得仅以“读取 manifest 并登记日志”宣称真实恢复。
- `/system/restore` 必须只允许管理员访问，必须要求强确认，并必须在恢复前自动触发当前业务库安全备份；安全备份成功后才允许继续恢复。
- `/system/restore` 必须进入维护模式，阻止新的登录、结账、入库、作废审批、报表导出等业务请求，关闭或断开应用数据库连接，并在 SQL Server 获得恢复所需独占访问后执行恢复；维护模式状态不得只保存在单个 Python 进程内，必须让同一应用服务器上的多 worker/多进程可见，并用恢复锁拒绝并发恢复提交。
- `/system/restore` 的成功响应必须包含恢复来源、恢复完成时间、恢复前安全备份文件名或路径、连接重建结果和结果状态；失败响应必须包含失败阶段、失败原因和恢复前安全备份信息。
- `/system/restore` 的成功、失败、取消、维护模式进入/退出、安全备份和连接重建结果都必须写入 `SystemLogs`。

### T074-T080 Database Maintenance Page Boundary

- 管理员数据库维护入口为 `GET /system/database-maintenance`；该页面显示维护模式状态、SQL Server `.bak` 备份表单、恢复来源输入、恢复风险确认、强确认控件和最近结果。
- `GET /system/logs` 仅保留日期、操作员、操作类型筛选、日志分页和日志导出入口；操作员支持部分员工编号模糊匹配；财务仍可访问系统日志，但不可见数据库维护入口。
- route 层已有 `POST /system/backup` 与 `POST /system/restore`，且都通过 RBAC 限制为管理员；非管理员不得看到数据库维护入口，也不得调用写接口。
- 当前 service 层的 `create_backup` 已通过专用 autocommit SQL Server 维护连接执行真实 `BACKUP DATABASE ... TO DISK = N'...bak'`，并在返回成功前进一步执行 `RESTORE HEADERONLY` 与 `RESTORE VERIFYONLY WITH CHECKSUM` 校验，记录 `system.backup` 成功/失败日志；不再生成 JSON manifest 作为备份产物。备份路径优先取 SQL Server 实例默认备份目录，其次取配置 `SQL_SERVER_BACKUP_DIR`，最后才退回应用 `EXPORT_DIR`。
- 当前 service 层的 `restore_backup` 已改为真实 SQL Server `.bak` 恢复流程：恢复前要求强确认与风险勾选，自动触发当前库安全备份，进入跨进程共享维护模式，获取恢复锁，断开应用数据库连接，通过专用 master 维护连接执行 `RESTORE HEADERONLY`、`RESTORE FILELISTONLY` 和 `RESTORE DATABASE ... WITH REPLACE, RECOVERY, CHECKSUM`，并在恢复后重建连接。
- 当前 `app/templates/system/database_maintenance.html` 承载管理员专属 `.bak` 备份按钮、备份原因输入和结果展示位，也提供 `.bak` 上传、服务器路径输入、强确认控件、维护模式状态、恢复前安全备份状态和连接重建结果位。
- T076 已修改 `app/blueprints/system/routes.py`、`app/services/system_service.py`、`app/templates/system/logs.html` 与 `tests/contract/test_reporting_system_contract.py`，将备份从 JSON manifest 升级为管理员页面可触发的 SQL Server `.bak` 备份。
- T077 已修改 `app/blueprints/system/routes.py`、`app/services/system_service.py`、`app/templates/system/logs.html`、`tests/contract/test_reporting_system_contract.py` 与 `tests/integration/test_reporting_system_flow.py`，实现真实 `.bak` 恢复、强确认、恢复前安全备份、维护模式业务拦截和恢复结果审计；真实 SQL Server 连通验收由人工在目标数据库环境执行。
- T080 已将 HTML 恢复成功或失败后的 303 PRG 目标调整到 `GET /system/database-maintenance`，避免回车或刷新在日志页重复触发恢复。
