# Tasks: 超市进销存管理系统

**Input**: 设计文档来自 `specs/001-supermarket-system/`  
**Prerequisites**: `plan.md`, `spec.md`; 可选参考 `data-model.md`, `contracts/http-interface.md`, `research.md`, `quickstart.md`

**Tests**: 本任务清单包含契约测试、集成测试与关键单元测试，因为 `spec.md` 已显式给出独立测试场景，`plan.md` 也要求使用 `pytest`、Flask test client 与事务场景验证。  
**Organization**: 任务按依赖顺序组织为 Setup → Database & Foundational → Business Stories → Polish；用户故事部分仍保留 `[US#]` 标签以保持需求可追踪性。  
**Task Metadata**: 每条 checklist 行提供 Task ID 与描述；紧随其后的字段补充模块、输入依赖、输出产物与验收标准。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 可并行执行，且不会与未完成前置任务产生同文件冲突
- **[Story]**: 该任务归属的用户故事标签，例如 `US1`
- **Description**: 必须包含明确动作与精确文件路径

## Phase 1: Setup

**Purpose**: 建立与 `plan.md` 一致的 Flask 单体项目骨架、开发工具链与运行入口，供后续数据库和业务任务直接承接。

- [X] T001 Create Flask monolith package skeleton in `app/blueprints/auth/__init__.py`, `app/blueprints/staff/__init__.py`, `app/blueprints/pos/__init__.py`, `app/blueprints/products/__init__.py`, `app/blueprints/members/__init__.py`, `app/blueprints/suppliers/__init__.py`, `app/blueprints/inventory/__init__.py`, `app/blueprints/promotions/__init__.py`, `app/blueprints/sales/__init__.py`, `app/blueprints/reports/__init__.py`, `app/blueprints/system/__init__.py`, `app/blueprints/help/__init__.py`, `app/services/__init__.py`, `app/repositories/__init__.py`, `app/models/__init__.py`, `app/policies/__init__.py`, `app/utils/__init__.py`, `tests/unit/__init__.py`, `tests/integration/__init__.py`, `tests/contract/__init__.py`
  模块: `Setup / Skeleton`
  输入依赖: `specs/001-supermarket-system/plan.md`
  输出产物: 计划中的所有 Python 包与测试目录占位文件
  验收标准: 后续任务引用的包路径全部存在，目录结构与 `plan.md` 的 `Project Structure` 保持一致，不需要额外重排目录。

- [X] T002 Initialize project tooling in `requirements.txt`, `pyproject.toml`, `pytest.ini`, `.ruff.toml`
  模块: `Setup / Tooling`
  输入依赖: `specs/001-supermarket-system/plan.md`, `AGENTS.md`
  输出产物: 依赖清单、pytest 配置、ruff 配置
  验收标准: 文件中已覆盖 Flask、Jinja2、SQL Server 访问层、WTForms、二维码库、Excel 导出库、pytest 与 ruff，且测试与 lint 入口与仓库约定一致。

- [X] T003 [P] Create runtime bootstrap files in `run.py`, `.env.example`, `app/config.py`
  模块: `Setup / Runtime`
  输入依赖: `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/research.md`
  输出产物: 本地运行入口、环境变量模板、集中配置模块
  验收标准: 运行入口、数据库连接配置、会话密钥、日志路径和导出目录等基础配置位均已留出明确字段，后续服务任务无需再回填配置框架。

---

## Phase 2: Database & Foundational Modules

**Purpose**: 先落数据库语义、核心模型、RBAC、事务与共享服务，再为所有用户故事提供统一入口。  
**Critical**: 该阶段未完成前，不应开始任何 `[US#]` 业务实现任务。

- [X] T004 Create core SQL schema in `sql/001_core_schema.sql`
  模块: `Database / Schema`
  输入依赖: `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/data-model.md`
  输出产物: 核心建表脚本
  验收标准: `Staff`、`Suppliers`、`Products`、`ProductBatches`、`Members`、`Orders`、`OrderDetails`、`PromotionStrategies`、`PromotionRelations`、`SystemLogs`、`HelpDoc` 全部建表语句、主外键与关键非空约束完整落地。

- [X] T005 Create constraint and reference-data script in `sql/002_constraints_and_reference_data.sql`
  模块: `Database / Rules`
  输入依赖: `T004`, `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/data-model.md`
  输出产物: 状态枚举、检查约束、种子字典脚本
  验收标准: 固化 `OrderStatus=已完成/待作废审批/已作废/审批驳回` 四态、`EmploymentStatus`/`BusinessStatus`/`ProductStatus`/促销类型约束，并用状态控制替代带历史数据实体的物理删除路径。

- [X] T006 [P] Define staff, member, and supplier models in `app/models/staff.py`, `app/models/member.py`, `app/models/supplier.py`
  模块: `Foundational / Models`
  输入依赖: `T004`, `specs/001-supermarket-system/data-model.md`
  输出产物: 员工、会员、供应商模型定义
  验收标准: 模型字段、状态位、唯一性约束和历史保护语义与 `data-model.md` 完全对齐，可直接被 repository 层复用。

- [X] T007 [P] Define product and batch models in `app/models/product.py`, `app/models/product_batch.py`
  模块: `Foundational / Models`
  输入依赖: `T004`, `specs/001-supermarket-system/data-model.md`
  输出产物: 商品与批次模型定义
  验收标准: 明确 `WarehouseStock`、`ShelfStock`、`ShelfLocation`、有效期与 `BatchID` 约束，且能表达“单批次单活跃货架位置”规则。

- [X] T008 [P] Define order, order-detail, promotion, system-log, and help models in `app/models/order.py`, `app/models/order_detail.py`, `app/models/promotion.py`, `app/models/system_log.py`, `app/models/help_doc.py`
  模块: `Foundational / Models`
  输入依赖: `T004`, `specs/001-supermarket-system/data-model.md`
  输出产物: 交易、促销、日志、帮助模型定义
  验收标准: 订单状态迁移、促销关系粒度、日志结构化字段和帮助文档主键约定均可在模型层表达，不再依赖口头约定。

- [X] T009 [P] Implement application factory and SQL Server session lifecycle in `app/__init__.py` and `app/utils/db.py`
  模块: `Foundational / App Core`
  输入依赖: `T001`, `T003`, `T004`
  输出产物: Flask app factory、数据库连接与会话管理
  验收标准: blueprint 注册点、数据库会话创建/提交/回滚/关闭流程已集中封装，后续写接口可复用统一事务入口。

- [X] T010 [P] Implement shared config, error, form, and security helpers in `app/utils/errors.py`, `app/utils/forms.py`, `app/utils/security.py`
  模块: `Foundational / Shared Utilities`
  输入依赖: `T002`, `T003`
  输出产物: 通用异常、表单校验、密码/会话安全辅助模块
  验收标准: 后续业务表单、权限失败、库存校验失败与事务错误都能走统一异常和校验格式，不需要每个 blueprint 自行发明错误结构。

- [X] T011 Implement login/logout and RBAC guards in `app/blueprints/auth/routes.py`, `app/services/auth_service.py`, `app/policies/rbac.py`
  模块: `Foundational / Auth`
  输入依赖: `T006`, `T009`, `T010`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: 登录页、登录/登出处理、服务端角色校验策略
  验收标准: `/login`、`/logout` 以及受保护接口的角色拦截逻辑全部明确，离职员工被拒绝登录，且认证动作写入 `SystemLogs`。

- [X] T012 Implement staff administration in `app/blueprints/staff/routes.py`, `app/services/staff_service.py`, `app/templates/staff/list.html`, `app/templates/staff/form.html`
  模块: `Foundational / Staff`
  输入依赖: `T006`, `T011`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: 员工列表、新增、角色调整、在职状态维护页面与服务
  验收标准: 管理员可新增员工、修改角色、更新在职状态，离职状态更新与权限变更均产生日志，且不会绕过 RBAC。

- [X] T013 [P] Implement master-data repositories with history-aware deletion checks in `app/repositories/staff_repository.py`, `app/repositories/member_repository.py`, `app/repositories/supplier_repository.py`
  模块: `Foundational / Repositories`
  输入依赖: `T006`
  输出产物: 员工、会员、供应商数据访问层
  验收标准: 仓库接口可支持唯一性查询、状态更新、历史业务记录存在性校验，为“有历史数据不得物理删除”规则提供统一支撑。

- [X] T014 [P] Implement product and batch repositories with locking-ready stock reads in `app/repositories/product_repository.py`, `app/repositories/product_batch_repository.py`
  模块: `Foundational / Repositories`
  输入依赖: `T007`
  输出产物: 商品、批次数据访问层
  验收标准: repository 已提供按商品查询候选批次、按 `BatchID` 加载库存、按事务上下文锁定批次行等能力，可支撑 FEFO、入库、上架、结账和作废回滚。

- [X] T015 [P] Implement order, promotion, system-log, and help repositories in `app/repositories/order_repository.py`, `app/repositories/promotion_repository.py`, `app/repositories/system_repository.py`
  模块: `Foundational / Repositories`
  输入依赖: `T008`
  输出产物: 订单、促销、日志、帮助文档数据访问层
  验收标准: 仓库接口已支持订单主从写入、促销命中记录、日志筛选、帮助内容按模块读取，后续故事无需再补基础查询封装。

- [X] T016 [P] Implement transactional unit-of-work and audit logging in `app/services/unit_of_work.py`, `app/services/audit_log_service.py`
  模块: `Foundational / Transactions`
  输入依赖: `T009`, `T015`
  输出产物: 统一事务包装器、结构化审计日志服务
  验收标准: 所有关键写操作都可通过一个共享事务边界同时提交业务数据与 `SystemLogs`，并能结构化记录 `BatchID`、数量变化、来源单据与操作人。

- [X] T017 [P] Implement shared stock and points domain services in `app/services/stock_service.py`, `app/services/points_service.py`
  模块: `Foundational / Domain Services`
  输入依赖: `T014`, `T016`, `specs/001-supermarket-system/research.md`
  输出产物: 批次库存变更服务、会员积分增减服务
  验收标准: 库存服务强制区分 `WarehouseStock` 与 `ShelfStock`，只允许通过显式动作修改库存；积分服务支持结账加分与作废回滚，且都可挂入统一事务。

**Checkpoint**: 数据库语义、认证/RBAC、共享事务、库存与积分核心服务已经就位；后续故事可以按业务能力拆分推进。

---

## Phase 3: User Story 2 - 批次库存与货架流转 (Priority: P1, scheduled first for dependency order)

**Goal**: 让仓储员和管理员围绕 `BatchID` 完成入库、上架、转移、下架和报废，并保证库存真值与日志可追溯。  
**Independent Test**: 仓储员登记入库后，将部分数量上架、转移货架位置、执行报废与下架，系统能正确维护 `WarehouseStock`、`ShelfStock` 与 `SystemLogs`。

### Tests for User Story 2

> 先编写这些测试，并确保在功能实现前处于失败状态。

- [X] T018 [P] [US2] Create contract tests for product, supplier, inbound, scrap, and shelf endpoints in `tests/contract/test_inventory_contract.py`
  模块: `US2 / Contract Tests`
  输入依赖: `T011`, `T012`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: 库存与主数据接口契约测试
  验收标准: 覆盖 `/products`、`/suppliers`、`/inventory/inbound`、`/inventory/inbound/{recordId}/revert`、`/inventory/scrap`、`/shelf/putaway`、`/shelf/transfer`、`/shelf/remove` 的角色与输入输出约束。

- [X] T019 [P] [US2] Create integration tests for inbound-to-shelf flow in `tests/integration/test_inventory_flow.py`
  模块: `US2 / Integration Tests`
  输入依赖: `T017`, `specs/001-supermarket-system/quickstart.md`
  输出产物: 入库、上架、转移、报废、下架集成测试
  验收标准: 测试能验证仓库库存增加、货架库存迁移、单活跃 `ShelfLocation`、报废减少库存以及结构化日志留痕。

### Implementation for User Story 2

- [X] T020 [US2] Implement supplier management and disable-only workflow in `app/blueprints/suppliers/routes.py`, `app/services/supplier_service.py`, `app/templates/suppliers/list.html`, `app/templates/suppliers/form.html`
  模块: `US2 / Supplier`
  输入依赖: `T013`, `T018`, `T019`
  输出产物: 供应商列表、新增、编辑、停用页面与服务
  验收标准: 已停用供应商不能参与新入库，有历史进货记录的供应商不出现物理删除路径，并且更新动作写入日志。

- [X] T021 [US2] Implement product, batch, and QR label maintenance in `app/blueprints/products/routes.py`, `app/services/product_service.py`, `app/services/batch_label_service.py`, `app/templates/products/list.html`, `app/templates/products/form.html`
  模块: `US2 / Product & Batch`
  输入依赖: `T014`, `T018`, `T019`
  输出产物: 商品与批次维护页面、批次二维码生成服务
  验收标准: 商品状态、批次日期、`BatchID` 唯一性和二维码生成均可维护，下架商品不会再被标记为可售候选。
  后续修订: 2026-05-11 人工核对确认商品主数据、批次主数据和库存作业职责需要拆分；本任务的“商品与批次维护页面”口径由 Phase 13 / `T100-T113` 接管，不再作为“商品编辑表单底部混合新增/编辑批次”的验收依据。

- [X] T022 [US2] Implement inbound and inbound-revert workflows in `app/blueprints/inventory/routes.py`, `app/services/inbound_service.py`, `app/templates/inventory/inbound.html`
  模块: `US2 / Inbound`
  输入依赖: `T017`, `T020`, `T021`, `T018`, `T019`
  输出产物: 入库登记页、入库服务、入库回退逻辑
  验收标准: 入库只增加 `WarehouseStock`，回退只冲销对应入库影响并保留日志，且不会删除原始业务痕迹。

- [X] T023 [US2] Implement scrap workflow with unsold-stock validation in `app/blueprints/inventory/routes.py`, `app/services/scrap_service.py`, `app/templates/inventory/scrap.html`
  模块: `US2 / Scrap`
  输入依赖: `T017`, `T021`, `T022`, `T018`, `T019`
  输出产物: 报废页面与报废服务
  验收标准: 报废仅作用于允许处理的批次库存，记录报废数量与原因，库存变化与日志提交保持事务一致。

- [X] T024 [US2] Implement putaway, transfer, and shelf remove workflows in `app/blueprints/inventory/routes.py`, `app/services/shelf_service.py`, `app/templates/inventory/shelf.html`
  模块: `US2 / Shelf`
  输入依赖: `T017`, `T021`, `T022`, `T018`, `T019`
  输出产物: 上架、转移、下架页面与服务
  验收标准: 上架将库存从 `WarehouseStock` 转入 `ShelfStock`，转移更新唯一活跃货架位置，下架后批次不再参与可售库存与预警展示。

**Checkpoint**: 库存流转闭环可独立运行，且后续 POS、作废与追溯都能复用该批次库存真值。

---

## Phase 4: User Story 1 - 收银结账与会员积分 (Priority: P1)

**Goal**: 让收银员按商品编号或 `BatchID` 完成购物车、会员绑定、促销计算和结账事务。  
**Independent Test**: 使用已上架批次进行一次含会员、商品促销和整单满减的结账，订单、明细、促销关系、货架库存和积分应一次性同步更新。

### Tests for User Story 1

> 先编写这些测试，并确保在功能实现前处于失败状态。

- [X] T025 [P] [US1] Create POS contract tests in `tests/contract/test_pos_contract.py`
  模块: `US1 / Contract Tests`
  输入依赖: `T011`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: POS 与会员检索接口契约测试
  验收标准: 覆盖 `/pos`、`/api/pos/products`、`/api/pos/batches/{batchId}`、`/api/members/search`、`/api/pos/checkout` 的角色限制、输入参数和响应字段。

- [X] T026 [P] [US1] Create checkout integration tests in `tests/integration/test_checkout_flow.py`
  模块: `US1 / Integration Tests`
  输入依赖: `T017`, `T024`, `specs/001-supermarket-system/quickstart.md`
  输出产物: 结账主流程集成测试
  验收标准: 覆盖 FEFO 选批、扫码直取 `BatchID`、同批次重复加入合并、库存不足拦截、会员积分增加以及促销顺序 `商品促销 -> 会员折扣 -> 满减`。

### Implementation for User Story 1

- [X] T027 [US1] Implement member search and restricted delete flows in `app/blueprints/members/routes.py`, `app/services/member_service.py`, `app/templates/members/list.html`, `app/templates/members/form.html`
  模块: `US1 / Member`
  输入依赖: `T013`, `T025`, `T026`
  输出产物: 会员列表、新增、编辑、手机号检索、受限删除能力
  验收标准: 有消费记录的会员不可删除，历史订单不受会员资料更新影响，并可按手机号供收银台快速绑定。

- [X] T028 [US1] Implement promotion evaluation pipeline and active-promotion query in `app/services/promotion_engine.py`, `app/blueprints/promotions/routes.py`
  模块: `US1 / Promotion Engine`
  输入依赖: `T015`, `T025`, `T026`, `specs/001-supermarket-system/research.md`
  输出产物: 促销判定服务、当前生效促销查询接口
  验收标准: 同一商品同一时刻只命中一种商品级促销，会员折扣与商品促销互斥取优，整单满减最后执行，并能输出订单维度的优惠结果。

- [X] T029 [US1] Implement POS catalog lookup APIs with FEFO and manual batch override in `app/blueprints/pos/routes.py`, `app/services/pos_catalog_service.py`
  模块: `US1 / POS Lookup`
  输入依赖: `T014`, `T024`, `T025`, `T026`
  输出产物: 商品编号查询候选批次接口、`BatchID` 查询接口
  验收标准: 商品编号查询默认返回按先到期先出排序的可售批次，扫码查询直接锁定指定 `BatchID`，且过期、下架或 `ShelfStock=0` 的批次不会进入可售结果。

- [X] T030 [US1] Implement cashier cart page and interactions in `app/templates/pos/index.html`, `app/static/js/pos.js`, `app/static/css/pos.css`
  模块: `US1 / POS UI`
  输入依赖: `T027`, `T028`, `T029`, `T025`, `T026`
  输出产物: 收银台页面、购物车前端交互、金额摘要展示
  验收标准: 支持增减商品、移除行、同批次商品合并、绑定会员、展示优惠明细与应付金额，且所有库存校验以前后端双重校验完成。

- [X] T031 [US1] Implement checkout transaction and receipt summary in `app/services/checkout_service.py`, `app/blueprints/pos/routes.py`, `app/templates/pos/checkout_result.html`
  模块: `US1 / Checkout`
  输入依赖: `T016`, `T017`, `T027`, `T028`, `T029`, `T030`, `T025`, `T026`
  输出产物: 结账事务服务、结账接口、结账结果页
  验收标准: 一次提交内完成 `Orders`、`OrderDetails`、`PromotionRelations` 写入，扣减对应批次 `ShelfStock`、增加会员积分并写日志；订单明细必须保存实际 `BatchID`。

**Checkpoint**: 已具备可演示的收银闭环；在有准备好的库存数据时，US1 可以独立交付给收银员试用。

---

## Phase 5: User Story 3 - 销售查询与作废审批 (Priority: P2)

**Goal**: 让收银员、财务和管理员按权限查询订单、发起作废申请并执行审批。  
**Independent Test**: 对已完成订单提交作废申请，再分别执行批准与驳回，验证状态机、库存回滚、积分回滚和有效销售口径是否正确。

### Tests for User Story 3

> 先编写这些测试，并确保在功能实现前处于失败状态。

- [X] T032 [P] [US3] Create sales and void contract tests in `tests/contract/test_sales_contract.py`
  模块: `US3 / Contract Tests`
  输入依赖: `T011`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: 销售列表、详情与作废审批接口契约测试
  验收标准: 覆盖 `/sales`、`/sales/{orderId}`、`/sales/{orderId}/void-request`、`/sales/{orderId}/void-approve`、`/sales/{orderId}/void-reject` 的权限与请求响应约束。

- [X] T033 [P] [US3] Create void approval integration tests in `tests/integration/test_void_flow.py`
  模块: `US3 / Integration Tests`
  输入依赖: `T031`, `specs/001-supermarket-system/quickstart.md`
  输出产物: 作废申请、批准、驳回集成测试
  验收标准: 覆盖重复提交拦截、合法状态迁移、批准后库存与积分回滚、驳回后不回滚以及“仅支持整单作废”的约束。

### Implementation for User Story 3

- [X] T034 [US3] Implement sales list and detail queries in `app/blueprints/sales/routes.py`, `app/services/sales_query_service.py`, `app/templates/sales/list.html`, `app/templates/sales/detail.html`
  模块: `US3 / Sales Query`
  输入依赖: `T015`, `T031`, `T032`, `T033`
  输出产物: 销售流水页、订单详情页、过滤查询服务
  验收标准: 支持按时间、员工、订单状态筛选订单，并能查看订单明细、原始批次、促销结果和当前作废状态。

- [X] T035 [US3] Implement void-request workflow in `app/services/void_request_service.py`, `app/blueprints/sales/routes.py`
  模块: `US3 / Void Request`
  输入依赖: `T016`, `T034`, `T032`, `T033`
  输出产物: 作废申请服务与接口
  验收标准: 仅 `已完成` 订单可提交作废申请，`待作废审批` 和 `已作废` 状态重复提交会被拒绝，并生成审批待办日志。

- [X] T036 [US3] Implement void-approve transaction in `app/services/void_approval_service.py`, `app/blueprints/sales/routes.py`
  模块: `US3 / Void Approval`
  输入依赖: `T016`, `T017`, `T031`, `T035`, `T032`, `T033`
  输出产物: 作废批准服务与接口
  验收标准: 批准时严格按原始 `OrderDetails.BatchID` 回退 `ShelfStock`、回退该订单产生的会员积分、更新订单状态为 `已作废`，并确保订单不再计入有效销售额。

- [X] T037 [US3] Implement void-reject workflow in `app/services/void_rejection_service.py`, `app/blueprints/sales/routes.py`
  模块: `US3 / Void Rejection`
  输入依赖: `T016`, `T035`, `T032`, `T033`
  输出产物: 作废驳回服务与接口
  验收标准: 驳回只将订单状态更新为 `审批驳回`，不会回滚库存与积分，并保留审批说明与日志痕迹。

**Checkpoint**: 订单状态机与作废审批链路已经封闭，财务和管理员可以独立验证账务纠偏流程。

---

## Phase 6: User Story 4 - 促销、预警、报表与系统监督 (Priority: P3)

**Goal**: 补齐运营分析、预警追溯、报表导出、系统监督与在线帮助。  
**Independent Test**: 配置促销策略后，查看库存预警、查询批次生命周期、导出报表与系统日志，并验证不同角色看到的帮助内容差异。

### Tests for User Story 4

> 先编写这些测试，并确保在功能实现前处于失败状态。

- [X] T038 [P] [US4] Create reporting and system contract tests in `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Contract Tests`
  输入依赖: `T011`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: 促销、预警、报表、日志、备份与帮助接口契约测试
  验收标准: 覆盖 `/promotions`、`/promotions/active`、`/alerts`、`/traceability/{batchId}`、`/reports/sales`、`/reports/inventory`、`/reports/export`、`/system/logs`、`/system/backup`、`/system/restore`、`/api/help/{moduleName}`。

- [X] T039 [P] [US4] Create reporting and system integration tests in `tests/integration/test_reporting_system_flow.py`
  模块: `US4 / Integration Tests`
  输入依赖: `T024`, `T028`, `T031`, `T036`, `specs/001-supermarket-system/quickstart.md`
  输出产物: 促销管理、预警追溯、导出与日志集成测试
  验收标准: 测试能验证近效期/低库存预警、批次全链路追踪、作废订单从有效销售口径剔除、日志与导出结果一致。

### Implementation for User Story 4

- [X] T040 [US4] Implement promotion administration in `app/blueprints/promotions/routes.py`, `app/services/promotion_admin_service.py`, `app/templates/promotions/list.html`, `app/templates/promotions/form.html`
  模块: `US4 / Promotion Admin`
  输入依赖: `T028`, `T038`, `T039`
  输出产物: 促销策略管理页面、时间与状态校验、会员等级限制维护
  验收标准: 财务和管理员可维护促销策略生效期、适用商品、会员等级与策略状态，且不会破坏既定促销执行顺序。

- [X] T041 [US4] Implement alert queries in `app/blueprints/reports/routes.py`, `app/services/alert_service.py`, `app/templates/reports/alerts.html`
  模块: `US4 / Alerts`
  输入依赖: `T024`, `T038`, `T039`
  输出产物: 库存预警页面与查询服务
  验收标准: 低库存、临期、过期与不可售批次能按紧急程度展示，并区分“可售”“预警”“不可售”三种业务含义。
  后续修订: 2026-05-15 Phase 23 将 `/alerts` 主视图从普通批次级列表调整为商品聚合预警入口；T041 保留为历史基础实现，后续以 T220-T230 的商品聚合、到期风险批次入口和导出契约为准。

- [X] T042 [US4] Implement batch traceability aggregation in `app/blueprints/reports/routes.py`, `app/services/traceability_service.py`, `app/templates/reports/traceability.html`
  模块: `US4 / Traceability`
  输入依赖: `T022`, `T023`, `T024`, `T031`, `T036`, `T038`, `T039`
  输出产物: 批次生命周期查询页与聚合服务
  验收标准: 输入 `BatchID` 后可串起入库、上架、转移、销售、报废、作废回滚等动作，并能从日志中还原数量变化与来源单据。

- [X] T043 [US4] Implement report queries and Excel export in `app/blueprints/reports/routes.py`, `app/services/report_service.py`, `app/services/export_service.py`, `app/templates/reports/sales.html`, `app/templates/reports/inventory.html`
  模块: `US4 / Reporting`
  输入依赖: `T031`, `T036`, `T038`, `T039`
  输出产物: 销售报表、库存报表、Excel 导出服务
  验收标准: 支持按日期、商品、供应商、批次、员工和订单状态筛选，且 `已作废` 订单不计入有效销售报表口径，导出结果与页面查询一致。

- [X] T044 [US4] Implement system logs and backup/restore supervision in `app/blueprints/system/routes.py`, `app/services/system_service.py`, `app/templates/system/logs.html`
  模块: `US4 / System Supervision`
  输入依赖: `T016`, `T038`, `T039`
  输出产物: 系统日志查询页、日志导出、备份与恢复服务入口
  验收标准: 管理员和财务可按日期与操作员筛选日志，备份/恢复动作本身也会被记录到 `SystemLogs`，并保留下载或导出路径。

- [X] T045 [US4] Implement role-sensitive help delivery in `app/blueprints/help/routes.py`, `app/services/help_service.py`, `app/templates/help/panel.html`
  模块: `US4 / Help`
  输入依赖: `T015`, `T038`, `T039`
  输出产物: 在线帮助接口、帮助渲染面板、帮助读取服务
  验收标准: 同一路由可按当前员工角色返回差异化帮助内容，且帮助内容可按模块名稳定检索。

**Checkpoint**: 运营、财务和管理侧能力补齐，系统已具备监督、追溯与导出所需的基础工具。

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: 收敛跨故事质量、性能与验收资产，使实现阶段更容易稳定交付。

- [X] T046 [P] Add unit tests for promotion ordering, order-state transitions, and stock rollback guards in `tests/unit/test_promotion_engine.py`, `tests/unit/test_order_state_machine.py`, `tests/unit/test_stock_service.py`
  模块: `Polish / Unit Tests`
  输入依赖: `T028`, `T031`, `T036`, `T037`
  输出产物: 关键领域规则单元测试
  验收标准: 单元测试覆盖促销顺序、状态机非法迁移、整单作废限制、库存回滚到原始 `BatchID` 等高风险规则。

- [X] T047 [P] Add performance index and query-tuning script in `sql/003_performance_indexes.sql`
  模块: `Polish / Performance`
  输入依赖: `T004`, `T005`, `T034`, `T041`, `T042`, `T043`, `T044`
  输出产物: 关键查询索引与调优脚本
  验收标准: 为订单筛选、`BatchID` 查询、预警视图、日志筛选和导出路径补充必要索引，满足 `plan.md` 中常规查询 2 秒内返回的目标。

- [X] T048 [P] Write operations guide in `docs/operations.md`
  模块: `Polish / Operations`
  输入依赖: `T044`, `specs/001-supermarket-system/plan.md`
  输出产物: 运维操作文档
  验收标准: 文档明确软删除/停用策略、备份恢复注意事项、事务一致性约束和作废非退款边界，供开发与验收统一口径。

- [X] T049 [P] Update validation assets in `specs/001-supermarket-system/quickstart.md` and `docs/verification-checklist.md`
  模块: `Polish / Validation`
  输入依赖: `T018`, `T019`, `T025`, `T026`, `T032`, `T033`, `T038`, `T039`
  输出产物: 细化后的 quickstart 与验收证据清单
  验收标准: 快速验证文档可逐项映射到四个用户故事的独立验收路径，并为人工验收保留证据记录模板。

### Inventory Closure Decision Follow-up

> 以下任务补充 2026-04-21 库存、销售、收银与会员等级闭环决策口径；保留既有已完成任务状态，不重写历史任务。

- [X] T050 [US2] Refine shelf-remove semantics in `app/services/shelf_service.py`, `app/services/stock_service.py`, `app/templates/inventory/shelf.html`
  模块: `US2 / Shelf Closure`
  输入依赖: `T024`, `specs/001-supermarket-system/spec.md`
  输出产物: 下架目标选择与服务端处理口径
  验收标准: 下架不执行销毁语义；下架支持“转回仓库”和“暂存不可售”，并记录批次、数量、原因、目标状态和操作人。

- [X] T051 [US2] Refine scrap semantics in `app/services/scrap_service.py`, `app/services/stock_service.py`, `app/templates/inventory/scrap.html`
  模块: `US2 / Scrap Closure`
  输入依赖: `T023`, `T050`, `specs/001-supermarket-system/spec.md`
  输出产物: 与下架语义分离的报废处理
  验收标准: 只有报废会扣减库存；报废必须记录原因、位置、数量、批次和操作结果，并能与下架记录区分。

- [X] T052 [US2] Validate inbound remark logging in `app/services/inbound_service.py`, `tests/contract/test_inventory_contract.py`
  模块: `US2 / Inbound Remark`
  输入依赖: `T022`, `specs/001-supermarket-system/spec.md`
  输出产物: 入库备注日志口径验证
  验收标准: 入库备注仅写入结构化日志元数据，不作为独立入库业务字段，不改变 `ProductBatches` 库存口径。

- [X] T053 [US4] Extend inventory lifecycle validation in `app/services/traceability_service.py`, `app/services/alert_service.py`, `tests/integration/test_reporting_system_flow.py`
  模块: `US4 / Traceability & Alerts`
  输入依赖: `T041`, `T042`, `T050`, `T051`, `T052`
  输出产物: 库存生命周期与预警验收补充
  验收标准: 批次追溯能区分入库、入库回退、上架、下架转回仓库、暂存不可售、报废、销售和作废回滚；预警展示不把下架暂存批次混同为普通可售低库存或临期预警。

- [X] T054 [US3] Harden void approval concurrency guard in `app/repositories/order_repository.py`, `app/services/void_approval_service.py`, `app/services/void_rejection_service.py`
  模块: `US3 / Void Concurrency`
  输入依赖: `T016`, `T017`, `T036`, `T037`, `specs/001-supermarket-system/spec.md`
  输出产物: 作废审批订单锁定读取、事务内状态复核、重复审批拒绝逻辑
  验收标准: 批准/驳回必须在事务内锁定目标订单并复核状态；同一订单被重复批准或并发批准时，只允许第一次成功，后续请求返回冲突错误，库存与积分不发生第二次变化。

- [X] T055 [US3] Add SQL Server void acceptance checklist in `docs/verification-checklist.md` or `specs/001-supermarket-system/quickstart.md`
  模块: `US3 / SQL Server Acceptance`
  输入依赖: `T033`, `T036`, `T037`, `T054`
  输出产物: SQL Server 作废验收步骤与证据清单
  验收标准: 验收步骤覆盖创建订单、提交作废、批准作废、重复批准拒绝、驳回作废、库存回滚、积分回滚、日志记录、已作废订单不计入有效销售额；每一步明确需要查询的 SQL Server 表和预期字段值。

- [X] T056 [US3] Execute and record SQL Server void acceptance evidence
  模块: `US3 / SQL Server Acceptance`
  输入依赖: `T055`
  输出产物: SQL Server 验收记录
  验收标准: 验收记录能证明至少一笔批准作废订单完成状态、库存、积分、日志同步更新；至少一次重复审批或并发审批被拒绝且未造成二次回滚。

- [X] T057 [US1] Improve USB HID batch scan workflow in `app/templates/pos/index.html` and `app/static/js/pos.js`
  模块: `US1 / POS HID Scan`
  输入依赖: `T029`, `T030`, `specs/001-supermarket-system/spec.md`
  输出产物: 批次扫码输入框自动聚焦、Enter 触发查询、有效批次快捷加入购物车、错误提示与连续扫码状态处理
  验收标准: 收银员打开收银台后可直接扫码；扫码枪输入 `BatchID` 并回车后，无需鼠标点击即可查询并加入购物车；无效批次、不可售批次和库存不足批次不会加入购物车，并显示错误信息。

- [X] T058 [US1] Add POS scan acceptance coverage in `tests/contract/test_pos_contract.py` and manual verification notes
  模块: `US1 / POS HID Scan Acceptance`
  输入依赖: `T057`
  输出产物: 扫码行为验收用例与人工扫码验证说明
  验收标准: 自动化测试至少覆盖 `/api/pos/batches/{batchId}` 的有效/无效响应；人工验收说明覆盖真实 USB HID 扫码枪或键盘模拟输入 Enter 的连续扫码路径。

- [X] T059 [US1] Add centralized member-level rules and resolver in `app/services/member_level_service.py` or equivalent config module
  模块: `US1 / Member Level Rules`
  输入依赖: `T027`, `T028`, `specs/001-supermarket-system/spec.md`
  输出产物: 会员等级规则配置、按积分解析等级的服务、未定义等级校验
  验收标准: 系统存在唯一的会员等级规则来源；给定不同积分值时能稳定解析出对应 `MemberLevel`；未定义等级不能被促销策略误用。

- [X] T060 [US1] Recalculate member level on points changes in `app/services/points_service.py` and member point edits in `app/services/member_service.py`
  模块: `US1 / Member Level Rules`
  输入依赖: `T059`, `T031`, `T036`
  输出产物: 结账加积分、作废回滚积分、管理员调整积分后的等级自动更新
  验收标准: 会员结账后积分跨过等级门槛时等级自动提升；作废回滚后积分低于门槛时等级自动回退；手动编辑积分后等级与规则保持一致。

- [X] T061 [US1] Add member-level rule tests in `tests/unit/test_member_service.py` and `tests/unit/test_promotion_engine.py`
  模块: `US1 / Member Level Rules`
  输入依赖: `T059`, `T060`
  输出产物: 等级解析、积分变更重算、促销会员等级命中的单元测试
  验收标准: 测试覆盖全部六级会员等级边界、结账后升级、作废后降级、未定义会员等级促销配置被拒绝或不生效。

- [X] T062 [US2] Verify and harden product edit workflow in `app/blueprints/products/routes.py`, `app/services/product_service.py`, `app/templates/products/form.html`, `tests/contract/test_inventory_contract.py`
  模块: `US2 / Product Edit Closure`
  输入依赖: `T018`, `T021`, `specs/001-supermarket-system/spec.md`
  输出产物: 商品编辑页与更新提交的验证覆盖
  验收标准: `/products/S00001/edit` 可打开并提交有效修改；无效供应商、停用供应商、非法价格、非法日期、非法库存、重复或跨商品批次等错误输入被服务端拒绝，且不会产生部分更新。
  后续修订: 2026-05-11 人工核对确认 `/products/{productId}/edit` 只应编辑商品主信息；批次日期、批次号、采购价、库存和货架位置校验应迁移到独立新增/编辑批次任务，普通商品编辑不得再作为库存或批次主数据入口。2026-05-20 Phase 26 进一步收口：`ShelfLocation` 不再作为普通批次新增/编辑字段，只能通过货架作业维护。

- [X] T063 [US2] Complete supplier disable UI workflow in `app/blueprints/suppliers/routes.py`, `app/services/supplier_service.py`, `app/templates/suppliers/list.html`, `app/templates/suppliers/form.html`, `tests/contract/test_inventory_contract.py`
  模块: `US2 / Supplier Disable Closure`
  输入依赖: `T020`, `T022`, `specs/001-supermarket-system/spec.md`
  输出产物: 管理员可操作的供应商停用入口与验收覆盖
  验收标准: 管理员可从供应商管理界面停用供应商；非管理员不可见或不可执行停用；停用后状态在列表/编辑页可见，新的入库提交会被拒绝，并写入系统日志。

- [X] T064 [US2] Add product list search and pagination using existing member/supplier list patterns in `app/repositories/product_repository.py`, `app/services/product_service.py`, `app/blueprints/products/routes.py`, `app/templates/products/list.html`, `tests/contract/test_inventory_contract.py`
  模块: `US2 / Product List Closure`
  输入依赖: `T021`, `T027`, `T020`
  输出产物: 商品列表搜索、分页和 UI 一致性补齐
  验收标准: 商品列表支持按商品编号、名称、分类等字段搜索并分页；分页越界会回退到有效页；UI 复用会员/供应商列表页已有搜索与分页交互模式，不引入新的不一致实现。

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1: Setup** 无前置依赖，可立即开始。
- **Phase 2: Database & Foundational Modules** 依赖 Phase 1，且阻塞所有业务故事。
- **Phase 3: US2** 依赖 Phase 2；之所以排在 US1 之前，是因为批次库存真值和货架流转是收银、作废、预警与追溯的共同基础。
- **Phase 4: US1** 依赖 Phase 2；如果已通过种子数据准备可售批次，可与 US2 局部并行，否则建议在 `T022-T024` 完成后推进。
- **Phase 5: US3** 依赖 US1，因为必须存在真实订单后才能验证查询与作废审批。
- **Phase 6: US4** 依赖 US2、US1、US3 的数据闭环，其中促销管理子集可在 US1 的促销引擎稳定后开始。
- **Phase 7: Polish** 依赖所有目标故事完成后统一收敛。

### User Story Dependencies

- **US2 (P1)**: 只依赖 foundational，可最先实现库存闭环。
- **US1 (P1)**: 只依赖 foundational；若希望使用完整后台维护路径准备数据，则再依赖 `T020-T024`。
- **US3 (P2)**: 依赖 `T031` 先产出订单，再基于真实订单完成作废审批。
- **US4 (P3)**: 依赖库存、订单与作废数据完整形成后，才能验证预警、追溯、报表和监督结果的一致性。

### Within Each User Story

- 契约测试与集成测试必须先写，并在实现前失败。
- 模型与 repository 先于服务层。
- 服务层先于 blueprint/page 层。
- 所有订单、库存、积分相关写操作必须通过统一事务入口提交。
- 所有历史数据保护规则必须先走服务端校验，再决定是停用/下架/离职还是允许删除。

---

## Parallel Opportunities

- `T003` 可与 `T002` 并行，因为只依赖目录骨架。
- `T006`、`T007`、`T008` 可并行定义模型文件。
- `T009` 与 `T010` 可并行搭建共享基础设施。
- `T013`、`T014`、`T015` 可并行实现 repository。
- 每个用户故事中的契约测试与集成测试任务可并行推进。
- US4 中的 `T041`、`T042`、`T043`、`T045` 可在 `T040` 完成后由不同人并行。

---

## Parallel Example: User Story 2

```text
T018 Contract tests for inventory endpoints
T019 Integration tests for inbound-to-shelf flow

T020 Supplier management
T021 Product/batch/QR maintenance
```

## Parallel Example: User Story 1

```text
T025 POS contract tests
T026 Checkout integration tests

T027 Member search and delete-guard flows
T028 Promotion evaluation pipeline
T029 POS catalog lookup APIs
```

## Parallel Example: User Story 4

```text
T038 Reporting/system contract tests
T039 Reporting/system integration tests

T041 Alert queries
T042 Batch traceability
T043 Reports and Excel export
T045 Role-sensitive help delivery
```

---

## Implementation Strategy

### Recommended MVP

1. 完成 Phase 1 与 Phase 2，锁定数据库语义、RBAC、事务与共享服务。
2. 完成 Phase 3，先让库存和货架流转稳定。
3. 完成 Phase 4，交付真实可演示的收银闭环。
4. 在此时停止并做一次独立验收，确认库存、订单、积分三者一致。

### Incremental Delivery

1. Setup + Foundational 完成后，先交付 US2，建立批次库存真值。
2. 在稳定库存基础上交付 US1，形成销售闭环。
3. 再交付 US3，补齐订单纠偏与审批。
4. 最后交付 US4，覆盖运营分析、导出与监督。

### Suggested Scope Cut Lines

- **最小可演示闭环**: `T001-T031`
- **含账务纠偏能力**: `T001-T037`
- **完整课程/实验交付范围**: `T001-T077`
- **新增待执行 UI 边界收口任务**: `T078-T084`
- **新增待执行业务缺陷收口任务**: `T085-T091`
- **新增待执行人工验收缺陷与页面边界任务**: `T092-T099`

---

## Notes

- 所有带 `[US#]` 的任务都可映射回 `spec.md` 的用户故事。
- 所有订单、库存、积分写操作都必须复用 `T016-T017` 建立的事务与领域服务，避免绕过一致性规则。
- 不允许将“有历史记录不得物理删除”的规则下放到前端判断，必须在服务端和 repository 层同时守住。
- 本任务清单严格按“数据库 → 基础模块 → 业务模块 → 辅助功能”排序，同时保持用户故事可独立测试。

---

## Phase 8: Remediation - Reporting and Logs Follow-up

**Purpose**: 补充 2026-04-21 人工审查中确认的报表与日志 P1 缺口，并记录预警商品报表输出的延后规格决策；保留既有已完成任务状态，不重写历史任务。

**Numbering Note**: `T050-T064` 已被既有 follow-up tasks 占用，本节按当前任务文件顺延使用 `T065-T069`。

- [X] T065 [US4] Add system log export contract and tests in `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / System Logs Export Contract`
  输入依赖: `T038`, `T044`, `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: `/system/logs/export` 权限、筛选参数、文件响应契约测试，以及日志页面导出入口的 HTML 可见性断言
  前端支持: `/system/logs` 页面必须让管理员和财务看到日志筛选表单与“导出日志”入口；导出链接必须携带当前日期、操作员、操作类型筛选条件；未授权角色不得看到或调用导出能力。
  验收标准: 管理员和财务可按日期、操作员、操作类型导出日志；未授权角色被拒绝；导出响应包含可下载文件并覆盖操作时间、操作人、操作类型、内容和结构化元数据；契约测试断言日志页面 HTML 中存在筛选控件、导出入口和当前筛选参数。

- [X] T066 [US4] Implement system log export service, route, and page download entry in `app/services/system_service.py`, `app/blueprints/system/routes.py`, `app/templates/system/logs.html`
  模块: `US4 / System Logs Export`
  输入依赖: `T065`
  输出产物: 系统日志导出服务、`/system/logs/export` 路由、日志页面筛选表单和按当前筛选条件下载的页面入口
  前端支持: `app/templates/system/logs.html` 必须提供日期范围、操作员、操作类型筛选表单；筛选提交后分页链接和导出按钮都必须保留筛选参数；管理员和财务可见导出入口，其他角色不可见且不可访问。
  验收标准: 导出结果使用与 `/system/logs` 当前筛选一致的日期、操作员、操作类型口径；页面提供明确下载入口；导出不改变日志数据；分页、筛选和导出在页面上使用同一组 query 参数。

- [X] T067 [US4] Complete inventory report filters, pagination, and export entry in `app/services/report_service.py`, `app/blueprints/reports/routes.py`, `app/templates/reports/inventory.html`
  模块: `US4 / Inventory Report UI`
  输入依赖: `T043`, `specs/001-supermarket-system/spec.md`
  输出产物: 库存报表页面筛选表单、分页浏览、按当前筛选条件导出 Excel 的入口，以及角色可见性控制
  前端支持: `app/templates/reports/inventory.html` 必须展示商品、供应商、批次号、到期日前筛选控件；分页链接必须保留筛选参数；管理员和财务可见“导出 Excel”按钮，仓储员可浏览库存报表但不显示无权限导出入口。
  验收标准: 页面支持商品、供应商、批次、到期日期等筛选；列表支持分页；导出入口保留当前筛选条件并调用库存报表导出口径；仓储员访问页面时可查看筛选和分页但不能看到导出按钮。

- [X] T068 [US4] Add inventory report filter, pagination, and Excel export coverage in `tests/contract/test_reporting_system_contract.py` and `tests/integration/test_reporting_system_flow.py`
  模块: `US4 / Inventory Report Tests`
  输入依赖: `T067`
  输出产物: 库存报表筛选、分页、Excel 导出和页面 HTML 入口的契约/集成测试
  前端支持: 测试必须验证库存报表页面存在筛选控件、当前筛选值、分页链接和导出链接；导出链接必须包含当前筛选参数；仓储员页面不应出现无权限导出入口。
  验收标准: 测试覆盖 `/reports/inventory` 筛选参数、分页元数据和 `/reports/export?report=inventory` 文件响应；导出结果与页面筛选口径一致；HTML 断言证明用户能从页面完成筛选、翻页和有权限导出。

- [X] T069 [US4] Decide alert product report export specification in `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, and `specs/001-supermarket-system/tasks.md`
  模块: `US4 / Alert Export Specification Decision`
  输入依赖: `T041`, `T065-T068`
  输出产物: 预警商品报表输出的规格决策记录、导出入口选择、前端入口归属和后续实现任务拆分
  前端支持: 规格决策必须明确预警导出按钮放置位置；若采用独立 `/alerts/export`，入口归属 `/alerts` 页面；若扩展 `/reports/export`，必须明确按钮 URL、筛选参数和角色可见性；若本轮继续延后，必须明确当前 `/alerts` 页面不放导出按钮。
  验收标准: 明确是否采用独立 `/alerts/export` 或扩展 `/reports/export`；明确 RBAC、筛选参数、Excel 字段、是否导出全部筛选结果和页面按钮归属；本任务仅做规格决策，不进入实现；后续任务能直接据此修改 route、template 和测试。
  规格决策记录: 本轮继续延后预警商品报表导出实现，当前 `/alerts` 页面不放导出按钮；后续采用独立 `GET /alerts/export`，不扩展 `/reports/export`。RBAC 为管理员、仓储员可见/可调用；筛选参数复用 `/alerts` 口径，至少包含预警类型/分类、商品编号、供应商编号、批次号、货架位置、到期日前、低库存阈值和是否包含过期批次；Excel 字段至少包含预警类型、紧急程度、批次号、商品编号、商品名称、供应商、仓库库存、货架库存、货架位置、到期日期、剩余天数、触发阈值和处理建议；导出全部符合当前筛选条件的结果，不限当前页；按钮未来归属 `/alerts` 页面筛选区或筛选区右侧操作位。
  后续实现拆分: 新增 `/alerts/export` route 与导出 service；在 `/alerts` 模板筛选区为管理员/仓储员显示按钮并保留筛选参数；补契约测试覆盖 RBAC、筛选参数和 Excel 字段；补集成测试覆盖页面入口、全量筛选导出和未授权角色不可见/不可调。
  后续修订: 2026-05-15 Phase 23 supersedes 本任务中的“继续延后 / 当前不放按钮”执行口径；保留本任务作为历史规格决策记录，后续以 T220-T230 的商品聚合预警、到期批次处理入口和独立 `/alerts/export` 契约为准。

---

## Phase 9: Course Acceptance Closure

**Purpose**: 按 `docs/计算机软件综合实验-基本要求.txt` 收口课程硬性模块，优先保证在线帮助、输入模块校验和输出报表模块；同时落地管理员数据库 `.bak` 导出/导入能力，其中恢复必须以维护模式执行。Phase 8 保持为报表与日志跟进，本阶段使用 `T070-T077`。

- [X] T070 [US4] Create full-page HelpDoc coverage inventory in `specs/001-supermarket-system/tasks.md` and `specs/001-supermarket-system/spec.md`
  模块: `US4 / HelpDoc Coverage Inventory`
  输入依赖: `T045`, `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: 全部已登录可访问页面的 `moduleName` 与 `HelpDoc.ModuleFileName` 覆盖清单，并按 endpoint、template、角色、页面标题记录页面来源
  前端支持: 清单必须按真实前端页面列出，而不是只列模块名；每项至少包含 endpoint、template、可访问角色、页面标题、`moduleName`、是否在导航或工作台可达。
  验收标准: 覆盖 dashboard、staff/list/form、suppliers/list/form、products/list/form/batch_form、members/list/form、pos/index/checkout_result、sales/list/detail、inventory/inbound/scrap/shelf/shelf_edit、reports/alerts/traceability_lookup/traceability/sales/inventory、promotions/list/form、system/logs 等全部已登录页面；不允许只覆盖 `dashboard`、`promotions`、`reports`、`system` 等示例页面；登录页可排除但必须说明边界。
  完成记录: 2026-04-23 已在 `specs/001-supermarket-system/spec.md` 的 `HelpDoc Full-Page Coverage Inventory` 小节和本任务下方固化逐页覆盖清单；登录页为未登录公共页，JSON API、导出下载接口、写接口和错误页不作为独立在线帮助页面验收对象。

  | Endpoint / Path | Template | Roles | Page Title | moduleName / ModuleFileName | Navigation / Workbench Reachability |
  |-----------------|----------|-------|------------|-----------------------------|-------------------------------------|
  | `GET /dashboard` (`dashboard`) | `dashboard.html` | 管理员、收银员、仓库员、财务 | 工作台 | `dashboard` | 导航品牌与登录后默认入口可达，工作台自身可达。 |
  | `GET /staff` (`staff.list_staff`) | `staff/list.html` | 管理员 | 员工管理 | `staff.list` | 管理员导航与工作台“员工管理”入口可达。 |
  | `GET /staff/new`, `GET /staff/{staffId}/edit` (`staff.new_staff`, `staff.edit_staff`) | `staff/form.html` | 管理员 | 新增员工 / 编辑员工 | `staff.form` | 从员工管理列表的“新增员工”和“编辑”按钮可达。 |
  | `GET /suppliers` (`suppliers.list_suppliers`) | `suppliers/list.html` | 管理员、仓库员、财务 | 供应商管理 | `suppliers.list` | 基础资料导航与各角色工作台入口可达。 |
  | `GET /suppliers/new`, `GET /suppliers/{supplierId}/edit` (`suppliers.new_supplier`, `suppliers.edit_supplier`) | `suppliers/form.html` | 管理员 | 新增供应商 / 编辑供应商 | `suppliers.form` | 从供应商管理列表的新增和编辑入口可达。 |
  | `GET /products` (`products.list_products`) | `products/list.html` | 管理员、仓库员 | 商品与批次 | `products.list` | 库存作业导航与工作台“商品与批次”入口可达。 |
  | `GET /products/new`, `GET /products/{productId}/edit` (`products.new_product`, `products.edit_product`) | `products/form.html` | 管理员、仓库员 | 新增商品 / 编辑商品 | `products.form` | 从商品与批次列表的新增和编辑入口可达。 |
  | `GET /products/{productId}/batches/new`, `GET /products/{productId}/batches/{batchId}/edit` (`products.new_batch`, `products.edit_batch`) | `products/batch_form.html` | 管理员、仓库员 | 新增批次 / 编辑批次 | `products.batch.form` | 从商品卡片“新增批次”和批次行“编辑批次”入口可达。 |
  | `GET /members` (`members.list_members`) | `members/list.html` | 管理员、收银员 | 会员管理 | `members.list` | 收银业务导航与工作台“会员管理”入口可达。 |
  | `GET /members/new`, `GET /members/{memberId}/edit` (`members.new_member`, `members.edit_member`) | `members/form.html` | 管理员、收银员 | 新增会员 / 编辑会员 | `members.form` | 从会员管理列表的新增和编辑入口可达。 |
  | `GET /pos` (`pos.pos_page`) | `pos/index.html` | 管理员、收银员 | 收银台 | `pos.index` | 收银业务导航与工作台“收银台”入口可达。 |
  | `GET /pos/checkout-result/{orderId}` (`pos.checkout_result`) | `pos/checkout_result.html` | 管理员、收银员 | 小票摘要 | `pos.checkout_result` | 从收银台完成结账后的结果跳转可达，不在主导航直接展示。 |
  | `GET /sales` (`sales.list_sales`) | `sales/list.html` | 管理员、收银员、财务 | 销售订单 | `sales.list` | 收银业务导航与工作台“销售订单”入口可达。 |
  | `GET /sales/{orderId}` (`sales.sales_detail`) | `sales/detail.html` | 管理员、收银员、财务 | 订单详情 | `sales.detail` | 从销售订单列表的详情入口可达。 |
  | `GET /inventory/inbound` (`inventory.inbound_page`) | `inventory/inbound.html` | 管理员、仓库员 | 入库登记 | `inventory.inbound` | 库存作业导航与工作台“入库登记”入口可达。 |
  | `GET /inventory/scrap` (`inventory.scrap_page`) | `inventory/scrap.html` | 管理员、仓库员 | 库存报废 | `inventory.scrap` | 库存作业导航与工作台“库存报废”入口可达。 |
  | `GET /shelf` (`inventory.shelf_page`) | `inventory/shelf.html` | 管理员、仓库员 | 货架管理 | `inventory.shelf` | 库存作业导航与工作台“货架管理”入口可达。 |
  | `GET /shelf/{batchId}/edit` (`inventory.edit_shelf_batch`) | `inventory/shelf_edit.html` | 管理员、仓库员 | 批次货架作业 | `inventory.shelf.edit` | 从货架管理列表“选择批次”入口可达。 |
  | `GET /alerts` (`reports.alerts`) | `reports/alerts.html` | 管理员、仓库员 | 库存预警 | `reports.alerts` | 库存作业导航与工作台“库存预警”入口可达。 |
  | `GET /traceability` (`reports.traceability_lookup`) | `reports/traceability_lookup.html` | 管理员、仓库员、财务 | 批次追溯查询 | `reports.traceability_lookup` | 库存作业导航与工作台“批次追溯”入口可达。 |
  | `GET /traceability/{batchId}` (`reports.traceability`) | `reports/traceability.html` | 管理员、仓库员、财务 | 批次追溯 | `reports.traceability` | 从批次追溯查询表单和库存预警到期风险批次链接可达。 |
  | `GET /reports/sales` (`reports.sales_report`) | `reports/sales.html` | 管理员、财务 | 销售报表 | `reports.sales` | 财务分析导航与工作台“销售报表”入口可达。 |
  | `GET /reports/inventory` (`reports.inventory_report`) | `reports/inventory.html` | 管理员、仓库员、财务 | 库存报表 | `reports.inventory` | 库存作业导航与工作台“库存报表”入口可达。 |
  | `GET /promotions` (`promotions.list_promotions`) | `promotions/list.html` | 管理员、财务 | 促销策略列表 | `promotions.list` | 财务分析导航与工作台“促销策略”入口可达，只承载搜索、筛选、列表和页面入口。 |
  | `GET /promotions/new` (`promotions.new_promotion`) | `promotions/form.html` | 管理员、财务 | 新增促销策略 | `promotions.form` | 从促销策略列表“新增”入口可达。 |
  | `GET /promotions/{strategyId}` (`promotions.promotion_detail`) | `promotions/detail.html` | 管理员、财务 | 促销策略详情 | `promotions.detail` | 从促销策略列表“详情”入口可达，展示策略完整字段并提供编辑入口。 |
  | `GET /promotions/{strategyId}/edit` (`promotions.edit_promotion`) | `promotions/form.html` | 管理员、财务 | 编辑促销策略 | `promotions.form` | 从促销策略详情或列表编辑入口可达。 |
  | `GET /system/logs` (`system.system_logs`) | `system/logs.html` | 管理员、财务 | 系统日志 | `system.logs` | 财务分析导航与工作台“系统日志”入口可达。 |

- [X] T071 [US4] Create HelpDoc SQL seed script in `sql/004_helpdoc_seed.sql`
  模块: `US4 / HelpDoc SQL Seed`
  输入依赖: `T070`, `sql/001_core_schema.sql`, `specs/001-supermarket-system/spec.md`
  输出产物: 可直接复制到 SSMS 执行的 HelpDoc 初始化脚本，并覆盖 T070 清单中每个前端页面的 `moduleName`
  前端支持: SQL seed 中的 `HelpDoc.ModuleFileName` 必须逐项匹配 T070 清单的 `moduleName`，因为全局帮助按钮会按该 key 请求 `/api/help/{moduleName}`；不得只 seed 少量示例模块。
  验收标准: 脚本向 `HelpDoc(ModuleFileName, HelpTitle, HelpContent)` 写入 T070 清单中的全部页面帮助内容；重复执行不产生重复数据；帮助内容来自 SQL Server，而不是仅依赖代码默认文案；任一已登录页面的 `moduleName` 都能在 SQL seed 中找到对应记录。
  完成记录: 2026-04-23 已新增 `sql/004_helpdoc_seed.sql`，使用 T070 清单中的全部 `moduleName` 执行幂等 upsert，重复执行只更新标题和正文，不产生重复 `HelpDoc` 数据；后续新增页面必须同步补充 seed。

- [X] T072 [US4] Add global help button and modal in `app/templates/base.html`, `app/blueprints/help/routes.py`, `app/services/help_service.py`
  模块: `US4 / Global Help Entry`
  输入依赖: `T045`, `T070`, `T071`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: 所有已登录页面统一右下角圆形帮助按钮、帮助弹窗、当前页面 `moduleName` 映射和缺失 HelpDoc 数据提示
  前端支持: `base.html` 必须为所有已登录页面提供统一帮助按钮和弹窗容器；每个渲染页面必须能得到当前 `moduleName`；点击后请求 `/api/help/{moduleName}` 并展示 SQL `HelpDoc` 的标题和正文。
  验收标准: 每个已登录页面都能看到帮助按钮；点击后调用 `/api/help/{moduleName}`；弹窗展示 SQL `HelpDoc` 中的 `HelpTitle` 与 `HelpContent`；缺少 SQL HelpDoc 数据时应暴露为覆盖缺口，不能静默用默认文案冒充通过。
  完成记录: 2026-04-23 已在 `app/services/help_service.py` 固化 endpoint 到 `moduleName` 的映射；`app/blueprints/help/routes.py` 为所有已登录页面注入当前帮助 key；`app/templates/base.html` 提供统一右下角帮助按钮和弹窗，点击后请求 `/api/help/{moduleName}`；缺失 SQL `HelpDoc` 时 API 与弹窗均显示覆盖缺口状态。

- [X] T073 [US4] Close promotion input validation gaps in `app/services/promotion_admin_service.py`, `app/blueprints/promotions/routes.py`, `app/templates/promotions/form.html`, `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Promotion Input Validation`
  输入依赖: `T040`, `T059`, `T060`, `specs/001-supermarket-system/spec.md`
  输出产物: 促销新增/修改表单、编辑入口、有限值选择控件、页面错误反馈与服务端校验闭环
  前端支持: 促销页面必须支持新增和修改两类操作；列表页提供编辑入口；表单有限值字段使用选择输入，包括优惠类型、状态、会员等级、商品范围；会员等级选项来自集中规则，商品选择来自商品列表；非法输入后页面显示明确错误反馈。
  验收标准: 有限值字段使用选择输入；服务端校验折扣类型、折扣值范围、时间区间、商品存在性和会员等级合法性；非法输入不写入策略且给出明确错误反馈；契约测试覆盖页面编辑入口、表单选项来源和错误回显，不只覆盖 JSON 后端报错。
  完成记录: 2026-04-23 已复用集中会员等级规则与商品列表作为促销表单选项来源；`/promotions/{strategyId}/edit` 提供编辑入口并复用同一表单；表单提交失败时在促销页面回显服务端错误和原输入；服务端补齐非有限数值与门槛金额边界；契约测试覆盖编辑入口、选项来源、错误回显和非法输入不写入策略。

- [X] T074 [US4] Audit admin database backup and restore entry coverage in `app/blueprints/system/routes.py`, `app/services/system_service.py`, `app/templates/system/logs.html`, `specs/001-supermarket-system/contracts/http-interface.md`
  模块: `US4 / Admin Database Coverage Inventory`
  输入依赖: `T044`, `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: 管理员数据库备份/恢复页面入口、路由、按钮、维护模式入口、RBAC 可见性和当前实现差距清单
  前端支持: 审计必须检查管理员导航或工作台是否能进入数据库维护区域；页面是否存在 `.bak` 备份按钮、`.bak` 恢复入口、强确认控件和维护模式提示位；财务和非管理员是否不可见这些入口。
  验收标准: 明确当前是否已有管理员可见的备份/恢复页面入口；数据库导出/导入只指 SQL Server `.bak`，不处理 `.mdf` 或 `.ldf`；若缺少管理员页面入口、真实 `.bak` 备份能力、真实 `.bak` 恢复能力或维护模式防护，必须由 T076/T077 收口；差距清单逐项写明需要修改的 route、template、service 和测试。
  完成记录: 2026-04-23 已在 `app/services/system_service.py` 增加 `database_maintenance_audit()`，在 `app/blueprints/system/routes.py` 仅为管理员会话注入 `/system/logs` HTML/JSON 审计 payload，并在 `app/templates/system/logs.html` 为管理员显示“数据库备份/恢复覆盖审计”区；财务仍只能查看日志页，不显示该审计区。`specs/001-supermarket-system/contracts/http-interface.md` 已新增 T074 覆盖审计小节；当时 `/system/backup` 与 `/system/restore` 都还是占位实现，后续由 T076/T077 分别收口。

  | 检查项 | 当前结论 | 后续收口 |
  |--------|----------|----------|
  | 管理员页面入口 | 管理员可经“财务分析 / 系统日志”进入当前审计页；尚未独立命名为数据库维护页。 | T076 可在同页添加 `.bak` 备份操作区；T077 可在同页添加恢复操作区与维护模式状态。 |
  | `.bak` 备份按钮 | 审计时页面没有备份原因输入、触发按钮、备份文件名或生成时间结果位。 | 已由 T076 收口。 |
  | `.bak` 备份 route/service | 审计时 `POST /system/backup` 管理员可调，但 `SystemService.create_backup()` 只写 `exports/backup-*.json` manifest。 | 已由 T076 收口。 |
  | `.bak` 恢复入口 | 当前页面没有 `.bak` 上传、服务器路径输入、强确认控件或恢复结果位。 | T077 修改 `app/templates/system/logs.html` 并补契约测试覆盖强确认缺失被拒绝。 |
  | `.bak` 恢复 route/service | `POST /system/restore` 管理员可调，但 `SystemService.restore_backup()` 只读取 JSON manifest 并登记 `system.restore`。 | T077 修改 `app/blueprints/system/routes.py` 与 `app/services/system_service.py`，执行真实 SQL Server `.bak` 恢复，禁止以 manifest 登记冒充恢复。 |
  | 维护模式防护 | 当前无维护模式进入/退出状态，无登录、结账、入库、作废审批、报表导出等业务请求拦截。 | T077 增加维护模式防护并在 `tests/integration/test_reporting_system_flow.py` 覆盖关键业务请求被拒绝。 |
  | RBAC 可见性 | 写接口已限制管理员；本次页面审计区仅管理员可见，财务不显示数据库维护入口，仓储员/收银员无法进入 `/system/logs`。 | T076/T077 继续保持非管理员不可见且不可调用。 |

- [X] T075 [US4] Add HelpDoc coverage review checkpoint in `docs/verification-checklist.md` or `specs/001-supermarket-system/quickstart.md`
  模块: `US4 / HelpDoc Acceptance Checkpoint`
  输入依赖: `T070`, `T071`, `T072`
  输出产物: 全页面在线帮助人工验收断点，并按页面记录按钮、弹窗、`moduleName` 和 SQL 数据覆盖状态
  前端支持: 人工验收表必须逐页记录页面是否有帮助按钮、点击是否打开弹窗、弹窗是否使用当前页面 `moduleName`、SQL `HelpDoc` 是否有对应数据、不同角色说明是否可区分。
  验收标准: 标记在线帮助完成前必须逐页确认“有 SQL HelpDoc 数据、有页面按钮、有弹窗、有当前页面对应内容”；任一已登录页面缺失不得通过课程在线帮助验收；登录页排除时必须在验收文档中说明。
  完成记录: 2026-04-23 已在 `docs/verification-checklist.md` 增加“全页面在线帮助专项验收”表，逐页记录按钮、弹窗、当前 `moduleName`、SQL HelpDoc 数据和角色说明差异；明确登录页为未登录公共页面并排除。

- [X] T076 [US4] Implement admin SQL Server BAK backup page and contract in `app/blueprints/system/routes.py`, `app/services/system_service.py`, `app/templates/system/logs.html`, `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Admin BAK Backup`
  输入依赖: `T074`, `specs/001-supermarket-system/contracts/http-interface.md`
  输出产物: 管理员专属 `.bak` 导出页面入口、备份原因输入、触发按钮、结果状态展示、备份触发契约和 `SystemLogs` 记录
  前端支持: 管理员必须能在 Web 页面触发 SQL Server `.bak` 备份；页面至少包含备份原因输入、触发按钮、结果状态、备份文件名或路径、生成时间展示；非管理员不可见入口且不可调用接口。
  验收标准: 管理员可通过页面触发 SQL Server 完整 `.bak` 备份；非管理员不可见且不可调用；响应包含备份文件名或路径、生成时间和结果状态；成功或失败均写入 `SystemLogs`，且不提供 `.mdf` 或 `.ldf` 复制/下载路径；测试断言页面按钮可见性和 POST 契约，不允许只有后端接口没有页面入口。
  完成记录: 2026-04-23 已将 `app/services/system_service.py` 的 `create_backup()` 从 JSON manifest 升级为真实 SQL Server `BACKUP DATABASE ... TO DISK = N'...bak'` 执行；备份路径优先使用 SQL Server 实例默认备份目录，必要时可通过 `SQL_SERVER_BACKUP_DIR` 显式覆盖，只有无法获得 SQL Server 备份目录且不在真实 SQL Server 环境时才退回 `EXPORT_DIR`。成功返回 `backupPath`、`backupFileName`、`generatedAt`、`database`、`backupDirectorySource` 和 `status=created`，失败返回 `DatabaseOperationError` 并同样写入 `SystemLogs`。为避免出现“页面成功但磁盘与 `msdb` 无备份痕迹”的误报，成功前现已追加 `RESTORE HEADERONLY` 与 `RESTORE VERIFYONLY WITH CHECKSUM` 校验，校验不过即整体按失败处理；同时备份语句已迁移到专用 autocommit SQL Server 维护连接，避免 `BACKUP DATABASE` 落在事务内触发 3021。`app/templates/system/logs.html` 为管理员增加备份原因输入、触发按钮和结果展示区；财务页面不显示该表单。`tests/contract/test_reporting_system_contract.py` 已覆盖管理员页面可见性、SQLite 环境默认拒绝真实 `.bak` 备份、mock SQL Server 执行器时返回 `.bak` 元数据并写日志，以及备份校验失败时必须 fail closed。

- [X] T077 [US4] Implement admin SQL Server BAK restore workflow in `app/blueprints/system/routes.py`, `app/services/system_service.py`, `app/templates/system/logs.html`, `tests/contract/test_reporting_system_contract.py`, `tests/integration/test_reporting_system_flow.py`
  模块: `US4 / Admin BAK Restore`
  输入依赖: `T074`, `T076`
  输出产物: 管理员专属 `.bak` 导入/恢复页面、上传或服务器路径输入、强确认流程、维护模式防护、安全备份、连接处理、恢复结果展示、恢复结果日志和验收覆盖
  前端支持: 管理员恢复流程必须有可见 Web 表单；页面支持上传 `.bak` 或填写服务器可访问 `.bak` 路径，提供强确认控件、恢复前安全备份提示、维护模式进入/退出状态和恢复成功/失败结果展示；恢复期间业务页面应显示维护模式或被拒绝，不能只存在服务端内部状态。
  验收标准: 管理员可通过 Web 管理界面导入 SQL Server `.bak` 文件或选择服务器可访问的 `.bak` 路径执行真实恢复；恢复前必须强确认并自动生成当前库安全备份；恢复期间必须进入维护模式并拒绝新的登录、结账、入库、作废审批、报表导出等业务请求；恢复过程必须处理应用数据库连接和 SQL Server 独占访问；恢复成功、失败、取消、安全备份、维护模式进入/退出和连接重建结果均写入 `SystemLogs`；不得以读取 manifest 登记日志冒充真实恢复；测试覆盖恢复入口可见性、强确认缺失被拒绝、维护模式下关键业务请求被拦截。
  完成记录: 2026-04-28 已将 `POST /system/restore` 从 JSON manifest 登记替换为真实 SQL Server `.bak` 恢复流程：管理员页面新增 `.bak` 上传、服务器路径输入、恢复原因、风险确认、数据库名强确认、维护模式状态和恢复结果展示；route 支持 JSON 与 HTML 表单结果回填，并对 HTML 恢复使用 303 重定向回 `/system/logs`，避免刷新或回车重复提交。`SystemService.restore_backup()` 现在要求强确认，恢复前调用当前库安全备份，进入维护模式，关闭应用连接，通过 master 维护连接执行 `RESTORE HEADERONLY` / `RESTORE FILELISTONLY` / `RESTORE DATABASE ... WITH REPLACE, RECOVERY, CHECKSUM`，恢复后执行连接重建探测，并记录维护模式进入/退出、安全备份、恢复成功/失败/取消和连接重建日志。应用级维护模式会拒绝新的登录、结账、入库、作废审批、报表导出等业务请求，同时保留管理员日志页/恢复接口用于观察和完成恢复。为支持同机多 worker/多进程并发部署，维护模式状态已改为 `MAINTENANCE_STATE_DIR` 或 `LOG_DIR/maintenance` 下的共享状态文件，恢复流程使用原子 `restore.lock` 防止并发恢复；前端恢复表单会在提交后禁用按钮显示“恢复中”，并对上传文件与服务器路径做互斥控制。契约与集成测试已补充恢复入口可见性、强确认缺失拒绝、mock SQL Server 恢复审计和维护模式业务拦截覆盖；真实 SQL Server 连通验收由人工在目标数据库环境执行。
  确认记录: 2026-04-28 用户已在真实 SQL Server 环境完成人工验收：执行恢复后，新添加的人员数据随数据库回退而消失，说明 `.bak` 恢复确实覆盖当前业务库；回车重复提交问题已通过 HTML 恢复后的 303 PRG 行为收口。后续不再继续把数据库维护 UI 扩展在系统日志页，改由 `T078-T084` 拆分为独立数据库维护页面；本次只登记任务，不执行这些新任务。

---

## Phase 10: UI Boundary Closure - Database Maintenance Page Split

**Purpose**: 将已经完成的 SQL Server `.bak` 备份/恢复能力从“系统日志”页面语义中拆出，形成管理员专属数据库维护入口；系统日志页回归日志筛选、查看和导出职责。  
**Status**: 已执行。2026-04-29 已完成页面拆分、导航/RBAC、HelpDoc 和验收文档收口；真实 SQL Server 恢复验收仍由人工执行。

- [X] T078 [US4] Confirm independent database maintenance page scope in `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  模块: `US4 / Database Maintenance UI Boundary`
  输入依赖: `T074`, `T076`, `T077`
  输出产物: 规格、计划和 HTTP 契约中的页面边界说明，明确 `/system/logs` 只承载日志能力，数据库备份/恢复归属管理员数据库维护页。
  前端支持: 规格必须明确系统日志页不显示 `.bak` 备份/恢复表单、覆盖审计表或开发态检查项；数据库维护页作为单独页面承载备份、恢复、维护模式状态和最近结果。
  验收标准: 后续 UI skill 和实现任务可直接依据规格判断两个页面的边界；不再以“系统日志页中的维护区”作为最终交付口径。
  完成记录: 2026-04-29 已在 `spec.md` 增加 CAR-012 和 `GET /system/database-maintenance` 页面清单，在 `plan.md` 明确 System & Help 包含独立数据库维护页，在 `contracts/http-interface.md` 增加路由和页面边界说明。

- [X] T079 [US4] Add administrator database maintenance route and page shell in `app/blueprints/system/routes.py`, `app/templates/system/database_maintenance.html`
  模块: `US4 / Database Maintenance Route`
  输入依赖: `T078`
  输出产物: 管理员专属 `GET /system/database-maintenance` 页面入口、页面标题、维护状态和最近备份/恢复结果承载位。
  前端支持: 页面只提供数据库维护工作区骨架和必要状态位，不引入开发态覆盖审计表；页面命名应与系统日志页区分清楚。
  验收标准: 管理员可访问数据库维护页；财务、仓库员、收银员不可访问；维护模式期间管理员仍可进入该页面观察恢复状态。
  完成记录: 2026-04-29 已新增 `system.database_maintenance` GET route 与 `system/database_maintenance.html`，页面展示维护模式状态、备份/恢复结果位；维护模式下允许管理员通过会话角色进入该页面观察状态。

- [X] T080 [US4] Move backup and restore forms out of system logs into the database maintenance page in `app/templates/system/logs.html`, `app/templates/system/database_maintenance.html`, `app/blueprints/system/routes.py`
  模块: `US4 / Backup Restore UI Relocation`
  输入依赖: `T079`
  输出产物: 备份表单、恢复表单、强确认控件、上传/服务器路径互斥逻辑、提交后禁用状态和恢复结果展示迁移到数据库维护页。
  前端支持: `/system/logs` 仅保留日志筛选、分页和导出入口；数据库维护页保留 `.bak` 备份/恢复完整交互，并避免回车或刷新重复提交。
  验收标准: 备份/恢复能力仍调用既有 `POST /system/backup` 与 `POST /system/restore`；HTML 恢复成功后的 PRG 目标改为数据库维护页；系统日志页不再出现数据库维护表单。
  完成记录: 2026-04-29 已将备份/恢复表单、强确认、恢复来源互斥脚本和最近结果展示移入数据库维护页；`/system/logs` 仅保留日志筛选、分页和导出；HTML 恢复成功/失败后的 303 目标改为 `/system/database-maintenance`。

- [X] T081 [US4] Update navigation and role-visible entry points for database maintenance in `app/templates/base.html`, `app/templates/dashboard.html`, `app/blueprints/system/routes.py`
  模块: `US4 / Database Maintenance Navigation`
  输入依赖: `T079`
  输出产物: 管理员可见的数据库维护导航或工作台入口，以及财务可见的系统日志入口边界。
  前端支持: 财务仍可从财务分析进入系统日志，但不看到数据库维护入口；管理员可清晰进入数据库维护页，不需要借道系统日志页。
  验收标准: 不同角色的导航与工作台入口符合 RBAC；数据库维护入口只对管理员展示，非管理员直接访问被拒绝。
  完成记录: 2026-04-29 已在 `app/utils/navigation.py` 将“系统日志”描述收窄为日志筛选/导出，并新增仅管理员可见的“数据库维护”入口；基础模板和工作台继续通过统一导航数据渲染。

- [X] T082 [US4] Add HelpDoc coverage for the database maintenance page in `specs/001-supermarket-system/spec.md`, `app/services/help_service.py`, `sql/004_helpdoc_seed.sql`, `docs/verification-checklist.md`
  模块: `US4 / Database Maintenance HelpDoc`
  输入依赖: `T078`, `T079`
  输出产物: 新增 `system.database_maintenance` 或等价 `moduleName` 的页面清单、帮助映射、SQL seed、人工验收清单项，以及可在 SSMS 中复制执行的真实库 HelpDoc upsert 说明。
  前端支持: 数据库维护页应有独立帮助内容；系统日志页帮助内容只说明日志筛选、查看和导出，不描述备份/恢复表单。
  验收标准: 全局帮助按钮在数据库维护页可加载对应 SQL HelpDoc；T070 页面清单或后续清单补充该页面，且重复执行 seed 不产生重复数据；实现时若具备真实 SQL Server 连接和权限，应在用户确认后将新增 HelpDoc 记录 upsert 到真实业务库，否则必须让用户可直接从 `sql/004_helpdoc_seed.sql` 或验收文档复制 SQL 到 SSMS 新建查询执行。
  完成记录: 2026-04-29 已新增 `system.database_maintenance` 帮助映射、SQL seed 和页面清单；`system.logs` 帮助文案已收窄为日志筛选/导出/审计。未连接真实 SQL Server 执行 upsert，验收时可从 `sql/004_helpdoc_seed.sql` 在 SSMS 执行。

- [X] T083 [US4] Update page-separation contract and integration coverage in `tests/contract/test_reporting_system_contract.py`, `tests/integration/test_reporting_system_flow.py`
  模块: `US4 / Database Maintenance Page Separation Tests`
  输入依赖: `T080`, `T081`
  输出产物: 系统日志页与数据库维护页分离后的 HTML、RBAC、PRG 目标和维护模式拦截测试。
  前端支持: 测试应断言 `/system/logs` 不含备份/恢复表单，管理员数据库维护页含完整表单，财务只能看到日志能力。
  验收标准: 覆盖管理员页面可见性、非管理员不可见/不可调用、恢复 HTML 303 跳转到数据库维护页、维护模式期间业务请求仍被拒绝。
  完成记录: 2026-04-29 已更新契约与集成测试断言：日志页不含备份/恢复表单，数据库维护页管理员可见，非管理员不可访问，HTML 恢复 PRG 指向数据库维护页，维护模式下业务请求仍被拒绝而管理员可查看维护页。

- [X] T084 [US4] Update manual verification notes for separated system logs and database maintenance in `docs/verification-checklist.md`, `specs/001-supermarket-system/quickstart.md`
  模块: `US4 / Manual Verification Boundary`
  输入依赖: `T080`, `T081`, `T082`
  输出产物: 人工验收清单中分别记录系统日志页、数据库维护页、在线帮助、真实库 HelpDoc seed/upsert 执行方式和真实 SQL Server `.bak` 恢复验证步骤。
  前端支持: 验收说明必须按页面分开描述，不再要求或暗示系统日志页承载数据库维护表单。
  验收标准: 人工验收能独立确认日志查询/导出、数据库备份、数据库恢复、维护模式和帮助内容；新增页面 HelpDoc 必须能在真实业务库 `HelpDoc` 表查询到；真实数据库连通验证仍由人工在目标 SQL Server 环境执行，或在用户授权连接后由实现过程执行。
  完成记录: 2026-04-29 已在 `docs/verification-checklist.md` 和 `quickstart.md` 分开记录系统日志查询/导出、数据库维护页备份/恢复、HelpDoc seed/upsert 和真实 SQL Server `.bak` 恢复人工验收步骤。

---

## Phase 11: Defect Closure - Business Rules and Input Constraints

**Purpose**: 登记 2026-04-28 人工巡检确认的业务逻辑、输入约束和页面职责缺陷；本阶段不涉及 UI 样式美化。  
**Status**: 已完成。2026-04-29 已实现 T085-T091；本阶段只处理业务逻辑、输入约束、页面职责和契约同步，不涉及 UI 样式美化。

- [X] T085 [US1] Adopt integer-only quantity policy and normalized product unit input in `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/data-model.md`, `specs/001-supermarket-system/contracts/http-interface.md`, `app/templates/products/form.html`, `app/templates/pos/index.html`, `app/static/js/pos.js`, `app/services/product_service.py`, `app/services/checkout_service.py`, `app/services/stock_service.py`, `tests/contract/test_pos_contract.py`, `tests/contract/test_inventory_contract.py`, `tests/integration/test_checkout_flow.py`
  模块: `US1 / Integer Quantity and Normalized Unit Policy`
  输入依赖: `T025`, `T026`, `T029`, `T030`, `T031`
  确认依据: `app/static/js/pos.js` 当前购物车数量输入为 `step="0.001"`，变更时只校验 `> 0` 与库存上限；`app/services/checkout_service.py` 的 `_aggregate_items()` 只校验数量为正数并聚合；`app/templates/products/form.html` 当前 `Unit` 为自由文本，容易出现 `30个每箱`、`30/箱`、`三十个每盒` 等混乱表述。
  决策记录: 2026-04-28 已决定采用课程版本整数模型：当前系统不支持称重/散装小数商品，土豆、面粉等按盒、袋、包等预包装商品建档；商品单位允许表达 `500g/瓶`、`30个/箱` 等包装规格，但必须由规格数量、规格单位、包装单位等受控字段组合生成；页面、服务和契约不得开放小数数量输入。Phase 22 进一步将库存/销售数量 SQL 字段从 `DECIMAL(18,3)` 收口为 `INT`。
  输出产物: 规格/计划/数据模型/HTTP 契约中的整数数量口径和规范化商品单位口径、商品单位组件输入、商品/批次/库存动作/POS 数量输入约束、结账与库存服务端整数校验和测试覆盖。
  前端支持: 商品新增/编辑页不得自由填写完整 `Unit` 文本，必须通过受控组件生成 `500g/瓶`、`30个/箱`、`袋` 等规范化单位；商品批次库存、入库、报废、上架、下架和 POS 购物车数量输入均应使用整数约束；不得提示或提供称重/散装小数销售能力。
  验收标准: 前端和后端都拒绝小数、零和负数数量；直接调用 `/api/pos/checkout`、库存动作 POST 或商品批次维护不能绕过整数校验；商品单位服务端拒绝非规范自由文本并保存规范化结果；库存上限校验仍保持；订单明细数量与扣减库存一致。
  完成记录: 2026-04-29 已将商品单位改为受控组件并服务端规范化，商品批次库存/POS/库存动作统一使用正整数校验；`StockService` 与 `CheckoutService` 拒绝小数、零和负数，测试与规格同步到课程整数模型。

- [X] T086 [US2] Add inbound batch auto-fill or batch selection rule in `app/blueprints/inventory/routes.py`, `app/templates/inventory/inbound.html`, `app/services/inbound_service.py`, `tests/contract/test_inventory_contract.py`
  模块: `US2 / Inbound Batch Autofill`
  输入依赖: `T018`, `T019`, `T022`, `T052`
  确认依据: `inbound_page()` 已取 `products` 但 `app/templates/inventory/inbound.html` 未使用；入库模板只提供必填手输 `batch_id`；`InboundService.create_inbound()` 只自动生成入库记录号 `INB-*`，不生成或自动填充批次号。
  输出产物: 入库页批次号自动填写或选择现有批次的明确规则，以及与后端入库语义一致的校验。
  前端支持: 仓储员执行入库时不应被迫凭空手输批次号；页面应支持选择商品/批次后自动填入可入库批次号，或按规格明确生成新批次号。
  验收标准: 入库 POST 仍保留服务端批次存在性、正整数数量和库存变更校验；页面传入的数据来源明确；契约测试覆盖批次号自动填充/候选数据存在。
  完成记录: 2026-04-29 入库页改为商品/已有批次选择，单批次商品服务端可按 `product_id` 自动解析批次，多批次商品要求显式选择；契约测试覆盖自动解析。
  后续修订: 2026-05-11 人工核对确认入库登记只允许选择已有商品和已有批次，不再保留“按规格明确生成新批次号”的执行口径；缺少批次时应先走商品与批次页面的独立新增批次入口，再回到入库登记。

- [X] T087 [US2] Add scrap batch existence pre-check in `app/blueprints/inventory/routes.py`, `app/templates/inventory/scrap.html`, `app/services/scrap_service.py`, `tests/contract/test_inventory_contract.py`
  模块: `US2 / Scrap Batch Precheck`
  输入依赖: `T018`, `T019`, `T023`, `T051`
  确认依据: `scrap_page()` 只渲染报废表单，批次号为纯手输；当前批次不存在只会在最终提交时报错，服务端 fail closed 但缺少报废前的批次确认步骤。
  输出产物: 按 `BatchID` 查询并确认批次存在、当前仓库/货架库存、可报废位置和正整数数量的预检流程。
  前端支持: 报废前应先展示批次存在性、商品名、当前库存和可报废位置；不存在的批次应在提交前给出明确反馈。
  验收标准: 预检不能替代最终 POST 的服务端校验；绕过预检直接提交仍需被服务端拦截；测试覆盖存在批次、不存在批次、小数/非正数量和最终报废提交。
  完成记录: 2026-04-29 新增 `/inventory/scrap/preview`，报废页按商品筛选批次并展示批次、商品、仓库/货架库存和到期日期；最终报废 POST 仍走事务校验。

- [X] T088 [US4] Reuse shared date field and parser for inventory report expiry filter in `app/templates/reports/inventory.html`, `app/static/js/sales-date-field.js`, `app/services/report_service.py`, `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Inventory Report Date Consistency`
  输入依赖: `T038`, `T039`, `T067`, `T068`
  确认依据: `app/templates/reports/inventory.html` 的 `expiring_before` 当前是原生 `type="date"`；已有共享日期控件 `sales-date-field.js` 已在销售订单页和商品表单复用；`ReportService._parse_inventory_filters()` 仅接受 ISO 日期。
  输出产物: 库存报表到期日前筛选复用共享日期控件和统一日期解析规则。
  前端支持: 库存报表日期输入应与系统已有日期控件一致，支持同一输入格式和提交完成行为。
  验收标准: `/reports/inventory` 页面暴露共享日期控件结构；`YYYY/MM/DD` 与 `YYYY-MM-DD` 等约定格式按同一口径解析；库存报表导出继续复用当前筛选条件。
  完成记录: 2026-04-29 新增共享 `date_field` Jinja 宏，库存报表到期日前筛选复用 `sales-date-field.js`，服务端统一通过 `SalesQueryService.parse_date_filter()` 支持斜杠与 ISO 日期。

- [X] T089 [US4] Reuse shared date field and enforce date constraints for sales report and export in `app/templates/reports/sales.html`, `app/services/report_service.py`, `app/services/sales_query_service.py`, `app/services/export_service.py`, `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Sales Report Date Constraints`
  输入依赖: `T034`, `T038`, `T039`, `T043`, `T068`
  确认依据: `app/templates/reports/sales.html` 当前使用原生 `type="date"`；销售订单页已用共享日期控件并限制不得晚于今天；`ReportService._parse_sales_filters()` 未复用 `SalesQueryService` 的开始日期不得晚于结束日期、开始/结束不得晚于今天等约束，导出也走同一报表服务。
  输出产物: 销售报表开始/结束日期复用共享控件，并在报表与导出路径统一执行日期约束。
  前端支持: 销售报表日期控件应设置不得晚于今天；页面筛选和导出链接使用同一规范化日期参数。
  验收标准: `start <= end`、开始/结束不晚于今天的规则同时作用于页面和 `/reports/export?report=sales`；非法日期返回明确错误；契约测试覆盖页面和导出。
  完成记录: 2026-04-29 销售报表复用共享日期控件并设置 `data-max-date=today`，`ReportService` 复用 `SalesQueryService` 日期解析并同时约束页面与 `/reports/export?report=sales`。

- [X] T090 [US4] Decide promotion management page split in `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, `app/services/help_service.py`, `sql/004_helpdoc_seed.sql`, `docs/verification-checklist.md`, `app/blueprints/promotions/routes.py`, `app/templates/promotions/list.html`, `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Promotion Page Boundary Decision`
  输入依赖: `T040`, `T059`, `T060`, `T073`
  确认依据: 当前合同和测试均按一个 `/promotions` 页面承载列表、新建表单和编辑表单；这不是已确认 bug，而是页面职责边界决策。
  输出产物: 明确保留单页管理，或拆分为 `/promotions` 列表、`/promotions/new` 新建、`/promotions/{strategyId}/edit` 编辑的决策记录、HelpDoc 覆盖策略和后续实现范围。
  前端支持: 若拆页，列表页只负责查询与入口，新建/编辑页承载表单；每个新增已登录页面都必须有独立或明确复用的 `moduleName` 与 SQL HelpDoc 数据；若保留单页，应明确当前单页是验收口径。
  验收标准: 决策同步到 HTTP contract、路由、模板、HelpDoc 映射、SQL seed、人工验收清单和契约测试；若新增 `/promotions/new` 或 `/promotions/{strategyId}/edit` 页面，必须同步真实库 HelpDoc upsert 执行方式，不得在未改合同和 HelpDoc 覆盖的情况下把当前实现直接视为缺陷。
  历史完成记录: 2026-04-29 曾明确保留 `/promotions` 单页管理边界；编辑入口映射到 `promotions.form`，规格、HTTP 契约、验收清单与契约测试同步，不新增独立 HelpDoc 页面。
  后续修订: 2026-04-30 人工审查推翻该单页验收口径；当前有效边界以 `T096` 和 `T097` 为准，促销管理拆分为列表、详情、新增和编辑页面。

- [X] T091 [US2] Decide and harden shelf operation constraints in `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/contracts/http-interface.md`, `app/templates/inventory/shelf.html`, `app/services/shelf_service.py`, `app/services/stock_service.py`, `tests/contract/test_inventory_contract.py`
  模块: `US2 / Shelf Operation Constraints`
  输入依赖: `T018`, `T019`, `T024`, `T050`
  确认依据: 货架核心服务端已有批次、数量、库存上限和非法目标校验；但页面数量字段仅 `required`，不是 `type="number"` 且无 `min/step`；“暂存不可售”当前只是下架目标元数据，库存仍加回 `WarehouseStock`，需要明确业务语义。
  输出产物: 货架页正整数数量输入约束、区域/货架/层位选择器、规范化 `ShelfLocation` 规则、暂存不可售语义决策、原因必填规则和追溯/日志展示口径。
  前端支持: 上架/转移货架位置不得再让用户自由填写完整位置文本，必须通过区域、货架、层位三个选择器生成规范化货架位置；上架/下架数量字段必须表达正整数约束；选择暂存不可售时应要求原因并明确后续状态含义。
  验收标准: 服务端仍作为最终约束来源，并拒绝非法区域、货架、层位或绕过选择器提交的任意位置文本；测试覆盖非法目标、小数/非正数量、非法货架位置组件、上架超仓库库存、下架超货架库存、暂存不可售原因缺失和日志/追溯元数据。
  完成记录: 2026-04-29 货架页改为区域/货架/层位选择器，`StockService` 统一校验 `ShelfLocation`，暂存不可售要求原因并以 `WarehouseStock` + `SystemLogs.target_status=held_unavailable` 表达隔离口径；测试覆盖非法组件、小数数量和原因缺失。

---

## Phase 12: Defect Closure - Manual Review Workflow and Page Boundaries

**Purpose**: 登记 2026-04-30 人工审查确认的工作流、筛选能力和页面边界缺陷；本阶段不处理纯 UI 美化，也不把库存报表 Excel 作为缺陷。
**Status**: 已完成。2026-05-05 已实现 T092-T099，并通过 Phase 12 目标测试、ruff 与 JS 语法检查。
**Confirmed Non-Bug**: `/reports/inventory` Excel 导出已包含 `汇总` 与 `明细` 两个 sheet，`明细` sheet 按当前筛选条件逐批次导出；因此不新增“Excel 只导出总数”的修复任务。若后续需要降低误解，可另行登记低优先级体验项，将 `明细` sheet 置于首位或增加导出说明。

- [X] T092 [US2] Convert supplier edit status control to the staff-style switch pattern in `app/templates/suppliers/form.html`, `app/blueprints/suppliers/routes.py`, `tests/contract/test_inventory_contract.py`
  模块: `US2 / Supplier Status Switch`
  输入依赖: `T021`, `T058`
  确认依据: `app/templates/suppliers/form.html` 当前 `business_status` 使用 `select.form-select`；`app/templates/staff/form.html` 已有 `.status-switch-card`、`form-check form-switch`、隐藏字段和标签同步脚本。
  输出产物: 供应商新增/编辑页使用与员工在职/离职一致的 switch 交互表达启用/停用状态；后端必须显式规范化 hidden + checkbox 提交结果，并保持服务端最终校验和停用日志。
  前端支持: 供应商状态控件应显示当前状态文案，勾选表示启用，取消表示停用；隐藏字段必须保证未勾选时仍提交停用值；现有“停用供应商”列表动作可保留作为快捷动作。
  验收标准: 管理员可在供应商编辑页通过 switch 修改启用/停用；非管理员仍不可修改；直接提交非法 `business_status` 仍被服务端拒绝；契约测试覆盖启用、停用和页面 HTML 结构。

- [X] T093 [US1] Add POS cart quantity stepper and tab-scoped draft persistence in `app/templates/pos/index.html`, `app/static/js/pos.js`, `tests/contract/test_pos_contract.py`, `tests/integration/test_checkout_flow.py`
  模块: `US1 / POS Quantity Stepper and Draft Cart Persistence`
  输入依赖: `T027`, `T029`, `T085`
  确认依据: POS 购物车数量当前渲染为单个 `type="number"` 输入；购物车只存在 `state.cart = new Map()` 的前端内存中，刷新或跳转页面后未结算商品会丢失。
  决策记录: 2026-04-30 已决定使用 `sessionStorage` 保存未结算购物车草稿；草稿仅保存当前浏览器标签页的购物车行，刷新或跳转后返回收银台应恢复，结账成功后必须清空，不跨标签页、不跨浏览器重启，不保存会员绑定状态。
  输出产物: `- 1 +` 三段式数量控件、保留中间 `number` 输入的手动输入和键盘上下键能力、当前标签页购物车草稿保存/恢复/清空逻辑、恢复时的库存上限与整数校验。
  前端支持: 点击 `-` 不得把数量降到 0 以下；点击 `+` 不得超过当前可售货架库存；手动输入仍按正整数和库存上限校验；草稿恢复时必须重新校验批次、整数数量和可售货架库存。
  验收标准: 添加商品后刷新或跳转到其他已登录页面再返回 `/pos`，未结算商品仍保留；结账成功进入小票页后草稿清空；小数、零、负数和超库存数量仍被前端与后端拒绝；测试覆盖 stepper、键盘输入、恢复和结账清空。

- [X] T094 [US3] Add sales list name search and button-style detail navigation return in `app/templates/sales/list.html`, `app/templates/sales/detail.html`, `app/services/sales_query_service.py`, `app/repositories/order_repository.py`, `tests/contract/test_sales_contract.py`
  模块: `US3 / Sales Name Search and Detail Navigation`
  输入依赖: `T033`, `T034`, `T035`, `T066`
  确认依据: `/sales` 当前仅支持日期、员工编号和订单状态筛选；销售详情页“返回销售订单列表”为普通文本链接。
  输出产物: 销售列表增加姓名关键词筛选，默认匹配员工姓名和会员姓名；销售详情页返回入口改为按钮样式，并保留返回列表语义。
  前端支持: 搜索栏应与现有销售列表筛选表单合并，分页链接保留姓名关键词参数；详情页返回按钮使用现有按钮样式，不引入新的视觉体系。
  验收标准: 按员工姓名或会员姓名关键词可筛出对应订单；空关键词不影响结果；分页和详情跳转不丢失筛选口径；返回入口在 HTML 中为按钮样式链接。

- [X] T095 [US4] Add inventory report sellable-state filtering without changing Excel export semantics in `app/templates/reports/inventory.html`, `app/blueprints/reports/routes.py`, `app/services/report_service.py`, `app/services/export_service.py`, `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Inventory Report Sellable State Filter`
  输入依赖: `T043`, `T067`, `T068`, `T088`
  确认依据: 库存报表页面当前只提供商品、供应商、批次号和到期日前筛选；`InventoryReportFilters` 无状态字段；当前序列化已有 `sellableState` 展示口径。
  输出产物: 库存报表新增状态筛选：全部、可售、不可售；筛选参数参与页面结果、分页链接和导出链接。
  前端支持: 状态筛选应与现有筛选表单并列；默认“全部”；仓储员仍可浏览但不可导出，管理员/财务导出按当前筛选条件导出全部匹配明细。
  验收标准: “可售”沿用当前展示口径：未过期且货架库存大于 0；“不可售”覆盖已过期或货架库存为 0 的批次；页面 table、JSON 响应和 Excel 明细 sheet 均使用同一筛选口径；不新增“Excel 只导出总数”修复。

- [X] T096 [US4] Complete promotion split-page runtime HelpDoc coverage and contract tests in `app/services/help_service.py`, `sql/004_helpdoc_seed.sql`, `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Promotion Split-Page Contract`
  输入依赖: `T040`, `T073`, `T090`
  确认依据: 2026-04-29 的 `T090` 曾明确保留 `/promotions` 单页；2026-04-30 人工审查改为要求列表、详情、新增和编辑分离，并要求列表搜索。
  规格对齐: 2026-04-30 已先行同步 `specs/001-supermarket-system/spec.md`、`specs/001-supermarket-system/contracts/http-interface.md` 与 `docs/verification-checklist.md`，文档不再声称促销本期保留单页管理。
  输出产物: HelpDoc 映射、HelpDoc SQL seed 和契约测试同步新页面边界：`GET /promotions` 列表、`GET /promotions/new` 新增、`GET /promotions/{strategyId}` 详情、`GET /promotions/{strategyId}/edit` 编辑。
  前端支持: 每个新增已登录页面必须有明确 `moduleName`：`promotions.list` 覆盖列表页，`promotions.detail` 覆盖详情页，`promotions.form` 覆盖新增和编辑表单页。
  验收标准: HelpDoc seed 重复执行不产生重复数据；真实库 HelpDoc 仍可由用户在 SSMS 执行 `sql/004_helpdoc_seed.sql` 完成同步；契约测试覆盖新页面边界。

- [X] T097 [US4] Implement promotion search plus list/detail/new/edit page split in `app/blueprints/promotions/routes.py`, `app/services/promotion_admin_service.py`, `app/repositories/promotion_repository.py`, `app/templates/promotions/list.html`, `app/templates/promotions/detail.html`, `app/templates/promotions/form.html`, `tests/contract/test_reporting_system_contract.py`, `tests/contract/test_promotion_pages_contract.py`
  模块: `US4 / Promotion Search and Split Pages`
  输入依赖: `T096`
  确认依据: 当前 `/promotions` 列表直接 include 表单；`GET /promotions/{strategyId}/edit` 仍渲染同一个 `promotions/list.html`；服务层 `list_strategies()` 不接收搜索参数。
  输出产物: 促销列表仅承载搜索、筛选、列表和进入详情/新增/编辑的入口；新增页和编辑页承载表单；详情页展示策略完整字段和进入编辑的按钮；搜索栏支持按策略编号、策略名称、优惠类型、商品编号等关键字段查询。
  前端支持: 列表页不直接展开新增/编辑表单；“新增”进入 `/promotions/new`；每行“详情”进入 `/promotions/{strategyId}`，详情页提供“编辑”进入 `/promotions/{strategyId}/edit`；搜索栏复用既有列表页搜索/重置交互。
  验收标准: 促销列表搜索、详情、新增、编辑、错误回显、RBAC、HelpDoc 和契约测试均通过；原有 POST/PATCH JSON 能力保持兼容；非法输入不写入策略。

- [X] T098 [US2] Define shelf workbench redesign scope before implementation in `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, `docs/verification-checklist.md`
  模块: `US2 / Shelf Workbench Redesign Decision`
  输入依赖: `T024`, `T050`, `T091`
  确认依据: `/shelf` 当前顺序堆叠上架、转移、下架三个操作表单；页面没有批次库存列表、当前货位、可售/不可售状态或选中批次上下文；但尚未确认最终页面形态。
  输出产物: 明确货架页是否从纯操作页升级为“批次/货位作业台”，以及最小实现范围、筛选口径、批次上下文、动作入口和验收方式。
  前端支持: 若升级为作业台，应优先展示批次号、商品、仓库库存、货架库存、当前货位、到期日期、可售状态，并从列表入口跳转到 `/shelf/{batchId}/edit` 后发起上架、转移、下架/暂存动作；不在本任务中做纯样式美化。
  验收标准: 规格和契约清楚说明 `/shelf` 的目标信息架构；后续实现任务不需要再次讨论页面是否重做，只需按该决策执行。

- [X] T099 [US2] Implement the approved shelf workbench redesign in `app/blueprints/inventory/routes.py`, `app/services/shelf_service.py`, `app/services/stock_service.py`, `app/repositories/product_batch_repository.py`, `app/templates/inventory/shelf.html`, `tests/contract/test_inventory_contract.py`, `tests/integration/test_inventory_flow.py`
  模块: `US2 / Shelf Workbench Implementation`
  输入依赖: `T098`
  确认依据: 需以 `T098` 的最终页面边界为准。
  输出产物: `/shelf` 批次/货位列表、筛选参数和批次作业入口；`/shelf/{batchId}/edit` 批次上下文、上架/转移/下架表单和库存状态联动。
  前端支持: 用户不应在没有批次上下文的情况下盲目手输三个独立表单；页面应支持先在 `/shelf` 查找批次，再通过入口进入 `/shelf/{batchId}/edit` 执行上架、转移、下架或暂存不可售；`/shelf` 不渲染动作表单，仍保留服务端作为最终校验来源。
  验收标准: 页面能按批次、商品、货位和状态筛选；列表页提供 `/shelf/{batchId}/edit` 入口且不渲染动作表单；批次作业页展示仓库库存、货架库存、当前货位和可售状态；上架、转移、下架/暂存动作仍满足整数数量、货位组件和原因必填规则；测试覆盖列表筛选、入口跳转、上下文展示和三类动作。

---

## Phase 13: Defect Closure - Product Batch and Inbound Responsibility Boundary

**Purpose**: 登记 2026-05-11 人工核对确认的“商品与批次”和“入库登记”职责边界偏离；本阶段只处理业务边界、入口拆分、库存流水和验收任务，不处理纯 UI 美化。  
**Status**: 已完成。2026-05-11 已实现 T100-T113，产品/批次/入库职责边界拆分完成。107/108 测试通过（1 个预存问题 `test_reporting_system_flow_covers_alerts_traceability_exports_and_help` 与 Phase 13 无关）。  
**Confirmed Boundary**: 商品主数据、批次主数据和库存作业必须分离；商品编辑只维护商品主信息；新增/编辑批次使用独立入口；入库登记只对已有商品和已有批次增加 `WarehouseStock` 并写 `stock.inbound`；普通批次编辑不得直接修改 `WarehouseStock` 或 `ShelfStock` 绕过库存流水。

- [X] T100 [US2] Record product master, batch master, and stock operation boundaries in `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/data-model.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  模块: `US2 / Product Batch Boundary Decision`
  任务类别: 文档 / 需求与验收
  输入依赖: `T021`, `T022`, `T062`, `T086`
  涉及文件或模块: `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/data-model.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  目标: 明确“商品主数据”“批次主数据”“库存作业”的职责边界，并删除或修订文档中允许商品编辑维护批次库存、入库生成批次的冲突口径。
  输出产物: 文档级边界决策，覆盖商品编辑、批次新增、批次编辑和入库登记的业务关系。
  验收标准: 文档明确 `/products/{productId}/edit` 只负责商品主信息；`/products/{productId}/batches/new` 负责给已有商品新增批次；`/products/{productId}/batches/{batchId}/edit` 负责编辑已有批次主数据且 `BatchID` 不可变；`/inventory/inbound` 不是批次创建入口；普通批次编辑不能绕过库存流水直接改库存。

- [X] T101 [US2] Add contract tests for separated product and batch page boundaries in `tests/contract/test_inventory_contract.py`, `tests/contract/test_product_pages_contract.py`
  模块: `US2 / Product Batch Contract Tests`
  任务类别: 测试 / 契约测试
  输入依赖: `T100`
  涉及文件或模块: `tests/contract/test_inventory_contract.py`, `tests/contract/test_product_pages_contract.py`
  目标: 先用契约测试固定商品编辑、批次新增、批次编辑和商品与批次列表页的目标页面边界。
  输出产物: 失败优先的契约测试，覆盖商品编辑页不渲染“批次维护”、列表页商品级“编辑商品/新增批次”、批次行“编辑批次”、新增批次页、编辑批次页和 `batch_id` 只读行为。
  验收标准: 测试断言商品编辑页不含 `name="batch_id"`、`warehouse_stock`、`shelf_stock` 等批次维护字段；新增批次入口位于商品卡片商品级操作区；批次行含编辑批次入口；编辑批次页预填旧数据并只读展示批次号。

- [X] T102 [US2] Add integration and regression tests for ACC-PRD-BREAD multi-batch and stock-ledger boundaries in `tests/integration/test_inventory_flow.py`, `tests/contract/test_inventory_contract.py`
  模块: `US2 / Multi Batch Integration Tests`
  任务类别: 测试 / 集成与回归
  输入依赖: `T100`, `T101`
  涉及文件或模块: `tests/integration/test_inventory_flow.py`, `tests/contract/test_inventory_contract.py`
  目标: 覆盖商品存在后可追加多个新批次、编辑批次不可改批次号、商品编辑不再提交批次字段、普通批次编辑不能绕过库存流水。
  输出产物: `ACC-PRD-BREAD` 追加第二、第三个新批次的集成测试，以及库存绕过流水回归测试。
  验收标准: 已存在商品 `ACC-PRD-BREAD` 可创建多个唯一 `BatchID`；编辑已有批次提交不同 `batch_id` 被拒绝或忽略且不会主键迁移；商品编辑接口提交批次字段不会新增/修改批次；普通批次编辑提交 `warehouse_stock` 或 `shelf_stock` 时库存不变且不写伪造库存流水。

- [X] T103 [US2] Split product edit route so it only handles product master data in `app/blueprints/products/routes.py`, `app/services/product_service.py`, `app/templates/products/form.html`
  模块: `US2 / Product Edit Boundary`
  任务类别: 后端 / 路由与服务
  输入依赖: `T100`, `T101`
  涉及文件或模块: `app/blueprints/products/routes.py`, `app/services/product_service.py`, `app/templates/products/form.html`
  目标: 调整商品编辑路由和服务，只处理供应商、状态、商品名称、单位、规格单位、零售价和分类。
  输出产物: `/products/{productId}/edit` 与 `PATCH/POST /products/{productId}` 的商品主信息边界。
  前端支持: 商品编辑页移除混合的空白“批次维护”表单，只保留商品主信息字段。
  验收标准: 商品编辑路径不创建批次、不编辑批次、不更新 `WarehouseStock` 或 `ShelfStock`；直接提交 `batch_id`、生产日期、到期日期、采购价、货架位置或库存字段不会导致批次变更；无效商品主信息仍按原有规则拒绝且不会部分更新。

- [X] T104 [US2] Introduce ProductBatchService responsibilities for batch master data in `app/services/product_batch_service.py`, `app/services/product_service.py`, `app/repositories/product_batch_repository.py`
  模块: `US2 / Product Batch Service Boundary`
  任务类别: 后端 / 服务
  输入依赖: `T100`, `T103`
  涉及文件或模块: `app/services/product_batch_service.py`, `app/services/product_service.py`, `app/repositories/product_batch_repository.py`
  目标: 拆分或明确 `ProductService` 与 `ProductBatchService` 职责，避免商品更新混入批次新增/编辑。
  输出产物: 独立批次主数据服务，负责批次创建、批次加载、批次编辑字段校验、批次归属校验和批次二维码数据来源衔接。
  验收标准: `ProductService.create_product()` 和 `ProductService.update_product()` 不再构造或更新 `ProductBatch`；批次服务校验批次必须属于当前商品、`BatchID` 不能重复、生产日期不得晚于到期日期、采购价非负；既有批次二维码生成能力仍以 `BatchID` 为输入保留，不因页面拆分丢失。2026-05-20 Phase 26 起，批次服务必须拒绝普通批次新增/编辑中的货位字段。

- [X] T105 [US2] Add independent batch create route and page for existing products in `app/blueprints/products/routes.py`, `app/services/product_batch_service.py`, `app/templates/products/batch_form.html`
  模块: `US2 / Batch Create`
  任务类别: 后端 / 前端
  输入依赖: `T101`, `T104`
  涉及文件或模块: `app/blueprints/products/routes.py`, `app/services/product_batch_service.py`, `app/templates/products/batch_form.html`
  目标: 新增 `/products/<product_id>/batches/new` 独立入口，用于给指定已存在商品新增批次。
  输出产物: 新增批次 GET 页面与提交路径，显示所属商品信息并填写新批次主数据。
  前端支持: 页面展示商品编号、商品名称、分类、供应商、单位和状态；表单填写 `batch_id`、生产日期、到期日期和采购价；新增完成后可继续生成或查看该 `BatchID` 对应二维码。2026-05-20 Phase 26 起，新增批次页面不再填写货位字段。
  验收标准: 只能给已存在商品新增批次；`batch_id` 全局唯一且不能为空；日期和采购价合法；新批次库存默认 `WarehouseStock=0`、`ShelfStock=0`，货位默认为未上架，真实到货数量必须走入库登记；若未来允许初始建档库存，必须在任务中追加 UI 文案和测试，不在本任务默认开放；批次二维码功能不回退。

- [X] T106 [US2] Add independent batch edit route and page with immutable batch id in `app/blueprints/products/routes.py`, `app/services/product_batch_service.py`, `app/templates/products/batch_form.html`
  模块: `US2 / Batch Edit`
  任务类别: 后端 / 前端
  输入依赖: `T101`, `T104`, `T105`
  涉及文件或模块: `app/blueprints/products/routes.py`, `app/services/product_batch_service.py`, `app/templates/products/batch_form.html`
  目标: 新增 `/products/<product_id>/batches/<batch_id>/edit` 独立入口，用于编辑已有批次主数据。
  输出产物: 编辑批次 GET 页面与提交路径，预填旧数据并只读展示 `batch_id`。
  前端支持: 允许修改生产日期、到期日期和采购价等批次主信息；`batch_id` 只读展示，不作为可编辑输入；当前货位只读展示，保留批次二维码查看或生成入口。
  验收标准: 服务端确认批次属于当前商品；绕过前端提交不同 `batch_id` 时拒绝或忽略且不迁移主键；普通批次编辑不作为常规库存或货位变更入口。

- [X] T107 [US2] Keep batch inventory fields read-only in normal batch edit and document separate correction work in `app/services/product_batch_service.py`, `app/templates/products/batch_form.html`, `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/quickstart.md`, `docs/verification-checklist.md`
  模块: `US2 / Batch Inventory Boundary`
  任务类别: 后端 / 前端 / 文档
  输入依赖: `T104`, `T106`
  涉及文件或模块: `app/services/product_batch_service.py`, `app/templates/products/batch_form.html`, `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/quickstart.md`, `docs/verification-checklist.md`
  目标: 防止普通批次编辑绕过 `stock.inbound`、上架、下架、报废或库存校正流水直接改库存。
  输出产物: 批次编辑页库存只读展示策略，以及“库存校正未实现前不得混入普通批次编辑”的规格和验收说明。
  前端支持: `warehouse_stock` 和 `shelf_stock` 在普通批次编辑页只读展示或不作为表单提交字段；页面不得暗示可通过编辑批次完成真实库存变更。
  验收标准: 普通批次编辑服务拒绝或忽略库存字段；库存变化只来自入库登记、库存报废、上架/下架或独立库存校正；若需要管理员库存校正，必须另开后续实现任务并写 `stock.adjustment` 或等价 audit 日志。

- [X] T108 [US2] Update product and batch list UI action placement in `app/templates/products/list.html`
  模块: `US2 / Product Batch List UI`
  任务类别: 前端
  输入依赖: `T105`, `T106`
  涉及文件或模块: `app/templates/products/list.html`
  目标: 商品与批次列表页按商品卡片和批次行拆分操作入口。
  输出产物: 每个商品卡片商品级操作区显示“编辑商品”和“新增批次”，每个已有批次行显示自己的“编辑批次”按钮。
  前端支持: “新增批次”与“编辑商品”并列；“编辑批次”只出现在对应批次行；不要把“新增批次”放进某个批次行。
  验收标准: 用户从 `ACC-PRD-BREAD` 商品卡片能进入新增批次页；用户从任意已有批次行能进入该批次编辑页；无批次商品仍显示商品级新增批次入口。

- [X] T109 [US2] Harden inbound registration as existing product and existing batch only in `app/blueprints/inventory/routes.py`, `app/services/inbound_service.py`, `app/templates/inventory/inbound.html`, `app/services/stock_service.py`
  模块: `US2 / Inbound Existing Batch Only`
  任务类别: 后端 / 前端
  输入依赖: `T100`, `T105`
  涉及文件或模块: `app/blueprints/inventory/routes.py`, `app/services/inbound_service.py`, `app/templates/inventory/inbound.html`, `app/services/stock_service.py`
  目标: 入库登记只对已有商品、已有批次做入库登记，不创建批次、不编辑批次主数据。
  输出产物: 商品选择、已有批次选择、入库数量和备注提交路径，以及 `stock.inbound` 日志口径。
  前端支持: 入库登记页只允许用户输入入库数量和备注；不允许修改生产日期、到期日期、采购价、货架位置或库存主数据。
  验收标准: 不存在商品、不存在批次、批次不属于所选商品、停用供应商或下架商品的入库请求被拒绝；成功入库只增加目标批次 `WarehouseStock`，生成 `INB-*` 入库记录号，写 `stock.inbound` 结构化日志并保留已有回退/冲销能力。

- [X] T110 [US2] Display complete selected product and batch context on inbound page in `app/templates/inventory/inbound.html`, `app/blueprints/inventory/routes.py`
  模块: `US2 / Inbound Context UI`
  任务类别: 前端 / 后端
  输入依赖: `T109`
  涉及文件或模块: `app/templates/inventory/inbound.html`, `app/blueprints/inventory/routes.py`
  目标: 入库登记页在选择商品和批次后展示完整商品和批次信息，降低选错批次风险。
  输出产物: 商品/批次上下文展示数据和页面展示区。
  前端支持: 商品信息展示商品编号、商品名称、分类、供应商、零售价、单位、状态；批次信息展示批次号、生产日期、到期日期、采购价、当前仓库库存、当前货架库存、货架位置、是否临期/是否过期。
  验收标准: 切换商品后只显示该商品已有批次；切换批次后上下文同步更新；页面可提交字段仍只有 `batch_id`、入库数量和备注。

- [X] T111 [US2] Update product and inbound contract tests after route split in `tests/contract/test_inventory_contract.py`, `tests/contract/test_product_pages_contract.py`
  模块: `US2 / Split Route Contract Coverage`
  任务类别: 测试 / 契约测试
  输入依赖: `T102`, `T103`, `T105`, `T106`, `T108`, `T109`, `T110`
  涉及文件或模块: `tests/contract/test_inventory_contract.py`, `tests/contract/test_product_pages_contract.py`
  目标: 将现有固化偏离行为的测试改为验证新边界，避免继续要求商品编辑直接修改批次库存。
  输出产物: 契约测试覆盖商品编辑页瘦身、新增批次入口、编辑批次入口、入库上下文展示和已有批次入库。
  验收标准: 旧的“商品编辑提交 `warehouse_stock` / `shelf_stock` 并直接改变批次库存”断言被移除或改为拒绝/不变；入库成功仍断言 `stock.inbound` 日志、备注元数据和回退能力。

- [X] T112 [US2] Update quickstart and manual acceptance paths for product-batch-inbound workflow in `specs/001-supermarket-system/quickstart.md`, `docs/verification-checklist.md`
  模块: `US2 / Manual Acceptance Documentation`
  任务类别: 文档 / 验收
  输入依赖: `T100`, `T105`, `T106`, `T109`, `T110`
  涉及文件或模块: `specs/001-supermarket-system/quickstart.md`, `docs/verification-checklist.md`
  目标: 更新验收说明中的用户路径，明确“先建立商品与批次，再做入库登记”。
  输出产物: 人工验收步骤覆盖商品卡片新增批次、批次行编辑批次、入库登记选择已有批次、入库后日志/库存校验。
  验收标准: 验收文档不再要求或暗示入库登记创建批次；不再要求或暗示商品编辑页填写 `batch_id`；明确库存校正如未实现，应作为后续独立任务，而不是混入普通批次编辑。

- [X] T113 [US2] Preserve execution guardrails for Phase 13 documentation and implementation handoff in `specs/001-supermarket-system/tasks.md`
  模块: `US2 / Task Documentation Guardrail`
  任务类别: 文档 / 执行约束
  输入依赖: `T100`, `T101`, `T102`, `T112`
  涉及文件或模块: `specs/001-supermarket-system/tasks.md`
  目标: 明确任务登记和文档对齐阶段不得夹带业务实现；后续执行 `T101-T112` 时按各任务文件范围分别修改测试、路由、服务、模板和验收文档。
  输出产物: 任务文档中的执行约束记录和 Phase 13 交接说明。
  验收标准: 本轮文档对齐提交不得包含 `app/`、`sql/`、`tests/` 等业务实现文件变更，不得附带 git commit；后续执行 Phase 13 实现任务时不得把无关重构或未列明文件混入对应任务。
  完成记录: 2026-05-11 T100 仅标记 tasks.md 中的已完成状态，未引入 app/、sql/、tests/ 变更。后续 T101-T112 按各任务列明的文件范围执行，不混入无关重构。Phase 13 状态下文仅修改 tasks.md 任务勾选状态和本说明。

### Phase 13 Dependencies & Execution Notes

- `T100` 先同步规格、计划、数据模型和 HTTP 契约边界，解除当前文档矛盾。
- `T101-T102` 先写失败优先测试，覆盖页面边界、多批次追加、`BatchID` 不可变和库存流水防绕过。
- `T103-T108` 实现商品编辑瘦身、批次服务拆分、批次新增/编辑页面、库存只读边界和商品列表入口。
- `T109-T110` 强化入库只选择已有商品/已有批次，并展示完整商品与批次上下文。
- `T111-T112` 更新契约测试和人工验收文档，移除旧的商品编辑直改批次库存断言。
- `T113` 只约束本次文档对齐和后续任务执行纪律，不禁止 `T101-T112` 在实现阶段修改其各自列明的测试或业务文件。

---

## Phase 14: Polish - Integer Quantity Display and Serialization

**Purpose**: 修复库存数量在后端 JSON 序列化和前端模板展示中残留的小数尾数问题（如 `5.000` → `5`）。统一增加 `format_quantity()` 辅助函数，替换各 service 分散的 `f"{value:.3f}"` 序列化；前端模板将 `"%.3f"|format` 改为直接整数展示。Phase 14 当时只处理展示与序列化；Phase 22 进一步将数量 SQL 字段收口为 `INT`。
**Status**: 已完成。2026-05-11 已实现 T114-T127，118/119 测试通过（1 个预存问题与 Phase 14 无关）。Phase 14 的“不改 SQL schema”边界已被 Phase 22 superseded。

- [X] T114 [P] Create shared `format_quantity()` helper in `app/services/common.py`
  模块: `Phase 14 / Shared Formatter`
  输入依赖: 无（独立新文件）
  涉及文件或模块: `app/services/common.py`
  目标: 新建统一数量格式化函数 `format_quantity(value: Decimal) -> str`，返回 `str(int(value))`。
  验收标准: 函数接受 `Decimal("5.000")` 返回 `"5"`；接受 `Decimal("0")` 返回 `"0"`；接受 `Decimal("123")` 返回 `"123"`；内部使用 `int()` 转换，不依赖 `.3f` 格式化。

- [X] T115 [P] Replace `:.3f` serialization with `format_quantity()` in `app/services/stock_service.py`
  模块: `Phase 14 / Stock Service Serialization`
  输入依赖: `T114`
  涉及文件或模块: `app/services/stock_service.py`
  目标: 将所有 `f"{value:.3f}"` 格式的库存数量序列化替换为 `format_quantity(value)`。
  验收标准: `warehouse_stock`、`shelf_stock`、`quantity` 等字段在 JSON 响应中不再出现 `.000` 尾数；整数校验逻辑（`_normalize()`）不变。

- [X] T116 [P] Replace `:.3f` serialization with `format_quantity()` in `app/services/checkout_service.py`
  模块: `Phase 14 / Checkout Service Serialization`
  输入依赖: `T114`
  涉及文件或模块: `app/services/checkout_service.py`
  目标: 将结账结果中数量字段的 `:.3f` 序列化替换为 `format_quantity()`。
  验收标准: 结账响应中 `quantity` 字段显示为整数形式；`_qty()` 精度常量可同步调整为 `Decimal("1")` 或保留但输出时用 `format_quantity()`。

- [X] T117 [P] Replace `:.3f` serialization with `format_quantity()` in `app/services/shelf_service.py`
  模块: `Phase 14 / Shelf Service Serialization`
  输入依赖: `T114`
  涉及文件或模块: `app/services/shelf_service.py`
  目标: 将货架操作响应中 `warehouse_stock`、`shelf_stock` 的 `:.3f` 序列化替换为 `format_quantity()`。
  验收标准: 上架、下架、转移确认响应中库存数量显示为整数形式。

- [X] T118 [P] Replace `:.3f` serialization with `format_quantity()` in `app/services/inbound_service.py`
  模块: `Phase 14 / Inbound Service Serialization`
  输入依赖: `T114`
  涉及文件或模块: `app/services/inbound_service.py`
  目标: 将入库确认响应中库存数量的 `:.3f` 序列化替换为 `format_quantity()`。
  验收标准: 入库确认 JSON 中 `warehouseStock`、`shelfStock` 等字段显示为整数。

- [X] T119 [P] Replace `:.3f` serialization with `format_quantity()` in `app/services/scrap_service.py`
  模块: `Phase 14 / Scrap Service Serialization`
  输入依赖: `T114`
  涉及文件或模块: `app/services/scrap_service.py`
  目标: 将报废确认响应中库存数量的 `:.3f` 序列化替换为 `format_quantity()`。
  验收标准: 报废预览和确认响应中库存数量显示为整数形式。

- [X] T120 [P] Replace `:.3f` serialization with `format_quantity()` in `app/services/pos_catalog_service.py`
  模块: `Phase 14 / POS Catalog Serialization`
  输入依赖: `T114`
  涉及文件或模块: `app/services/pos_catalog_service.py`
  目标: 将 POS 商品/批次查询响应中 `shelfStock` 的 `:.3f` 序列化替换为 `format_quantity()`。
  验收标准: `/api/pos/products` 和 `/api/pos/batches/{batchId}` 返回的 `shelfStock` 为整数形式。

- [X] T121 [P] Replace `:.3f` serialization with `format_quantity()` in `app/services/traceability_service.py`
  模块: `Phase 14 / Traceability Service Serialization`
  输入依赖: `T114`
  涉及文件或模块: `app/services/traceability_service.py`
  目标: 将批次追溯响应中库存数量的 `:.3f` 序列化替换为 `format_quantity()`。
  验收标准: 追溯结果中库存数量显示为整数形式。

- [X] T122 [P] Replace `:.3f` serialization with `format_quantity()` in `app/services/alert_service.py`
  模块: `Phase 14 / Alert Service Serialization`
  输入依赖: `T114`
  涉及文件或模块: `app/services/alert_service.py`
  目标: 将库存预警响应中 `shelfStock` 的 `:.3f` 序列化替换为 `format_quantity()`；`LOW_STOCK_THRESHOLD` 常量可保留。
  验收标准: 预警列表中货架库存显示为整数形式。

- [X] T123 [P] Replace `"%.3f"|format` with direct integer display in `app/templates/sales/detail.html`
  模块: `Phase 14 / Sales Detail Template`
  输入依赖: `T116`（确保后端传入模板的数据已为整数）
  涉及文件或模块: `app/templates/sales/detail.html`
  目标: 将第85行 `{{ "%.3f"|format(detail.quantity) }}` 改为 `{{ detail.quantity }}`。
  验收标准: 订单详情页中的销售数量不再显示 `.000` 尾数。

- [X] T124 [P] Replace `"%.3f"|format` with direct integer display in `app/templates/pos/checkout_result.html`
  模块: `Phase 14 / Checkout Result Template`
  输入依赖: `T116`（确保后端传入模板的数据已为整数）
  涉及文件或模块: `app/templates/pos/checkout_result.html`
  目标: 将第57行 `{{ "%.3f"|format(detail.quantity) }}` 改为 `{{ detail.quantity }}`。
  验收标准: 结账小票页中的数量不再显示 `.000` 尾数。

- [X] T125 [P] Add unit tests for `format_quantity()` in `tests/unit/test_format_quantity.py`
  模块: `Phase 14 / Unit Tests`
  输入依赖: `T114`
  涉及文件或模块: `tests/unit/test_format_quantity.py`
  目标: 覆盖 `format_quantity()` 的正整数、零、大整数和边界输入。
  验收标准: 测试断言 `Decimal("5.000")` → `"5"`、`Decimal("0.000")` → `"0"`、`Decimal("123")` → `"123"`、`Decimal("999999.000")` → `"999999"`。

- [X] T126 [P] Add assertions in contract tests that JSON quantities contain no `.000` suffix in `tests/contract/test_inventory_contract.py`, `tests/contract/test_product_pages_contract.py`
  模块: `Phase 14 / Contract Test Assertions`
  输入依赖: `T115`, `T117`, `T118`, `T119`
  涉及文件或模块: `tests/contract/test_inventory_contract.py`, `tests/contract/test_product_pages_contract.py`
  目标: 在现有入库、报废、上架、下架契约测试中补充断言：JSON 响应中的 `warehouseStock`、`shelfStock`、`quantity` 字段不匹配 `\.000` 模式。
  验收标准: 测试能捕获任何回归引入的小数尾数。

- [X] T127 [P] Add integer display assertions in integration tests in `tests/integration/test_inventory_flow.py`
  模块: `Phase 14 / Integration Test Assertions`
  输入依赖: `T115`, `T116`, `T117`, `T118`, `T119`
  涉及文件或模块: `tests/integration/test_inventory_flow.py`
  目标: 在库存流转集成测试中补充断言：入库、上架、下架、报废后的库存确认数据不含 `.000`。
  验收标准: 集成测试覆盖完整库存动作链路的整数展示。

### Phase 14 Dependencies & Execution Notes

- `T114` 必须先完成，所有 service 替换任务（`T115-T122`）依赖它。
- `T115-T122` 全部可并行执行，因为各自修改独立文件。
- `T123-T124` 可与 `T115-T122` 并行，但依赖对应 service 已将模板上下文中的数量转为整数。
- `T125-T127` 在所有实现任务完成后执行，验证无回归。
- Phase 14 本身不修改 `sql/` 目录下的文件；Phase 22 supersedes 此边界并负责将数量字段从 `DECIMAL(18,3)` 迁移为 `INT`。
- 保留 `StockService._normalize()` 和 `CheckoutService._aggregate_items()` 中的现有整数校验逻辑。

---

## Phase 15: Defect Closure - Promotion Strategy Status Search and Permanent Effect

**Purpose**: 追加促销策略列表与表单体验收口：列表参考供应商管理页支持状态筛选并用颜色标识状态；新增/编辑促销策略支持永久生效开关；开始时间新增“不能超过今天后推 1 年”的前后端约束。Phase 22 最终要求状态筛选从数据库启停字段扩展为业务展示状态，覆盖启用、停用、已过期、未生效和永久生效，并要求“仅看永久生效”列表筛选点击即生效。
**Status**: 已完成的历史任务；其中“不改 schema / 9999 哨兵 / 取消永久默认 30 天”的旧口径已被 Phase 22 superseded。本阶段不再作为新的执行入口。
**Confirmed Boundary**: Phase 22 后永久生效以 `IsPermanent=1` 且 `EndTime=NULL` 表达；取消永久生效不恢复旧结束时间，且非永久促销必须显式填写 `EndTime`。列表状态由 `Status`、`StartTime`、`IsPermanent`、`EndTime` 按固定顺序派生，不再把所有 `Status=1` 策略直接展示为“启用”。

- [X] T128 [US4] Record promotion permanent-effect and date-limit requirements in `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, `docs/verification-checklist.md`, `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/data-model.md`
  模块: `US4 / Promotion Requirement Delta`
  任务类别: 文档 / 验收
  输入依赖: `T073`, `T096`, `T097`
  涉及文件或模块: `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, `docs/verification-checklist.md`, `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/data-model.md`
  目标: 固化本阶段促销管理行为边界；Phase 22 后最终边界为 `IsPermanent=1` 且 `EndTime=NULL` 表达永久生效、取消永久后必须显式填写 `EndTime`、开始时间最多后推 1 年、状态筛选和状态颜色标识，并补齐 plan 与 data-model 的一致性说明。
  验收标准: 文档明确 `StartTime` 仍为真实开始时间；永久生效不放宽 `StartTime`；取消永久后 `EndTime` 不恢复旧值且缺失时返回校验错误；新增和编辑都执行开始时间上限校验；列表状态筛选至少支持全部、启用、停用、已过期、未生效；HTTP 契约说明 `GET /promotions` 的 `q`/`status`/`permanent` 查询参数和 POST/PATCH 的 `permanent`/`permanent_effect`/`end_time` 语义；plan.md 包含 Phase 22 计划/约束；data-model.md 在 `PromotionStrategies` 表说明中记录 `IsPermanent` 与 nullable `EndTime` 约束。2026-05-13 的已过期/未生效和即时永久筛选扩展由 Phase 22 吸收。
  完成记录: 2026-05-11 T128 仅修改规格、HTTP 契约、数据模型、计划、人工验收清单和本任务条目；未修改 `app/`、`tests/`、`sql/` 业务或测试文件；未勾选 `T129+`。

- [X] T129 [P] [US4] Add promotion page regression tests in `tests/contract/test_promotion_pages_contract.py`, `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Promotion Page Contract Tests`
  任务类别: 测试 / 契约测试
  输入依赖: `T128`
  涉及文件或模块: `tests/contract/test_promotion_pages_contract.py`, `tests/contract/test_reporting_system_contract.py`
  目标: 先写失败优先测试，覆盖促销列表状态筛选、状态 badge、新增/编辑表单永久生效开关、结束时间只读状态、提示文案和错误回显。
  验收标准: 测试断言 `/promotions?status=active` 展示普通启用和已开始的永久生效策略、`/promotions?status=inactive` 只展示停用策略、状态列包含颜色 badge；新增和编辑表单包含“永久生效”控件，取消永久后缺少结束时间时返回校验错误；错误回显时永久生效状态或用户输入值不丢失。2026-05-13 的已过期/未生效和即时永久筛选扩展测试由 Phase 22 吸收。

- [X] T130 [P] [US4] Add promotion admin validation tests in `tests/unit/test_promotion_engine.py`, `tests/contract/test_reporting_system_contract.py`
  模块: `US4 / Promotion Validation Tests`
  任务类别: 测试 / 单元测试 / 契约测试
  输入依赖: `T128`
  涉及文件或模块: `tests/unit/test_promotion_engine.py`, `tests/contract/test_reporting_system_contract.py`
  目标: 覆盖后端兜底规则：新增和编辑促销策略时 `StartTime` 不能超过今天后推 1 年，永久生效的远期 `EndTime` 不放宽 `StartTime`。
  验收标准: 构造开始时间为今天后 1 年内的 payload 可通过；开始时间超过今天后推 1 年的 POST/PATCH 返回 400 并提示“开始时间不能超过一年后。”；永久生效 payload 写入 `IsPermanent=1, EndTime=NULL` 时仍执行开始时间上限，且未来开始的永久促销不得显示为 active。

- [X] T131 [US4] Implement promotion status filters following supplier list patterns in `app/services/promotion_admin_service.py`, `app/repositories/promotion_repository.py`, `app/blueprints/promotions/routes.py`
  模块: `US4 / Promotion Status Filtering`
  任务类别: 后端 / 查询
  输入依赖: `T129`
  涉及文件或模块: `app/services/promotion_admin_service.py`, `app/repositories/promotion_repository.py`, `app/blueprints/promotions/routes.py`
  目标: 参考供应商管理的 `active_only` 查询分层；Phase 22 后促销列表最终采用业务派生状态筛选，覆盖全部、启用、停用、已过期、未生效。
  验收标准: 服务层解析 `status=all|active|inactive|expired|not_started`，非法值回退或拒绝方式与现有列表参数风格一致；仓储层在关键词筛选之外追加业务状态条件；HTML 和 JSON 列表响应保留当前查询状态；不改变 `/promotions/active` 的既有语义。2026-05-13 的业务状态派生筛选扩展由 Phase 22 吸收。

- [X] T132 [US4] Extend reusable date-field max-date behavior from sales order sample in `app/static/js/sales-date-field.js`, `app/templates/promotions/form.html`
  模块: `US4 / Date Field Frontend Constraint`
  任务类别: 前端 / 日期控件
  输入依赖: `T130`
  涉及文件或模块: `app/static/js/sales-date-field.js`, `app/templates/promotions/form.html`, `app/templates/sales/list.html`, `app/services/sales_query_service.py`
  目标: 参考销售订单样例中 `app/templates/sales/list.html` 的 `data-max-date="today"`、`app/static/js/sales-date-field.js` 的禁用未来日期逻辑，以及 `SalesQueryService` 的后端兜底模式；促销开始时间改为“不能超过今天后推 1 年”。
  验收标准: 日期控件支持促销开始时间的最大日期声明，例如 `data-max-date="today-plus-1-year"` 或等价显式上限；日历禁用超过一年后的日期，手输超过上限时显示“开始时间不能超过一年后（YYYY/MM/DD）。”并阻止提交；销售订单页面的 `data-max-date="today"` 行为和提示不回退。

- [X] T133 [US4] Implement permanent-effect toggle in `app/templates/promotions/form.html`, `app/static/js/sales-date-field.js`, `app/services/promotion_admin_service.py`
  模块: `US4 / Promotion Permanent Effect`
  任务类别: 前端 / 后端
  输入依赖: `T129`, `T130`, `T132`
  涉及文件或模块: `app/templates/promotions/form.html`, `app/static/js/sales-date-field.js`, `app/services/promotion_admin_service.py`
  目标: 新增/编辑促销策略表单提供“永久生效”开关；开启时保存 `IsPermanent=1, EndTime=NULL` 并禁用结束时间输入；取消时结束时间恢复可编辑且必须由用户显式填写。
  验收标准: 开启永久生效后后端保存 `IsPermanent=1, EndTime=NULL`；结束时间输入框不可修改且不会提交中文或 9999 哨兵；取消开关后不恢复旧结束时间、不自动填 today+30d，缺失结束时间时返回校验错误；提示文案位于永久生效控件下方；开始时间不被该切换逻辑读取或改写。

- [X] T134 [US4] Update promotion list and detail status presentation in `app/templates/promotions/list.html`, `app/templates/promotions/detail.html`
  模块: `US4 / Promotion Status UI`
  任务类别: 前端
  输入依赖: `T131`
  涉及文件或模块: `app/templates/promotions/list.html`, `app/templates/promotions/detail.html`
  目标: 促销列表参考供应商管理页的搜索和状态展示，状态栏使用颜色 badge，并在筛选区提供状态筛选控件。
  验收标准: 启用/永久生效/停用/已过期/未生效均使用颜色 badge；筛选控件提交后保留 `q` 和 `status` 参数；重置恢复全部状态；详情页状态展示同步使用颜色标识；列表的策略数量提示与当前筛选结果一致。2026-05-13 的已过期/未生效 badge 与永久生效即时筛选 UI 扩展由 Phase 22 吸收。

- [X] T135 [US4] Add backend permanent-end and start-date validation in `app/services/promotion_admin_service.py`, `app/models/promotion.py`
  模块: `US4 / Promotion Backend Guardrails`
  任务类别: 后端 / 校验
  输入依赖: `T130`, `T133`
  涉及文件或模块: `app/services/promotion_admin_service.py`, `app/models/promotion.py`
  目标: 服务端集中处理 `IsPermanent`、nullable `EndTime` 和开始时间上限校验，新增和编辑共用；模型展示辅助通过 `is_permanent_flag` 识别永久生效。
  验收标准: `_apply_payload()` 或等价入口能识别表单/JSON 中的永久生效标记并写入 `IsPermanent=1, EndTime=NULL`；`_validate()` 拒绝 `strategy.start_time.date() > today + 1 year`；2 月 29 日场景采用自然年份后推规则并落到有效日期；`PromotionStrategy.is_active()` 对未来开始的永久促销返回 False，对已开始的永久促销返回 True；Phase 22 修改 `sql/001_core_schema.sql` 和模型列定义以承载 `IsPermanent` 与 nullable `EndTime`。

- [X] T136 [US4] Run focused promotion verification in `tests/contract/test_promotion_pages_contract.py`, `tests/contract/test_reporting_system_contract.py`, `tests/unit/test_promotion_engine.py`
  模块: `US4 / Promotion Verification`
  任务类别: 测试 / 回归验证
  输入依赖: `T131`, `T132`, `T133`, `T134`, `T135`
  涉及文件或模块: `tests/contract/test_promotion_pages_contract.py`, `tests/contract/test_reporting_system_contract.py`, `tests/unit/test_promotion_engine.py`
  目标: 执行本阶段聚焦测试，确认状态筛选、永久生效、开始时间上限和既有促销校验均通过。
  验收标准: 指定 pytest 测试全部通过；若出现与本阶段无关的既有失败，记录失败测试名和原因，不借本阶段修改无关模块；确认未产生任何 `sql/` schema 变更。

- [X] T137 [US4] Add next strategy ID generator in `app/services/promotion_admin_service.py`
  模块: `US4 / Strategy ID Auto-Generation`
  任务类别: 后端
  输入依赖: `T128`（文档已固化 ID 格式 `DIS{YYYY}-{NN}`）
  涉及文件或模块: `app/services/promotion_admin_service.py`, `app/repositories/promotion_repository.py`
  目标: 新增 `generate_next_strategy_id()` 方法，按种子数据格式 `DIS{YYYY}-{NN}` 自动生成下一个策略编号。
  验收标准: 查询已有 `strategy_id` 中匹配 `DIS{今年}-%` 的最大序号，返回 `DIS{今年}-{max+1:02d}`；当年无策略时返回 `DIS{今年}-01`；不在创建路径中生成，仅作为纯查询方法暴露给 route 层。

- [X] T138 [US4] Pre‑fill strategy ID and default start‑time in `app/blueprints/promotions/routes.py`
  模块: `US4 / New Promotion Defaults`
  任务类别: 后端 / 路由
  输入依赖: `T137`
  涉及文件或模块: `app/blueprints/promotions/routes.py`
  目标: 新增促销页面向服务端获取下一个策略编号并只读展示；开始时间默认今天。
  验收标准: `GET /promotions/new` 渲染表单时 `strategy_id` 预填为 `generate_next_strategy_id()` 结果，`start_time` 预填为 `date.today()`；`POST /promotions` 忽略前端提交的 `strategy_id`，使用服务端 `generate_next_strategy_id()` 生成的值创建策略；编辑模式不受影响。

- [X] T139 [US4] Make strategy ID always read‑only in `app/templates/promotions/form.html`
  模块: `US4 / Strategy ID Readonly UI`
  任务类别: 前端
  输入依赖: `T138`
  涉及文件或模块: `app/templates/promotions/form.html`
  目标: 策略编号输入框在新增和编辑模式下均只读展示。
  验收标准: `#strategy_id` 始终带 `readonly` 属性；新增和编辑页均不可编辑；提交时值仍随表单发送但后端忽略。

### Phase 15 Dependencies & Execution Notes

- `T128` 先完成历史文档边界；Phase 22 已 supersede 该边界并允许受控新增 `IsPermanent`。
- `T129-T130` 先写失败优先测试，分别覆盖页面行为和后端校验。
- `T131` 可与 `T132` 并行；`T133` 依赖日期控件扩展和校验测试。
- `T134` 依赖状态筛选后端参数；`T135` 是保存层兜底，必须覆盖新增和编辑。
- `T136` 只运行聚焦测试；Phase 15 本身不再作为 schema 执行入口，`IsPermanent` 由 Phase 22 统一引入。
- `T137-T139` 为策略编号自动生成与表单默认值闭环，依次依赖，在 `T136` 验证通过后执行。

---

## Phase 16: 筛选控件类型修正

**Purpose**: 将三态状态筛选统一为按钮组，多选项枚举保留下拉框；供应商 switch 迁移为按钮组并兼容旧参数；会员新增等级下拉框；商品新增状态按钮组。

**Constraint**: 本轮不做全局视觉重构、不抽公共组件/宏/模板、不统一表格/分页/CSS/页面布局。仅做筛选控件类型和必要查询参数的局部修正。

**Reference**: 按钮组写法参照 `app/templates/staff/list.html:42-53`（当前已是标准三态按钮组）。

---

### Phase 16-1: US-F1 — 既有下拉框改为三态按钮组（参数不变，零后端改动） (Priority: P1)

**Goal**: 将促销策略、货架管理、库存报表三个页面的状态下拉框替换为三态按钮组。参数名和值不变，后端零改动。

**Independent Test**: 在每个页面分别点击三个状态按钮，确认筛选结果正确、分页重置为第1页、URL 参数不变。

- [X] T140 [P] [US-F1] 促销策略状态下拉框改为三态按钮组 in `app/templates/promotions/list.html`
  模块: `US-F1 / 促销策略筛选控件`
  输入依赖: `T134`（Phase 15 促销状态筛选已完成）
  涉及文件或模块: `app/templates/promotions/list.html`
  目标: 移除 `<select id="promotion-status" name="status">` 及其 `<option>` 子元素；替换为三个 `<button type="submit" name="status">` 按钮（全部: btn-primary, 启用: btn-success, 停用: btn-secondary），激活态实色非激活态 outline；保留 `<input type="hidden" name="page" value="1">`；移除 `extra_scripts` 块中监听 `#promotion-status` change 事件的 JS（`promotions/list.html:182-189`）。
  验收标准: 点击任一状态按钮后表单提交、URL 参数 `status=all|active|inactive` 不变、列表筛选正确、分页回到第1页；无 JS 报错。

- [X] T141 [P] [US-F1] 货架管理状态下拉框改为三态按钮组 in `app/templates/inventory/shelf.html`
  模块: `US-F1 / 货架管理筛选控件`
  输入依赖: 无（纯模板变更）
  涉及文件或模块: `app/templates/inventory/shelf.html`
  目标: 移除 `<select id="shelf_state" name="state">` 及其 Jinja `for option in state_options` 循环；替换为三个 `<button type="submit" name="state">` 按钮（全部: btn-primary, 可售: btn-success, 不可售: btn-secondary），激活态实色非激活态 outline；放置在原 `<div class="col-md-2">` 内，label 保持"状态"。
  验收标准: 点击任一状态按钮后表单提交、URL 参数 `state=all|sellable|unsellable` 不变、列表筛选正确；返回链接（`return_query`）仍正确拼接 `state` 参数。

- [X] T142 [P] [US-F1] 库存报表状态下拉框改为三态按钮组 in `app/templates/reports/inventory.html`
  模块: `US-F1 / 库存报表筛选控件`
  输入依赖: 无（纯模板变更）
  涉及文件或模块: `app/templates/reports/inventory.html`
  目标: 移除 `<select id="state" name="state">` 及其 `<option>` 子元素；替换为三个 `<button type="submit" name="state">` 按钮（全部: btn-primary, 可售: btn-success, 不可售: btn-secondary），激活态实色非激活态 outline；放置在原 `<div class="col-md-2">` 内，label 保持"库存状态"。
  验收标准: 点击任一状态按钮后表单提交、URL 参数 `state=all|sellable|unsellable` 不变、列表筛选正确；导出 Excel 的 URL 仍拼接正确的 `state` 参数。

---

### Phase 16-2: US-F2 — 新增会员等级下拉框 (Priority: P2)

**Goal**: 会员管理列表新增会员等级下拉框筛选，等级来自 `MemberLevelService.rules()`（6 级 > 3 选项，保留下拉框）。

**Independent Test**: 选择不同等级下拉选项并搜索，列表仅展示对应等级会员，分页正确，分页链接保持 level 参数。

- [X] T143 [P] [US-F2] `MemberListFilters` 新增 `level` 字段 in `app/services/member_service.py`
  模块: `US-F2 / 会员等级筛选后端`
  输入依赖: 无
  涉及文件或模块: `app/services/member_service.py`
  目标: 在 `MemberListFilters` dataclass 追加 `level: str | None = None`；在 `_parse_list_filters` 中从 `payload.get("level")` 读取并 strip，空值时设为 `None`，非空时校验是否在 `MemberLevelService.rule_keys()` 中，否则 raise `ValidationError("会员等级不正确。")`。
  验收标准: `MemberListResult.filters` 包含 `level` 字段；`MemberService.list_members` 调用 repository 时传入 `level=filters.level`。

- [X] T144 [P] [US-F2] `MemberRepository.list_filtered` 新增 `level` 参数 in `app/repositories/member_repository.py`
  模块: `US-F2 / 会员等级筛选仓库`
  输入依赖: `T143`
  涉及文件或模块: `app/repositories/member_repository.py`
  目标: 方法签名新增 `level: str | None = None`；若 `level is not None`，追加 `conditions.append(Member.member_level == level)`。
  验收标准: 传入 `level="gold"` 时仅返回 `member_level == "gold"` 的会员；不传 level 时行为不变。

- [X] T145 [US-F2] 会员列表模板新增等级下拉框并传入等级规则 in `app/templates/members/list.html` + `app/blueprints/members/routes.py`
  模块: `US-F2 / 会员等级筛选前端 + 路由`
  输入依赖: `T143`, `T144`
  涉及文件或模块: `app/templates/members/list.html`, `app/blueprints/members/routes.py`
  目标: 路由 `list_members()` 传入 `member_level_rules=MemberLevelService.rules()` 和 `level=filters.level`；模板在搜索表单中新增 `<select class="form-select" name="level">`，`<option value="">全部等级</option>` + 遍历 `member_level_rules` 生成 option；选中态通过 `{% if filters.level == rule.level %}selected{% endif %}` 控制；分页链接追加 `level=filters.level`。
  验收标准: 页面展示等级下拉框并默认选中"全部等级"；选择等级后搜索仅展示匹配会员；分页切换保持等级筛选；export URL 不受影响（会员无导出功能）。

---

### Phase 16-3: US-F3 — 新增商品状态三态按钮组 (Priority: P2)

**Goal**: 商品与批次列表新增商品状态三态按钮组（全部/启用/停用），只筛选商品主状态，不影响商品与批次的一对多展示结构。

**Independent Test**: 点击不同状态按钮，仅展示对应状态的商品卡片及各自批次，分页正确。

- [X] T146 [P] [US-F3] `ProductListFilters` 新增状态字段 in `app/services/product_service.py`
  模块: `US-F3 / 商品状态筛选后端`
  输入依赖: 无
  涉及文件或模块: `app/services/product_service.py`
  目标: 在 `ProductListFilters` dataclass 追加 `status_key: str = "all"` 和 `product_status: int | None = None`；在 `_parse_list_filters` 中从 `payload.get("status")` 读取，`"all"` → `None`、`"active"` → `ProductStatus.ACTIVE`、`"inactive"` → `ProductStatus.INACTIVE`，未知值 raise `ValidationError("商品状态筛选条件不正确。")`。
  验收标准: `ProductListResult.filters` 包含 `status_key` 字段供模板使用；`ProductService.list_products` 调用 repository 时传入 `product_status=filters.product_status`。

- [X] T147 [P] [US-F3] `ProductRepository.list_filtered` 新增 `product_status` 参数 in `app/repositories/product_repository.py`
  模块: `US-F3 / 商品状态筛选仓库`
  输入依赖: `T146`
  涉及文件或模块: `app/repositories/product_repository.py`
  目标: 方法签名新增 `product_status: int | None = None`；若 `product_status is not None`，追加 `conditions.append(Product.product_status == product_status)`。
  验收标准: 传入 `product_status=ProductStatus.ACTIVE` 时仅返回启用商品；不传时行为不变。

- [X] T148 [US-F3] 商品与批次列表模板新增状态三态按钮组 in `app/templates/products/list.html`
  模块: `US-F3 / 商品状态筛选前端`
  输入依赖: `T146`
  涉及文件或模块: `app/templates/products/list.html`
  目标: 在搜索表单中新增三个 `<button type="submit" name="status">` 按钮（全部: btn-primary, 启用: btn-success, 停用: btn-secondary），激活态实色非激活态 outline，参照 `staff/list.html:42-53`；保留 `<input type="hidden" name="page" value="1">`；分页链接追加 `status=filters.status_key`。
  验收标准: 点击状态按钮仅展示对应 product card 及其嵌套 batch table；不影响"编辑商品/新增批次/编辑批次"入口。

---

### Phase 16-4: US-F4 — 供应商 switch 改为三态按钮组并兼容旧参数 (Priority: P3)

**Goal**: 将供应商管理页面的 switch 替换为三态按钮组，后端兼容旧 `active_only` 参数。

**Independent Test**: `status=enabled` 仅展示启用供应商；`status=disabled` 仅展示停用；旧 `active_only=1` 等价于 `status=enabled`。

- [X] T149 [P] [US-F4] `SupplierListFilters` 新增 `status` 字段并保留 `active_only` in `app/services/supplier_service.py`
  模块: `US-F4 / 供应商状态筛选 Filter`
  输入依赖: 无
  涉及文件或模块: `app/services/supplier_service.py`
  目标: 在 `SupplierListFilters` 新增 `status: str = "all"`；`_parse_list_filters` 中优先读 `status`，若 `status == "all"` 且旧参数 `active_only` 通过 `_parse_bool` 为真，则 `status = "enabled"`；允许值 `"all"/"enabled"/"disabled"`，否则 raise `ValidationError`。
  验收标准: 新参数 `status=enabled` 和旧参数 `active_only=1` 都返回 `status="enabled"` 的 filters；不传参数默认为 `"all"`。

- [X] T150 [P] [US-F4] `SupplierRepository.list_filtered` 改为接受 `status` 参数 in `app/repositories/supplier_repository.py`
  模块: `US-F4 / 供应商状态筛选 Repository`
  输入依赖: `T149`
  涉及文件或模块: `app/repositories/supplier_repository.py`
  目标: 将 `active_only: bool` 参数替换为 `status: str = "all"`；条件改为 `status == "enabled"` → `BusinessStatus.ACTIVE`，`status == "disabled"` → `BusinessStatus.DISABLED`；`SupplierService.list_suppliers` 调用处改为传入 `status=filters.status`。
  验收标准: `status="enabled"` 时只查询启用供应商；`status="disabled"` 时只查询停用供应商；`status="all"` 时无状态过滤。

- [X] T151 [US-F4] 供应商模板 switch 改为三态按钮组并迁移分页参数 in `app/templates/suppliers/list.html`
  模块: `US-F4 / 供应商筛选前端`
  输入依赖: `T149`
  涉及文件或模块: `app/templates/suppliers/list.html`
  目标: 移除 `<label class="supplier-toolbar__switch">` 及 switch 控件（`suppliers/list.html:135-150`）；替换为三个 `<button type="submit" name="status">` 按钮（全部: btn-primary, 启用: btn-success, 停用: btn-secondary），参照 `staff/list.html:42-53`；保留 `<input type="hidden" name="page" value="1">`；移除 `extra_scripts` 中的 switch change 监听 JS（`suppliers/list.html:239-260`）；分页链接将 `active_only=1 if filters.active_only else none` 替换为 `status=filters.status if filters.status != 'all' else none`。
  验收标准: 点击按钮正确筛选；分页保持 status 参数；不再出现 switch 控件或相关 JS 错误。本任务仅修改供应商列表页 `suppliers/list.html` 的查询筛选控件，不涉及供应商新增/编辑表单 `suppliers/form.html`；FR-051 中表单页使用 switch 表达启用/停用的要求保持不变。

---

### Phase 16-5: 验收

- [X] T152 逐页验收清单
  模块: `验收`
  输入依赖: `T140`-`T151`
  涉及文件或模块: 全部上述模板、服务、仓库文件
  目标: 启动应用，依次访问 `/staff`（对照参考）、`/promotions`、`/shelf`、`/reports/inventory`、`/members`、`/products`、`/suppliers`、`/sales`（对照多枚举下拉框保持正确）。
  验收标准: 每个页面的筛选控件类型符合规则；筛选结果正确；分页跳回第1页；URL 参数正确；库存报表导出 Excel 保持正确状态筛选；销售订单下拉框保持不变。

---

### Phase 16 Dependencies & 后续可选优化

**Phase 内依赖**:
- T140/T141/T142 互不依赖，三个不同模板文件，可完全并行
- T143 → T144 → T145 链式依赖（Filter → Repository → 模板+路由）
- T146 → T147 → T148 链式依赖（Filter → Repository → 模板）
- T149 → T150 → T151 链式依赖（Filter → Repository → 模板）
- T143/T146/T149 三个 Filter 改动互不依赖，可并行启动
- US-F1 / US-F2 / US-F3 / US-F4 四个 User Story 互不依赖

**MVP 范围**: 仅 Phase 16-1 (T140-T142)，3 个模板文件，零后端改动，最快交付。

**后续可选优化（本轮不实施）**:
1. 公共三态按钮组 CSS：当前 `staff/list.html` 的 `staff-status-filters` 样式接近通用写法，未来可抽取到共享 CSS 类
2. 统一查询栏布局：当前供应商/会员/商品用自定义 `*-toolbar` grid，其余用 Bootstrap `row g-3`，后续可统一
3. 统一表格样式：当前混用 `table-hover` 和 `table-striped`
4. 统一分页组件：当前有 grid 分页和 btn-group 分页两种方案
5. 统一搜索框尺寸：供应商/会员用 `form-control-lg`，其他用默认尺寸

---

## Phase 17: 促销策略字段语义与百分比输入一致性修正

**Purpose**: 促销策略表单、后端校验、保存逻辑、编辑回显、详情展示、列表展示之间存在字段语义不一致。当前表现为：(1) 买赠类型仍受 ThresholdAmount ≤ 0 校验拦截；(2) 买赠未强制 ProductID 必填；(3) 满减未强制 ThresholdAmount 必填；(4) 折扣类型 DiscountValue 页面前端输入小数比例、后端存小数比例、详情页裸值展示，用户易混淆百分数与小数；(5) 门槛金额校验未按 discount_type 区分 BOGO 允许 0 的场景。本 Phase 按 SQL 种子数据 `ACC-PROMO-BREAD-BOGO`（DiscountValue=NULL, ThresholdAmount=0.00, ProductID≠NULL）和 `ACC-PROMO-BRONZE-97-OFF`（DiscountValue=0.03 表示优惠 3%）的既定语义，统一全链路。

**Status**: 待执行。本阶段只登记任务，不直接修改业务代码。

**Constraints**:
- 不修改 `sql/` 目录，不做 DDL 变更。
- 数据库 DiscountValue 列继续保存小数减免比例（0.03 = 优惠 3%，0.35 = 优惠 35%）。
- 引擎 `_compute_discount` 的对 `discount` 类型的乘法语义（`base_amount * discount_value`）保持不变。
- 种子数据 `ACC-PROMO-BREAD-BOGO` 和 `ACC-PROMO-BRONZE-97-OFF` 的语义作为验收参考，不做迁移。

---

### Phase 17-1: 后端校验与归一化 (Priority: P1)

**Goal**: 按 discount_type 重构 `_validate` 和 `_apply_payload` 中的字段约束，使 BOGO、REDUCTION、DISCOUNT 三类策略的 DiscountValue / ThresholdAmount / ProductID 规则与需求对齐。

**Independent Test**: 通过单元测试调用 `PromotionAdminService.create_strategy()` 和 `update_strategy()`，验证合法 payload 通过、非法 payload 抛出预期 ValidationError。

- [X] T153 [P] [US4] BOGO 校验与归一化 in `app/services/promotion_admin_service.py`
  模块: `US4 / Promotion Backend`
  输入依赖: 无（当前校验代码为本任务入口）
  涉及文件或模块: `app/services/promotion_admin_service.py`
  目标:
  1. `_validate`：将第 233 行 `threshold_amount <= 0` 校验限定为仅对 `discount` 和 `reduction` 触发，BOGO 允许 `threshold_amount = 0`。
  2. `_validate`：新增 BOGO 类型下 `product_id is None` 时抛出 `ValidationError("买赠促销必须指定商品。")`。**该校验必须独立于第 206-211 行的通用"至少指定商品、会员等级或整单门槛中的一种"检查。** 原因：步骤 4 将 BOGO 的 `threshold_amount` 归一化为 0（≠None），通用检查会被绕过——BOGO + PID=None 会因为 `threshold_amount=0` 而通过旧检查，因此必须由 BOGO 专属校验拦截。
  3. `_validate`：BOGO 的 `discount_value` 已在 `T153 之前` 从必须填写校验中移除——确认该逻辑未被覆盖。
  4. `_apply_payload`：在处理 `threshold_amount` 字段后、调用 `_validate` 前，若 `discount_type == "bogo"` 且 `threshold_amount is None`，则 `strategy.threshold_amount = Decimal("0")`。
  5. `_apply_payload`：若 `discount_type == "bogo"`，将 `strategy.discount_value = None`（已由前端 disabled 字段不提交自然为 None，本条为兜底）。
  验收标准:
  - BOGO 创建时 `threshold_amount` 留空或为 `""` → 入库为 `0.00`，不触发"门槛金额必须大于 0"。
  - BOGO 创建时 `product_id` 为空 → 抛出 `ValidationError("买赠促销必须指定商品。")`。
  - BOGO 创建时 `discount_value` 无论提交什么值 → 入库为 `NULL`，不触发"优惠值必须大于 0"。
  - 编辑 BOGO 策略时同样适用上述规则。
  - 种子数据 `ACC-PROMO-BREAD-BOGO` 的字段模式（DiscountValue=NULL, ThresholdAmount=0.00, ProductID≠NULL）可通过校验。

- [X] T154 [P] [US4] REDUCTION 校验强化 in `app/services/promotion_admin_service.py`
  模块: `US4 / Promotion Backend`
  输入依赖: `T153`（同一文件，但校验逻辑按类型分支独立，可并行规划）
  涉及文件或模块: `app/services/promotion_admin_service.py`
  目标:
  1. `_validate`：新增 `discount_type == "reduction"` 且 `threshold_amount is None` 时抛出 `ValidationError("满减促销必须填写门槛金额。")`。
  2. `_validate`：`discount_type == "reduction"` 且 `threshold_amount is not None and threshold_amount <= 0` 时抛出 `ValidationError("门槛金额必须大于 0。")`（替换当前通用的第 233 行，因为 BOGO 已在 T153 豁免）。
  3. 确认当前第 216-220 行要求 `discount_value` 必须填写、第 227-232 行要求 `discount_value > 0` 对 reduction 依然生效。
  验收标准:
  - REDUCTION 创建时 `threshold_amount` 为空 → 抛出 `ValidationError("满减促销必须填写门槛金额。")`。
  - REDUCTION 创建时 `threshold_amount = "0"` → 抛出 `ValidationError("门槛金额必须大于 0。")`。
  - REDUCTION 创建时 `threshold_amount = "100"` 且 `discount_value = ""` → 抛出"当前优惠类型必须填写优惠值"。
  - 种子数据 `ACC-PROMO-ORDER-10`（DiscountValue=10.00, ThresholdAmount=100.00）可通过校验。

- [X] T155 [P] [US4] DISCOUNT 适用范围校验 in `app/services/promotion_admin_service.py`
  模块: `US4 / Promotion Backend`
  输入依赖: `T153`, `T154`（同文件，但校验分支独立）
  涉及文件或模块: `app/services/promotion_admin_service.py`
  目标:
  1. `_validate`：保留第 206-211 行"至少指定商品、会员等级或整单门槛中的一种"。
  2. `_validate`：新增 `discount_type == "discount"` 且 `product_id is None` 且 `member_level_req is None` 且 `threshold_amount in (None, Decimal("0"))` 时抛出 `ValidationError("普通全场折扣必须填写门槛金额。")`。
  3. `_validate`：确保 `discount_type == "discount"` 且 (`product_id is not None` 或 `member_level_req is not None`) 时，不要求 `threshold_amount`。
  4. 保留第 221-226 行 `discount_value` 必须在 `(0, 1]` 区间的校验（在 T156 百分数转换后，该区间针对已转换的存储值）。
  验收标准:
  - DISCOUNT + `product_id = "ACC-PRD-MILK"` + `threshold_amount` 为空 → 创建成功（单品折扣）。
  - DISCOUNT + `member_level_req = "bronze"` + `threshold_amount` 为空 → 创建成功（会员折扣）。
  - DISCOUNT + `product_id` 为空 + `member_level_req` 为空 + `threshold_amount` 为空 → 抛出"普通全场折扣必须填写门槛金额"。
  - DISCOUNT + `product_id` 为空 + `member_level_req` 为空 + `threshold_amount = "100"` → 创建成功（全场折扣有门槛）。
  - 种子数据 `ACC-PROMO-BRONZE-97-OFF`（DiscountValue=0.03, ThresholdAmount=NULL, MemberLevelReq=bronze, ProductID=NULL）可通过校验。

---

### Phase 17-2: 折扣百分数输入语义转换 (Priority: P1)

**Goal**: 页面输入从"小数减免比例"切换为"1-100 的优惠百分数"，后端负责 `/100` 转换入库，编辑回显时 `×100` 展示。杜绝用户输入 `0.35` 被歧义处理。

**Independent Test**: 构造 `discount` 类型 payload，`discount_value = "35"` → 入库 `0.35`；`discount_value = "3"` → 入库 `0.03`。编辑回显时 `strategy.discount_value = 0.03` → 表单显示 `3`。

- [X] T156 [US4] 后端百分数转换 in `app/services/promotion_admin_service.py`
  模块: `US4 / Discount Percentage Conversion`
  输入依赖: `T155`（同文件，依赖 T155 的 DISCOUNT 适用范围校验已就位）
  涉及文件或模块: `app/services/promotion_admin_service.py`
  目标:
  1. 在 `_apply_payload` 的 `discount_value` 赋值逻辑之后、`_validate` 之前，新增仅对 `discount` 类型的百分数转换：
     - 若 `strategy.discount_value is not None`：
       - 若 `0 < discount_value < 1`：抛出 `ValidationError("请输入1-100的优惠百分比，而非小数。")`。
       - 若 `1 <= discount_value <= 100`：`strategy.discount_value = strategy.discount_value / Decimal("100")`。
       - 若 `discount_value > 100`：抛出 `ValidationError("折扣百分比必须在1-100之间。")`。
       - 若 `discount_value <= 0`：保留后续 `_validate` 第 216-220 行统一拦截（值 ≤ 0 会在校验层报"当前优惠类型必须填写优惠值"）。
     - 仅对 `discount` 类型执行此转换；`reduction` 和 `bogo` 不触发。
  2. 更新 `_validate` 第 221-226 行的错误消息为中文提示，但逻辑不变（因为转换后的值已在 0-1 之间）。
  验收标准:
  - `discount_type = "discount"`, `discount_value = "35"` → 入库 `0.35`，`_compute_discount` 对 100 元商品减免 35 元，实付 65 元。
  - `discount_type = "discount"`, `discount_value = "3"` → 入库 `0.03`，减免 3 元，实付 97 元（对齐 ACC-PROMO-BRONZE-97-OFF 语义）。
  - `discount_type = "discount"`, `discount_value = "0.35"` → 抛出 `ValidationError("请输入1-100的优惠百分比，而非小数。")`。
  - `discount_type = "discount"`, `discount_value = "0.03"` → 抛出"请输入1-100的优惠百分比，而非小数"。
  - `discount_type = "discount"`, `discount_value = "101"` → 抛出"折扣百分比必须在1-100之间"。
  - `discount_type = "discount"`, `discount_value = "0"` → 抛出"当前优惠类型必须填写优惠值"。
  - `discount_type = "reduction"`, `discount_value = "35"` → 不触发百分数转换，存入 `35.00`（元）。
  - 已存在的数据库记录（`DiscountValue=0.03` 等）不受影响——它们不会被回灌到 `_apply_payload`。

- [X] T157 [US4] 前端百分数输入 in `app/templates/promotions/form.html`
  模块: `US4 / Discount Percentage Input UI`
  输入依赖: `T156`（百分数转换后端就位后，前端提交的 1-100 值才可被正确入库）
  涉及文件或模块: `app/templates/promotions/form.html`
  目标:
  1. 扩展现有 `updateDiscountValueField()` JS 函数：
     - 当 `discount_type == "discount"`：设置 `discountValue.min = 1`, `discountValue.max = 100`, `discountValue.step = 1`；单位文字设为 `%`。**编辑回显与页面初始化时：数据库中的 `discount_value` 一律按小数减免比例处理，直接 `×100` 取整后填入输入框。不得使用 `value < 1` 作为是否转换的判断条件。** 特别要求：`discount_value=1.00`（100% 折扣）必须回显为 `100`，而不是 `1`；用户不改值直接提交后数据库仍保持 `1.00`，不得静默变成 `0.01`。
     - 当 `discount_type == "reduction"`：设置 `discountValue.min = 0`, `discountValue.step = 0.01`, 移除 max 限制；单位文字设为 `￥`。
     - 当 `discount_type == "bogo"`：保持 disable + 清空（已实现）。
     - **类型切换时**：切换 DiscountType 时应当清空 DiscountValue 并设置一个合理的默认值（discount 默认 10，reduction 默认空），避免金额/百分比数值静默互转。如果不清空，至少要在切换时通过 `#discount_value_hint` 给出醒目的单位变化提示。
  2. 编辑回显处理：页面初始加载时调用 `updateDiscountValueField()`（已实现）。对 discount 类型，从 `{{ discount_value_value }}` 读取数据库小数（如 `0.03`），乘以 100 显示为 `3`。**实现方式**：在页面 HTML 中使用 `data-db-discount-value="{{ discount_value_value }}"` 属性传递原始 DB 值，JS 读取该属性判断是编辑还是新增场景，编辑时直接 `Decimal(attr) × 100` 取整，不依赖 input 的当前 value 做启发式判断。
  3. 新增 `<div class="form-text" id="discount_value_hint">`，当 discount 类型时显示"输入 1-100 的优惠百分数，如 3 表示优惠 3%"；reduction 时显示"输入减免金额（元）"。
  验收标准:
  - 新增折扣策略，选择"折扣"类型，输入框 min=1, max=100, step=1，单位显示 `%`。
  - 输入 `3` 提交 → 入库 `0.03`，详情页配合 T160 展示"优惠 3%"。
  - 编辑 `ACC-PROMO-BRONZE-97-OFF`（DiscountValue=0.03）：表单优惠值回显为 `3`。
  - 编辑 `ACC-PROMO-MILK-90`（DiscountValue=0.10）：表单优惠值回显为 `10`。
  - 从"折扣"切换为"满减"：优惠值应清空（`""`），单位变为 `￥`，提示用户重新输入金额，而非静默将 `35` 转成 `0.35`。
  - 从"满减"切换为"折扣"：优惠值应清空并默认填入 `10`，单位变为 `%`，提示用户输入 1-100 的百分数。
  - 满减类型输入 `0.35` 不会被百分数转换拦截（因为满减不触发转换），按金额处理。

---

### Phase 17-3: 前端表单字段联动 (Priority: P2)

**Goal**: BOGO 类型下禁用无关字段，REDUCTION 类型下给出必要字段提示，避免用户误操作。

**Independent Test**: 在促销表单页切换优惠类型，确认各字段的启用/禁用状态、占位文字、提示文字同时正确变化。

- [X] T158 [P] [US4] BOGO 类型门槛金额控件联动 in `app/templates/promotions/form.html`
  模块: `US4 / BOGO Form Linkage`
  输入依赖: `T153`, `T157`
  涉及文件或模块: `app/templates/promotions/form.html`
  目标:
  1. 扩展 JS 的 `updateDiscountValueField` 或新建 `updateThresholdAmountField` 函数：当 `discount_type == "bogo"` 时，将 `threshold_amount` 输入框设为 `value="0"`, `disabled`, 添加 `system-readonly-field` 样式。
  2. 在 `threshold_amount` 输入框后追加 `<div class="form-text" id="threshold_amount_hint">`：BOGO 时显示"买赠无需门槛金额"；REDUCTION 时显示"必填，整单满减的门槛金额"。
  3. 页面加载时执行一次联动。
  验收标准:
  - 选择买赠类型：门槛金额显示为 0，灰显不可编辑，提示"买赠无需门槛金额"。
  - 选择满减类型：门槛金额可编辑，提示"必填，整单满减的门槛金额"。
  - 选择折扣类型且未选商品、未选会员等级：门槛金额可编辑，提示可为空或显示适当的引导文字。
  - 编辑已有 BOGO 策略（如 ACC-PROMO-BREAD-BOGO）时，门槛金额灰显为 0。
  - BOGO 提交时即使前端 disabled 不发送该字段，后端 T153 的归一化兜底仍然确保入库 0。

- [X] T159 [P] [US4] ProductID 对 BOGO 必填的前端提示 in `app/templates/promotions/form.html`
  模块: `US4 / BOGO Product Required UI`
  输入依赖: `T153`
  涉及文件或模块: `app/templates/promotions/form.html`
  目标:
  1. 在 `product_id` 选择框后追加提示区域。JS 中联动：当 `discount_type == "bogo"` 时，`product_id` 的 `<select>` 移除 `<option value="">` 或将其置灰，并显示"买赠必须指定商品"的红色提示文字；当类型切换为非 BOGO 时恢复"所有符合条件的商品"选项。
  2. **前端仅为辅助提示，后端 T153 的独立校验是最终保障。** `<option disabled>` 在不同浏览器上行为不一致（部分浏览器仍允许提交 disabled 选项），因此不能依赖前端阻止空 ProductID 提交；表单提交后由 T153 的专属校验拦截并返回明确错误消息。
  验收标准:
  - 选择买赠类型：商品下拉框默认选项"所有符合条件的商品"变为 disabled，提示"买赠必须指定商品"。
  - 选择非买赠类型：恢复可选"所有符合条件的商品"。

---

### Phase 17-4: 展示层修正 (Priority: P2)

**Goal**: 详情页和列表页的 DiscountValue 展示按类型格式化，不再裸值输出。

**Independent Test**: 访问促销详情页和列表页，确认各类型展示文案直观正确。

- [X] T160 [P] [US4] 详情页优惠值格式化 in `app/templates/promotions/detail.html`
  模块: `US4 / Promotion Detail Display`
  输入依赖: 无（纯模板变更，不依赖其他 T）
  涉及文件或模块: `app/templates/promotions/detail.html`
  目标:
  1. 第 39 行"优惠值"展示：按 `discount_type` 分支格式化：
     - `discount`：`优惠 {{ (strategy.discount_value * 100) | round | int }}%`（如 0.03 → "优惠 3%"）。
     - `reduction`：`减免 ￥{{ strategy.discount_value }}`。
     - `bogo`：`买一送一`（不展示裸 discount_value）。
  2. 第 41 行"整单门槛"展示：按 `discount_type` 分支：
     - `bogo` 且 `threshold_amount == 0`：显示"无"。
     - 其他：保持当前逻辑（有值显示值，None 显示 "-"）。
  验收标准:
  - `ACC-PROMO-BRONZE-97-OFF`（discount, DV=0.03, TA=NULL）：详情页优惠值显示"优惠 3%"，整单门槛显示"-"。
  - `ACC-PROMO-ORDER-10`（reduction, DV=10.00, TA=100.00）：详情页优惠值显示"减免 ￥10.00"，整单门槛显示"100.00"。
  - `ACC-PROMO-BREAD-BOGO`（bogo, DV=NULL, TA=0.00）：详情页优惠值显示"买一送一"，整单门槛显示"无"。

- [X] T161 [US4] 列表页新增优惠力度列 in `app/templates/promotions/list.html`
  模块: `US4 / Promotion List Display`
  输入依赖: `T160`（格式化逻辑可参照 T160）
  涉及文件或模块: `app/templates/promotions/list.html`
  目标:
  1. 在列表 `<table>` 的 `<thead>` 和 `<tbody>` 中新增"优惠力度"列，放置在"优惠类型"列之后。
  2. 格式化规则同 T160：discount → "X%"（DV×100 取整），reduction → "￥X"，bogo → "买一送一"。
  验收标准:
  - 列表页每行展示直观的优惠力度，不再需要点进详情页才能看到折扣幅度。
  - `ACC-PROMO-MILK-90`：优惠力度列显示"10%"。
  - `ACC-PROMO-ORDER-10`：优惠力度列显示"￥10.00"。
  - `ACC-PROMO-BREAD-BOGO`：优惠力度列显示"买一送一"。

---

### Phase 17-5: 测试任务 (Priority: P1)

**Goal**: 为本 Phase 的 BOGO 归一化、REDUCTION 强制门槛、DISCOUNT 适用范围、百分数转换、编辑回显等关键路径补齐最小测试。

**Independent Test**: `pytest tests/unit/test_promotion_engine.py tests/contract/test_promotion_pages_contract.py -v` 全部新增和已有测试通过。

- [X] T162 [P] [US4] BOGO 与 REDUCTION 后端单元测试 in `tests/unit/test_promotion_engine.py`
  模块: `US4 / Backend Unit Tests`
  输入依赖: `T153`, `T154`
  涉及文件或模块: `tests/unit/test_promotion_engine.py`
  目标:
  1. `test_bogo_threshold_amount_null_normalized_to_zero`：构造 BOGO payload（`product_id` 有效），`threshold_amount` 留空，断言 `create_strategy` 成功后 `threshold_amount == 0`。
  2. `test_bogo_threshold_amount_zero_accepted`：构造 BOGO payload，`threshold_amount = "0"`，断言创建成功。
  3. `test_bogo_rejects_missing_product_id`：构造 BOGO payload，`product_id` 为空，断言 `pytest.raises(ValidationError)` 且消息含"必须指定商品"。
  4. `test_reduction_rejects_missing_threshold_amount`：构造 REDUCTION payload，`threshold_amount` 为空，断言抛 `ValidationError` 且消息含"必须填写门槛金额"。
  5. `test_reduction_rejects_zero_threshold_amount`：构造 REDUCTION payload，`threshold_amount = "0"`，断言抛 `ValidationError` 且消息含"门槛金额必须大于 0"。
  验收标准: 5 个新测试全部通过，不与已有测试冲突。

- [X] T163 [P] [US4] DISCOUNT 适用范围与百分数转换单元测试 in `tests/unit/test_promotion_engine.py`
  模块: `US4 / Backend Unit Tests`
  输入依赖: `T155`, `T156`
  涉及文件或模块: `tests/unit/test_promotion_engine.py`
  目标:
  1. `test_discount_full_field_requires_threshold`：DISCOUNT + `product_id = None` + `member_level_req = None` + `threshold_amount = None` → 抛 `ValidationError`。
  2. `test_discount_member_level_exempts_threshold`：DISCOUNT + `member_level_req = "bronze"` + `threshold_amount = None` → 创建成功（对齐 ACC-PROMO-BRONZE-97-OFF）。
  3. `test_discount_product_exempts_threshold`：DISCOUNT + `product_id = "PRD-1"` + `threshold_amount = None` → 创建成功。
  4. `test_discount_value_35_stored_as_0_35`：DISCOUNT + `discount_value = "35"` → 创建成功，`strategy.discount_value == Decimal("0.35")`。
  5. `test_discount_value_3_stored_as_0_03`：DISCOUNT + `discount_value = "3"` → 创建成功，`strategy.discount_value == Decimal("0.03")`。
  6. `test_discount_value_0_35_rejected`：DISCOUNT + `discount_value = "0.35"` → 抛 `ValidationError` 且消息含"1-100"。
  7. `test_discount_value_101_rejected`：DISCOUNT + `discount_value = "101"` → 抛 `ValidationError` 且消息含"1-100"。
  8. `test_discount_engine_0_03_means_3_percent_off`：构造 discount 策略 `discount_value = "0.03"`（直接设 model 值，绕过后端百分数转换），调用 `_compute_discount(base_amount=100, quantity=1)` → 返回 `3.00`（优惠 3 元）。
  验收标准: 8 个新测试全部通过，不与已有测试冲突。

- [X] T164 [P] [US4] 促销表单百分数回显与切换契约测试 in `tests/contract/test_promotion_pages_contract.py`
  模块: `US4 / Page Contract Tests`
  输入依赖: `T157`, `T158`
  涉及文件或模块: `tests/contract/test_promotion_pages_contract.py`
  目标:
  1. `test_discount_form_echo_multiplies_by_100`：创建 discount 策略（DV=0.03），GET 编辑页，断言 `#discount_value` 的 `value` 为 `"3"`。
  2. `test_discount_form_percent_unit_shown`：GET 新增页，切换为 discount 类型，断言 `#discount_value_unit` 文本为 `%`，`#discount_value` min 为 `1`, max 为 `100`。
  3. `test_bogo_form_threshold_disabled`：GET 新增页，切换为 bogo 类型，断言 `#threshold_amount` disabled 且 value 为 `"0"`。
  4. `test_reduction_submit_without_threshold_fails`：POST 创建 reduction 策略但不带 `threshold_amount`，断言响应含"必须填写门槛金额"。
  5. `test_discount_submit_value_35_creates_strategy`：POST 创建 discount 策略 `discount_value = "35"`, `product_id = "PRD-1"`，跟随重定向到详情页，断言页面含"优惠 35%"。
  验收标准: 5 个新契约测试全部通过。

---

### Phase 17-6: 验收 (Priority: P1)

- [X] T165 促销策略全量测试回归
  模块: `验收`
  输入依赖: `T153`-`T164`
  涉及文件或模块: 全部上述文件
  目标: 运行 `pytest tests/unit/test_promotion_engine.py tests/contract/test_promotion_pages_contract.py -v`，确认所有测试（既有 + 新增）通过，无回归。
  验收标准:
  - 所有单元测试和契约测试通过。
  - 若存在与本 Phase 无关的预存失败，在本任务条目中记录失败测试名称及原因，不混入本 Phase 完成标准。
  - 人工启动应用，手动验证：创建买赠策略 → 门槛金额灰显为 0；创建满减策略 → 不填门槛金额时报错；创建折扣策略 → 输入 5，详情页显示"优惠 5%"；编辑 ACC-PROMO-BRONZE-97-OFF → 优惠值回显为 3。

---

### Phase 17 Dependencies & Execution Notes

**Phase 内依赖**:
- T153 / T154 / T155 均修改同一文件 `promotion_admin_service.py`，但校验分支按 `discount_type` 互不重叠，可串行在同一 PR 中完成。
- T156 依赖 T155（需先有 DISCOUNT 适用范围校验，百分数转换放在 `_apply_payload` 中紧随其后）。
- T157 依赖 T156（前端改为发送 1-100 百分数，后端必须已就位转换逻辑）。
- T158 依赖 T153 + T157（BOGO 归一化就位，前端 JS 框架已扩展）。
- T159 依赖 T153（后端 BOGO ProductID 校验）。可与 T158 并行。
- T160 / T161 不依赖其他 T，可随时并行。
- T162 依赖 T153 + T154（后端校验代码已改）。
- T163 依赖 T155 + T156（DISCOUNT 校验+转换已改）。
- T164 依赖 T157 + T158（前端联动已实现）。
- T165 必须在所有 T153-T164 完成后执行。

**建议执行顺序**:
1. T153 + T154 + T155（后端校验重构，同文件，一个 PR）
2. T156（百分数转换，依赖步骤 1）
3. T157 + T158 + T159（前端联动，依赖步骤 2 的后端就位）
4. T160 + T161（展示层，可与步骤 3 并行）
5. T162 + T163 + T164（测试，可与步骤 3-4 交叉或紧随其后）
6. T165（全量回归）

**与种子数据的关系**:
- `ACC-PROMO-BREAD-BOGO`：DiscountValue=NULL, ThresholdAmount=0.00, ProductID=ACC-PRD-BREAD。T153 的归一化规则对齐此语义。
- `ACC-PROMO-BRONZE-97-OFF`：DiscountValue=0.03 表示优惠 3%。T156 的转换规则对齐此语义——用户输入 3 → 入库 0.03 → 引擎 `100 * 0.03 = 3` 元减免。
- `ACC-PROMO-ORDER-10`：DiscountValue=10.00, ThresholdAmount=100.00。T154 校验对齐此语义。
- 种子数据不做迁移，本 Phase 不修改 `sql/`。

---

## Phase 18: POS 购物车促销预览修复

**Purpose**: 真实浏览器验证发现，收银台购物车页在绑定会员并加入可触发促销的商品后，仍只显示原价“预计金额”，提交前没有优惠金额、应付金额或命中促销明细；但提交结账后后端小票能正确命中会员折扣和整单满减。本 Phase 补齐提交前只读促销预览，并明确空购物车会员绑定边界。

**Status**: 待执行。本阶段只登记任务，不直接修改业务代码。

**Constraints**:
- 不修改 `sql/` schema，不新增购物车持久化表。
- 预览接口必须复用后端促销规则，不在 `app/static/js/pos.js` 重写促销算法。
- 预览接口必须无副作用：不得创建 `Orders`、`OrderDetails`、`PromotionRelations`，不得扣减 `ProductBatches.ShelfStock`，不得增加 `Members.Points`，不得写入结账类 `SystemLogs`。
- 预览接口必须通过服务端 RBAC，仅管理员和收银员可调用。
- `sessionStorage` 草稿仍只保存购物车行，不得保存会员绑定状态或预览结果。

### Phase 18-1: 后端只读预览能力 (Priority: P1)

**Goal**: 提供与结账一致但不落库的购物车金额与促销预览，避免前端计算规则漂移。

**Independent Test**: 使用 Flask test client 登录收银员或管理员，构造会员、批次和促销后调用 `/api/pos/preview`，确认返回的总额、优惠、应付和命中促销与 `/api/pos/checkout` 一致，同时数据库订单数、库存和会员积分不变化。

- [X] T166 [US1] Add POS preview endpoint contract tests in `tests/contract/test_pos_contract.py`
  模块: `US1 / POS Preview Contract`
  输入依赖: `T025`, `T028`, `T031`, `FR-008A`
  涉及文件或模块: `tests/contract/test_pos_contract.py`
  目标:
  1. 新增 `test_pos_preview_applies_promotions_without_side_effects`：seed 收银员、商品、可售批次、gold 会员、商品级折扣和整单满减；POST `/api/pos/preview`，payload 使用 `member_id` 和两条同批次或聚合后数量，断言 `totals.totalAmount`、`totals.discountAmount`、`totals.actualAmount`、`appliedPromotions` 与现有结账规则一致。
  2. 在同一测试中断言调用预览后 `Order` 数量不增加、目标 `ProductBatch.shelf_stock` 不变、目标 `Member.points` 不变、`PromotionRelation` 不新增、无 `checkout.complete` 日志新增。
  3. 新增非法数量和超库存预览断言：`quantity="1.500"` 返回 400，超过 `ShelfStock` 返回 409，错误消息与结账校验口径一致。
  4. 新增未授权/角色断言：未登录访问 `/api/pos/preview` 被重定向或拒绝；仓储员访问返回 403。
  验收标准: 新测试在实现前失败，失败原因是 `/api/pos/preview` 不存在或未返回预期字段；实现后通过。

- [X] T167 [US1] Extract side-effect-free checkout preview flow in `app/services/checkout_service.py`
  模块: `US1 / Checkout Preview Service`
  输入依赖: `T166`
  涉及文件或模块: `app/services/checkout_service.py`
  目标:
  1. 在 `CheckoutService` 中新增 `preview(payload)` 或等价私有共享方法，复用 `_aggregate_items()`、会员解析、批次读取、可售校验、库存上限校验、`CartLine` 构造和 `PromotionEngine.evaluate()`。
  2. 将 `checkout()` 与 `preview()` 的共同读取/校验/促销计算逻辑抽为一个内部方法，确保结账和预览不会出现规则漂移。
  3. `preview()` 返回结构至少包含 `memberId`、`totals`、`items`、`appliedPromotions`，字段命名和金额格式与 `checkout()` 保持一致，但不包含 `orderId`、`pointsEarned`。
  4. `preview()` 不得实例化 `StockService`、`PointsService`，不得调用 `uow.orders.add()`、`uow.promotions.add_relation()`、`uow.audit_logs.record()`，不得提交任何业务写入。
  验收标准: T166 中无副作用断言通过；现有 `tests/integration/test_checkout_flow.py` 仍证明最终结账会重新落库订单、库存、积分和促销关系。

- [X] T168 [US1] Add protected POS preview route in `app/blueprints/pos/routes.py`
  模块: `US1 / POS Preview Route`
  输入依赖: `T167`
  涉及文件或模块: `app/blueprints/pos/routes.py`
  目标:
  1. 新增 `@pos_bp.post("/api/pos/preview")` route，RBAC 与 `/api/pos/checkout` 一致：`StaffRole.ADMIN`, `StaffRole.CASHIER`。
  2. 使用 `request.get_json(silent=True) or {}` 读取 payload，调用 `CheckoutService(get_session()).preview(payload)` 并 `jsonify` 返回。
  3. 保持异常处理走现有 `ValidationError` / `NotFoundError` / `ConflictError` 全局错误格式，不在 route 内吞掉业务错误。
  验收标准: `/api/pos/preview` 的成功、400、403、409 响应均满足 T166 契约测试。

### Phase 18-2: POS 页面预览展示与空状态 (Priority: P1)

**Goal**: 在收银台提交前展示后端预览结果，并在空购物车绑定会员时保持清晰但不触发折扣。

**Independent Test**: 打开 `/pos`，绑定会员、加入可触发促销的商品后，页面展示原始金额、优惠金额、应付金额和命中促销；空购物车时绑定会员显示会员 chip，但预览区提示添加商品后计算优惠。

- [X] T169 [US1] Add POS preview display placeholders in `app/templates/pos/index.html` and `app/static/css/pos.css`
  模块: `US1 / POS Preview UI`
  输入依赖: `T168`
  涉及文件或模块: `app/templates/pos/index.html`, `app/static/css/pos.css`
  目标:
  1. 在购物车金额区新增预览字段：原始金额、优惠金额、应付金额，分别使用稳定 `data-preview-total`、`data-preview-discount`、`data-preview-actual` 属性。
  2. 新增命中促销列表容器 `data-preview-promotions` 和空状态文案容器 `data-preview-status`。
  3. 保留现有 `data-cart-total-large` 原价汇总，不把原价字段静默改成应付金额；应付金额单独展示，避免收银员误读。
  4. CSS 只做紧凑业务面板样式，不引入新框架，不使用营销式大卡片。
  验收标准: `/pos` HTML 中存在上述 data 属性；空页面默认展示“添加商品后计算优惠”。

- [X] T170 [US1] Wire POS preview refresh in `app/static/js/pos.js`
  模块: `US1 / POS Preview Frontend`
  输入依赖: `T168`, `T169`
  涉及文件或模块: `app/static/js/pos.js`
  目标:
  1. 在 `pos-config` 中读取 `previewUrl`，并新增 `refreshPreview()`：当 `state.cart` 为空时不发请求，清空优惠金额和促销列表，显示“添加商品后计算优惠”。
  2. 当购物车非空时，POST `member_id` 和 `items` 到 `/api/pos/preview`，用响应更新原始金额、优惠金额、应付金额和命中促销列表。
  3. 在 `addBatchToCart()`、移除行、数量增减、手动数量变更、`bindMember()`、草稿恢复完成后调用预览刷新。
  4. 使用递增 request token 或等价方式忽略过期响应，避免连续扫码/快速改数量时旧预览覆盖新预览。
  5. 保持 `saveDraftCart()` 只保存 `batchId` 和 `quantity`；不得把 `state.member` 或预览结果写入 `sessionStorage`。
  验收标准: 购物车行、数量和会员变化后预览刷新；空购物车绑定会员只更新 member chip，不触发预览请求；提交结账成功后预览回到空状态。

- [X] T171 [US1] Add POS preview page contract coverage in `tests/contract/test_pos_contract.py`
  模块: `US1 / POS Preview Page Contract`
  输入依赖: `T169`, `T170`
  涉及文件或模块: `tests/contract/test_pos_contract.py`
  目标:
  1. 扩展 POS 页面契约测试，断言 `pos-config` 包含 `previewUrl`。
  2. 断言 `app/static/js/pos.js` 包含 `refreshPreview`、`data-preview-actual`、`data-preview-promotions`、`DRAFT_STORAGE_KEY` 的保存逻辑仍不包含 `member`。
  3. 断言模板中存在预览字段 data 属性和空状态文案。
  验收标准: 页面契约测试能防止后续回归为“只在结账后展示优惠”。

### Phase 18-3: 回归与人工验收 (Priority: P1)

- [X] T172 [US1] Run POS preview regression and browser verification in `tests/contract/test_pos_contract.py`, `tests/integration/test_checkout_flow.py`, `tests/unit/test_promotion_engine.py`, `/pos`
  模块: `验收`
  输入依赖: `T166`-`T171`
  涉及文件或模块: `tests/contract/test_pos_contract.py`, `tests/integration/test_checkout_flow.py`, `tests/unit/test_promotion_engine.py`, `/pos`
  目标:
  1. 运行 `pytest tests/contract/test_pos_contract.py tests/integration/test_checkout_flow.py tests/unit/test_promotion_engine.py -v`。
  2. 使用真实浏览器登录 `acc_admin` 或 `acc_cashier`，绑定验收会员并加入可触发会员折扣/整单满减的商品，截图或记录页面显示的原始金额、优惠金额、应付金额和命中促销。
  3. 人工确认空购物车绑定会员时：会员 chip 可显示；预览区提示添加商品后计算优惠；提交结账仍提示先添加商品。
  4. 提交一笔真实结账后，确认小票金额和预览金额一致，数据库只在结账时产生订单、库存扣减、积分增加和促销关联。
  验收标准:
  - 聚焦测试全部通过。
  - 浏览器验收能复现提交前促销预览。
  - 若存在与本 Phase 无关的预存失败，记录失败测试名称及原因，不混入本 Phase 完成标准。

### Phase 18 Dependencies & Conflict Notes

**Phase 内依赖**:
- T166 必须先写失败测试。
- T167/T168 是后端最小实现链，T168 依赖 T167。
- T169 可在 T168 后并行准备模板/CSS，T170 依赖 T168/T169。
- T171 依赖 T169/T170 的前端契约落地。
- T172 必须在 T166-T171 完成后执行。

**与现有约束的冲突处理**:
- 与 `FR-008`/`FR-014` 不冲突：预览只提前展示同一促销结果，最终结账仍在 `/api/pos/checkout` 内重新计算并落库。
- 与 `FR-050` 不冲突：会员绑定和预览结果不得写入 `sessionStorage`，草稿仍只保存购物车行。
- 与宪法 Principle IV 不冲突：预览不修改订单、库存或积分；最终结账仍保持事务一致性。
- 与宪法 Principle V 不冲突：预览不是关键状态变更，不写 `SystemLogs`；结账仍必须写 `checkout.complete`。
- 与 HTTP contract 的关键写接口规则不冲突：`/api/pos/preview` 使用 POST 承载复杂请求体，但语义是受保护的只读计算接口。

---

## Phase 19: 批次二维码标签展示

**Purpose**: 将已有的 `BatchLabelService.build_data_uri()` 生成的二维码 Data URI 通过新 API 暴露给前端，并在编辑批次页提供可折叠懒加载的二维码查看与 PNG 下载能力。

**Status**: 已完成。2026-05-12 874f674 实现全部 T173-T176。7/7 测试通过（4 契约 + 3 集成），0 回归。

**Constraints**:
- 不修改 `sql/` schema，不在 `ProductBatches` 表新增持久化字段。
- 不修改 `BatchLabelService` 或 `ProductBatchService.build_qr_label()`（已有实现直接复用）。
- 二维码实时生成，不写入 `SystemLogs`（纯读取操作）。
- RBAC 与编辑批次页一致：ADMIN、WAREHOUSE。
- 不修改现有 POST/PATCH 批次端点返回的 `qrLabel` 字段。

---

### Phase 19-1: QR API 端点 (Priority: P1)

**Goal**: 新增 `GET /products/{productId}/batches/{batchId}/qr`，复用已有 `ProductBatchService.build_qr_label()`。

**Independent Test**: 使用 Flask test client 以仓库员身份调用端点，确认返回 `batchId`、`productId` 和有效的 Base64 PNG Data URI。

- [X] T173 [US2] QR API 契约测试 in `tests/contract/test_products_contract.py`
  模块: `US2 / QR API Contract`
  输入依赖: 无（新测试，端点在实现前不存在）
  涉及文件或模块: `tests/contract/test_products_contract.py`
  目标:
  1. 新增 `test_get_batch_qr_returns_data_uri`：seed 商品和批次，以仓库员登录，GET `/products/{productId}/batches/{batchId}/qr`，断言 200、`batchId` 正确、`productId` 正确、`qrLabel` 以 `data:image/png;base64,` 开头。
  2. 新增 `test_get_batch_qr_requires_admin_or_warehouse`：收银员和未登录用户调用 QR 端点，断言 403/302。
  3. 新增 `test_get_batch_qr_batch_not_found_returns_404`：请求不存在的批次，断言 404。
  4. 新增 `test_get_batch_qr_batch_not_belong_to_product_returns_409`：seed 两个商品各自一个有批次，用商品 A 的 productId + 商品 B 的 batchId 请求，断言 409。
  验收标准: 4 个新测试在实现前失败；实现后全部通过。

- [X] T174 [US2] 实现 `GET /products/{productId}/batches/{batchId}/qr` 路由 in `app/blueprints/products/routes.py`
  模块: `US2 / QR API Route`
  输入依赖: `T173`（测试先行）
  涉及文件或模块: `app/blueprints/products/routes.py`
  目标:
  1. 新增 `@products_bp.get("/<product_id>/batches/<batch_id>/qr")` 路由。
  2. RBAC: `@roles_required(StaffRole.ADMIN, StaffRole.WAREHOUSE)`。
  3. 校验商品存在性：`ProductService(session).get_product(product_id)`。
  4. 校验批次归属：通过 `ProductBatchService(session).get_batch_context(product_id, batch_id)` 隐式校验（不存在→NotFoundError，不匹配→ConflictError）。
  5. 调用 `ProductBatchService(session).build_qr_label(batch_id)` 获取 data URI。
  6. 返回 `jsonify({"batchId": batch_id, "productId": product_id, "qrLabel": qr_label})`。
  验收标准: T173 全部通过，状态码和响应体字段正确。

---

### Phase 19-2: 前端折叠二维码展示 (Priority: P1)

**Goal**: 编辑批次页库存卡片下方新增可折叠二维码区域，点击按钮懒加载，首次缓存，支持下载。

**Independent Test**: 打开编辑批次页，点击"查看批次标签"，确认二维码图片出现、批次号文本正确、下载按钮可用；收起后再展开不重复请求。

- [X] T175 [US2] 批次编辑页新增可折叠二维码区域 in `app/templates/products/batch_form.html`
  模块: `US2 / QR Frontend`
  输入依赖: `T174`（API 就位后前端才可 fetch）
  涉及文件或模块: `app/templates/products/batch_form.html`
  目标:
  1. 在编辑模式（`{% if batch %}` 块内）的库存只读卡片下方，新增可折叠二维码区域。
  2. 折叠按钮：默认文案"查看批次标签 ▸"，点击切换为"收起批次标签 ▾"，同时展开/收起二维码容器。
  3. 容器内含：`<img>` 占位（初始无 `src`），批次号文字（`{{ batch.batchId }}`），`<a download="{{ batch.batchId }}.png">` 下载按钮（初始 `href="#"`）。
  4. JS 内联：点击展开时，若 `qrDataUri` 变量为空则 fetch `/products/{{ batch.productId }}/batches/{{ batch.batchId }}/qr`，获取 `qrLabel` 后赋给 `<img>.src` 和 `<a>.href`；已缓存则直接使用。
  5. 使用 `requestAnimationFrame` 或简单 DOM 操作触发过渡——不做动画要求，但需保证 img src 赋值后浏览器正常渲染。
  6. 响应异常（网络错误或非 200）时在容器内显示"二维码加载失败"红色提示，不破坏页面其他功能。
  验收标准:
  - 初始状态二维码区域不可见。
  - 点击按钮后二维码 150×150px 左右展示，批次号文本在图片下方，下载按钮点击触发 PNG 保存。
  - 收起再展开不复请求（浏览器 Network 面板确认）。
  - 进入其他批次编辑页时重新获取新批次的二维码。
  - 新增批次页（`{% if not batch %}`）不出现二维码按钮。

- [X] T176 [US2] QR 展示集成测试 in `tests/integration/test_products_flow.py`
  模块: `US2 / QR Integration`
  输入依赖: `T174`, `T175`
  涉及文件或模块: `tests/integration/test_products_flow.py`
  目标:
  1. 新增 `test_batch_edit_page_shows_qr_collapsible_section`：seed 商品和批次，以仓库员 GET 编辑批次页，断言页面包含"查看批次标签"按钮文本、初始无可见二维码图片。
  2. 新增 `test_batch_qr_api_returns_valid_data_uri`：以仓库员调用 QR API，断言响应 200、data URI 可解码出有效 PNG 字节（PNG 魔术字节 `\x89PNG`）。
  3. 新增 `test_batch_new_page_has_no_qr_section`：GET 新增批次页，断言页面不包含"查看批次标签"文本。
  验收标准: 3 个集成测试通过。

---

### Phase 19 Dependencies & Execution Notes

**Phase 内依赖**:
- T173 先写契约测试（失败优先）。
- T174 实现 API 路由，依赖 T173。
- T175 实现前端折叠区域，依赖 T174。
- T176 集成测试，依赖 T174 + T175。

**建议执行顺序**: T173 → T174 → T175 → T176

**与现有约束的冲突处理**:
- 与 FR-016 不冲突：不修改批次主数据的库存字段，仅在编辑页展示二维码。
- 与 FR-QR-005 不冲突：QR API 不写 `SystemLogs`。
- 与宪法 Principle V 不冲突：查看标签不属于关键状态变更操作。

## Phase 20: 时间精度与展示口径统一

**Purpose**: 统一促销配置时间、销售业务时间、系统日志/审计/追溯时间的写入、查询、页面展示、JSON 输出与 Excel 导出口径，避免 `DATETIME2(7)` 的存储精度直接泄露到业务界面。Phase 20 本身不修改 SQL schema；Phase 22 对永久促销和数量字段做后续 schema convergence。

**Confirmed Boundary**:
- Phase 20 本身不修改 `sql/` schema，不修改 `DATETIME2` 列定义；Phase 22 后续新增 `IsPermanent`、允许 `EndTime=NULL`，但仍不修改 `DATETIME2` 精度。
- 不批量清理历史订单、系统日志、审计日志或追溯来源记录中的小数秒。
- 促销配置时间写入秒级；销售业务时间未来写入秒级；审计日志保留小数秒写库能力。
- 所有用户可见 `datetime` 输出不得裸用 `datetime.isoformat()`。

**Independent Test**: 构造带小数秒的历史订单和日志记录，确认销售日期筛选仍能命中历史数据；促销新增/编辑写入秒级 `EndTime`；页面、JSON 和 Excel 按模块规定展示时间精度。

- [x] T177 [US4] Record datetime precision rules in `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/data-model.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  模块: `US4 / Datetime Precision Specification`
  输入依赖: 用户最终时间精度规则
  涉及文件或模块: `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/plan.md`, `specs/001-supermarket-system/data-model.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  目标:
  1. 记录 Phase 20 不修改 SQL schema，`DATETIME2` 保留小数秒存储能力，历史小数秒不批量清理；Phase 22 后续负责 `IsPermanent` 和数量字段 schema convergence。
  2. 记录促销配置时间写入秒级，日期型 `EndTime` 为 `23:59:59`，永久生效在 Phase 22 后为 `IsPermanent=1, EndTime=NULL`，不得再用 `time.max` 或 9999 哨兵。
  3. 记录销售日期筛选半开区间：`>= 当天 00:00:00` 且 `< 次日 00:00:00`。
  4. 记录日志/审计/追溯页面展示到小数点后 2 位、导出展示到小数点后 5 位。
  验收标准: 四个文档均含规则；未要求 schema migration；未要求清理历史日志或历史订单小数秒。

- [x] T178 [P] [US4] Add datetime formatting unit tests in `tests/unit/test_datetime_formatting.py`
  模块: `US4 / Datetime Formatting Tests`
  输入依赖: `T177`
  涉及文件或模块: `tests/unit/test_datetime_formatting.py`
  目标:
  1. 新增秒级业务时间测试：`datetime(2026, 5, 13, 8, 9, 10, 987654)` 格式化为 `2026-05-13T08:09:10` 或页面同等秒级格式。
  2. 新增审计页面时间测试：同一时间格式化为小数点后 2 位，例如 `2026-05-13T08:09:10.98`。
  3. 新增审计导出时间测试：同一时间格式化为小数点后 5 位，例如 `2026-05-13T08:09:10.98765`。
  4. 新增半开日期区间测试：结束日期 `2026/05/13` 生成 `< 2026-05-14 00:00:00` 的上界。
  验收标准: helper 实现前测试失败；实现后全部通过。

- [x] T179 [US4] Implement shared datetime helper in `app/utils/formatting.py`
  模块: `US4 / Datetime Formatting Helper`
  输入依赖: `T178`
  涉及文件或模块: `app/utils/formatting.py`
  目标:
  1. 新增 `truncate_datetime_to_seconds(value)` 或等价 helper，用于促销和销售业务时间写入秒级。
  2. 新增业务时间展示 helper，输出秒级字符串，不包含小数秒。
  3. 新增审计页面展示 helper，输出小数点后 2 位。
  4. 新增审计导出展示 helper，输出小数点后 5 位。
  5. 新增日期筛选半开区间 helper，返回开始闭区间和结束开区间边界。
  验收标准: T178 通过；helper 不修改传入 `datetime` 对象；无裸 `datetime.isoformat()` 作为用户可见输出策略。

- [x] T180 [US4] Normalize promotion datetime writes and outputs in `app/services/promotion_admin_service.py`, `app/repositories/promotion_repository.py`, `app/blueprints/promotions/routes.py`, `app/templates/promotions/list.html`, `app/templates/promotions/detail.html`, `app/templates/promotions/form.html`
  模块: `US4 / Promotion Datetime Precision`
  输入依赖: `T179`
  涉及文件或模块: `app/services/promotion_admin_service.py`, `app/repositories/promotion_repository.py`, `app/blueprints/promotions/routes.py`, `app/templates/promotions/list.html`, `app/templates/promotions/detail.html`, `app/templates/promotions/form.html`
  目标:
  1. 日期型促销 `EndTime` 写入当天 `23:59:59`，不再写 `23:59:59.999999`。
  2. 永久生效在 Phase 22 后写 `IsPermanent=1, EndTime=NULL`，不再写 9999 哨兵。
  3. 取消永久生效后必须显式填写结束时间，缺失时返回校验错误，不再默认写今天后 30 天。
  4. 促销列表、详情、编辑页和 JSON API 不展示小数秒。
  验收标准: `time.max` 不再用于促销 EndTime；促销 API 返回秒级字符串或永久促销 `endTime=null`；永久生效语义由 Phase 22 的 `IsPermanent` 规则接管。

- [x] T181 [US3] Normalize sales business time filtering and outputs in `app/services/sales_query_service.py`, `app/services/checkout_service.py`, `app/blueprints/sales/routes.py`, `app/services/report_service.py`, `app/services/export_service.py`
  模块: `US3 / Sales Datetime Precision`
  输入依赖: `T179`
  涉及文件或模块: `app/services/sales_query_service.py`, `app/services/checkout_service.py`, `app/blueprints/sales/routes.py`, `app/services/report_service.py`, `app/services/export_service.py`
  目标:
  1. 销售日期筛选改为半开区间，结束日期使用 `< 次日 00:00:00`。
  2. 新生成订单 `TransactionTime` 写入秒级精度。
  3. 销售列表、详情、JSON、销售报表和销售 Excel 导出显示到秒。
  4. 历史已有小数秒订单仍能被结束日期筛选命中。
  验收标准: 不再使用 `23:59:59.999999` 作为销售结束日期边界；销售用户可见输出不含小数秒。

- [x] T182 [US4] Normalize log, audit, and traceability datetime outputs in `app/services/system_service.py`, `app/services/traceability_service.py`, `app/templates/system/logs.html`, `app/templates/reports/traceability.html`
  模块: `US4 / Audit Datetime Precision`
  输入依赖: `T179`
  涉及文件或模块: `app/services/system_service.py`, `app/services/traceability_service.py`, `app/templates/system/logs.html`, `app/templates/reports/traceability.html`
  目标:
  1. 系统日志写库不强制截断小数秒。
  2. 系统日志页、追溯页和审计类页面展示小数点后 2 位。
  3. 系统日志导出展示小数点后 5 位。
  4. 历史已有小数秒日志保留且正常展示。
  验收标准: 页面显示固定 2 位小数秒；导出显示固定 5 位小数秒；不批量清理历史日志。

- [x] T183 [P] [US3] [US4] Add datetime precision contract and integration coverage in `tests/contract/test_promotion_pages_contract.py`, `tests/contract/test_sales_contract.py`, `tests/contract/test_reporting_system_contract.py`, `tests/integration/test_reporting_system_flow.py`
  模块: `US3/US4 / Datetime Regression Coverage`
  输入依赖: `T180`, `T181`, `T182`
  涉及文件或模块: `tests/contract/test_promotion_pages_contract.py`, `tests/contract/test_sales_contract.py`, `tests/contract/test_reporting_system_contract.py`, `tests/integration/test_reporting_system_flow.py`
  目标:
  1. 促销创建和编辑日期型 `EndTime` 后，断言保存值为 `23:59:59` 且无微秒。
  2. 销售日期筛选构造历史小数秒订单，断言结束日期当天仍命中。
  3. 销售 JSON 和报表 HTML/Excel 断言交易时间不含小数秒。
  4. 系统日志页面断言显示 2 位小数秒，日志导出断言显示 5 位小数秒。
  验收标准: 所有新增断言通过；页面、JSON、Excel 三类输出均覆盖。

- [x] T184 [US4] Run datetime precision regression and inspect remaining raw datetime output
  模块: `US4 / Datetime Regression`
  输入依赖: `T178-T183`
  涉及文件或模块: `tests/unit/test_datetime_formatting.py`, `tests/contract/test_promotion_pages_contract.py`, `tests/contract/test_sales_contract.py`, `tests/contract/test_reporting_system_contract.py`, `tests/integration/test_reporting_system_flow.py`
  目标:
  1. 运行 `pytest tests/unit/test_datetime_formatting.py tests/contract/test_promotion_pages_contract.py tests/contract/test_sales_contract.py tests/contract/test_reporting_system_contract.py tests/integration/test_reporting_system_flow.py -v`。
  2. 运行 `rg "datetime\\.isoformat\\(|\\.isoformat\\(|time\\.max" app -S`，人工核对剩余命中是否为日期字段、文件名时间戳、维护内部时间或明确豁免项。
  3. 手动打开促销列表、促销详情、销售报表、系统日志和批次追溯页面，确认时间展示符合规则。
  验收标准: 回归测试通过；无用户可见 `datetime` 裸输出；剩余 `isoformat()` 命中有明确非 datetime 或内部用途说明。

### Phase 20 Dependencies & Execution Notes

**Phase 内依赖**:
- T177 先更新文档。
- T178 与 T179 为 helper 测试和实现，T178 先失败再实现 T179。
- T180、T181、T182 均依赖 T179，但写入文件集合不同，可分支并行后合并。
- T183 依赖 T180-T182 的行为落地。
- T184 为最终回归和人工检查。

**建议执行顺序**: T177 → T178 → T179 → T180/T181/T182 → T183 → T184

**与现有约束的冲突处理**:
- 与 SQL schema 约束不冲突：不修改 `DATETIME2` 列定义。
- 与历史审计要求不冲突：不清理历史日志小数秒，审计输出按展示层格式化。
- 与销售日期查询不冲突：半开区间覆盖历史小数秒数据，比 `23:59:59` 闭区间更安全。

## Phase 21: 促销业务状态筛选与永久生效即时筛选 ⚠️ 已并入 Phase 22

**Status**: 本 Phase 只保留 T185 文档任务。T186–T190 已 superseded/absorbed by Phase 22-2（IsPermanent），不再单独执行。Phase 22 先落地 IsPermanent + EndTime=NULL 的 schema 基础，派生状态筛选直接基于新字段构建，避免在 9999 年哨兵上重复工作。

- [x] T185 [US4] Record promotion business-status and immediate permanent-filter requirements — **已完成**（文档已记录派生状态口径）
  模块: `US4 / Promotion Status Requirement Delta`
  状态: 已完成。

**已吸收任务的映射**:

| 原 Phase 21 | 功能 | 吸收至 |
|:---|------|:---|
| T186 状态筛选契约测试 | expired/not_started/active/inactive 筛选 | T213 IsPermanent 契约测试 |
| T187 永久即时筛选测试 | 复选框点击即跳转 | T213 |
| T188 派生状态实现 | 状态派生 helper + Repo 筛选 | T208 (Service) + T209 (Repo) |
| T189 状态 UI + 即时筛选 | 列表/详情状态 badge + 永久复选框 | T211 模板 |
| T190 回归验收 | 聚焦回归 | T219 全量回归 |

**Superseded execution rule**: T186-T190 不得作为独立待办重新开启；任何实现、测试和验收均以 T208-T213/T219 为准。

---

---

## Phase 22: SQL Schema Convergence / 数据库字段语义收口

**Purpose**: 在不改变系统业务功能的前提下，收口三组历史 schema 语义缺口：① 批次已完成使命但仍在所有默认视图污染 → 新增 BatchStatus；② 用 9999 年表示永久生效 → 新增 IsPermanent 显式字段；③ 数量用 DECIMAL(18,3) 但项目永不实现称重 → 数量字段整数化。

**Status**: 待执行（本阶段仅登记任务，不修改代码）。

**Constraints**:
- 三组变更共用同一个幂等 SQL 迁移流程，追加到 `sql/001_core_schema.sql`；CHECK 约束的相关调整追加到 `sql/002_constraints_and_reference_data.sql`。
- 每组变更必须包含数据预检、旧数据迁移、NOT NULL / DEFAULT / CHECK 三步走，且所有 DDL 必须对已有对象做存在性检查（`sys.columns`、`sys.default_constraints`、`sys.check_constraints`），确保重复执行安全。
- 旧数据不得被自动推断归档或丢失。
- 每组 schema 改动必须有对应测试：旧数据迁移、新数据默认值、非法值约束、页面/接口行为、关键业务链路回归。
- BatchStatus 归档必须穿透到所有库存写入操作的服务端校验（入库、报废、上架、下架、POS 结账），不能仅靠页面隐藏。
- 非永久促销取消勾选时后端不得静默默认 EndTime。
- API 序列化区分机器字段（null / true/false）与展示字段。
- 数量迁移预检失败时阻断整个迁移并报告具体表、列、记录数。
- **Schema 双路径一致性**：每次对 `sql/001_core_schema.sql` 的修改必须同时验证两条路径——① 新建数据库时执行完整的 `CREATE TABLE ...`，② 已有数据库执行 `ALTER TABLE ...` 迁移。两路径的最终 schema（列类型、NULL 约束、DEFAULT、CHECK）必须一致。
- Phase 21 衍生状态筛选已并入本 Phase：促销列表的 `all|active|inactive|expired|not_started` 状态筛选、"仅看永久生效"复选框即时筛选、列表/详情业务状态 badge，全部基于 Phase 22 的 IsPermanent + EndTime=NULL 构建；派生业务状态内部包含 `permanent-active`，且 `active` 筛选包含普通 `active` 与 `permanent-active`。
- 预警导出与商品聚合预警职责收口不在本 Phase 范围；该后续范围已由 2026-05-15 Phase 23 接管。

---

### Phase 22-0: 前置审计 (Priority: P1)

**Goal**: 在执行任何 DDL 之前，审计 PromotionStrategies 和 ProductBatches 的现有约束，确保后续 ALTER 不因未知约束失败。

**Independent Test**: 查询 `sys.check_constraints` 和 `sys.default_constraints`，确认 PromotionStrategies 不存在 `EndTime >= StartTime`、`EndTime IS NOT NULL` 等与 IsPermanent 冲突的约束；确认 ProductBatches 无 `BatchStatus` 残留列。

- [X] T191 审计 PromotionStrategies 和 ProductBatches 现有约束 in `sql/002_constraints_and_reference_data.sql` 及数据库
  模块: `Schema / Pre-Audit`
  输入依赖: 无
  涉及文件或模块: `sql/002_constraints_and_reference_data.sql`，及目标数据库的 `sys.check_constraints`、`sys.default_constraints`、`sys.columns`
  目标:
  1. 查询 `SELECT name, definition FROM sys.check_constraints WHERE parent_object_id = OBJECT_ID(N'PromotionStrategies')`，确认无 `EndTime >= StartTime` 或 `EndTime IS NOT NULL` 约束。
  2. 查询 `SELECT name FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'PromotionStrategies') AND col_name(parent_object_id, parent_column_id) = N'EndTime'`，确认 EndTime 默认值（若有）。
  3. 查询 `SELECT name FROM sys.columns WHERE object_id = OBJECT_ID(N'ProductBatches') AND name = N'BatchStatus'`，确认列尚未存在。
  4. 若有冲突约束，本任务中记录并补充到迁移脚本的 DROP/ALTER 步骤；若无冲突，确认可安全进入 T192。
  5. 确认 `CK_ProductBatches_Stocks`（`WarehouseStock >= 0 AND ShelfStock >= 0`）和 `CK_OrderDetails_QuantityAndPrice`（`Quantity > 0`）在类型迁移后语义不变。
  验收标准: 审计结论明确，不存在未预见的约束冲突；若有，已在迁移设计中覆盖。
  执行记录（2026-05-13）: `sql/002_constraints_and_reference_data.sql` 与目标数据库元数据均仅存在 PromotionStrategies 的状态/类型 CHECK，无 EndTime 默认值，无 BatchStatus 残留列；`CK_ProductBatches_Stocks` 与 `CK_OrderDetails_QuantityAndPrice` 语义兼容 INT，但 SQL Server ALTER COLUMN 需要先 DROP 后重建，已纳入 T214 迁移脚本。

---

### Phase 22-1: 批次完结归档 BatchStatus (Priority: P1)

**Goal**: ProductBatches 新增 BatchStatus SMALLINT 字段（1=活跃, 0=已完结/已归档），已完结批次默认隐藏但保留完整历史，支持手动归档/恢复；所有库存写入操作服务端校验 BatchStatus=1。

**Independent Test**: 创建零库存批次 → 归档 → 断言默认视图隐藏；恢复 → 重新可见；归档后尝试入库/报废/上架/下架/POS 销售均返回 409。

#### Schema 迁移

- [X] T192 编写 BatchStatus 幂等 SQL 迁移 in `sql/001_core_schema.sql`
  模块: `Schema / BatchStatus Migration`
  输入依赖: `T191`（确认 ProductBatches 无冲突列）
  涉及文件或模块: `sql/001_core_schema.sql`, `sql/002_constraints_and_reference_data.sql`
  目标:
  ```sql
  -- 1. 新增 NULL 列（幂等）
  IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'ProductBatches') AND name = N'BatchStatus')
  BEGIN
      ALTER TABLE ProductBatches ADD BatchStatus SMALLINT NULL;
  END;

  -- 2. 旧数据全部初始化为 1（活跃），不做库存=0 自动推断
  IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'ProductBatches') AND name = N'BatchStatus' AND is_nullable = 1)
  BEGIN
      UPDATE ProductBatches SET BatchStatus = 1 WHERE BatchStatus IS NULL;
  END;

  -- 3. NOT NULL（幂等：仅当列仍为 nullable 时执行）
  IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'ProductBatches') AND name = N'BatchStatus' AND is_nullable = 1)
  BEGIN
      ALTER TABLE ProductBatches ALTER COLUMN BatchStatus SMALLINT NOT NULL;
  END;

  -- 4. DEFAULT 1（幂等）
  IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'ProductBatches') AND name = N'DF_ProductBatches_BatchStatus')
  BEGIN
      ALTER TABLE ProductBatches ADD CONSTRAINT DF_ProductBatches_BatchStatus DEFAULT 1 FOR BatchStatus;
  END;

  -- 5. CHECK IN (0, 1)（幂等）
  IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE parent_object_id = OBJECT_ID(N'ProductBatches') AND name = N'CK_ProductBatches_BatchStatus')
  BEGIN
      ALTER TABLE ProductBatches ADD CONSTRAINT CK_ProductBatches_BatchStatus CHECK (BatchStatus IN (0, 1));
  END;
  ```
  验收标准: 重复执行不报错；旧批次全部 BatchStatus=1；新 INSERT 不指定 BatchStatus 时 DEFAULT 为 1；INSERT BatchStatus=2 被 CHECK 拒绝。

#### Model

- [X] T193 [P] 更新 ProductBatch 模型 in `app/models/product_batch.py`
  模块: `Model / BatchStatus`
  输入依赖: `T192`
  涉及文件或模块: `app/models/product_batch.py`
  目标:
  1. 新增 `batch_status: Mapped[int] = mapped_column("BatchStatus", SmallInteger, nullable=False, default=1, server_default="1")`
  2. 新增 `is_archived` property：`return self.batch_status == 0`
  3. 新增 `total_stock` property：`return self.warehouse_stock + self.shelf_stock`
  验收标准: 模型与 SQL 列名、类型、约束一致；`is_archived`、`total_stock` 可在模板和 service 中直接使用。

#### Repository 查询过滤

- [X] T194 [P] 更新 ProductBatchRepository 查询方法 in `app/repositories/product_batch_repository.py`
  模块: `Repository / BatchStatus Filtering`
  输入依赖: `T193`
  涉及文件或模块: `app/repositories/product_batch_repository.py`
  目标:
  1. `list_by_product` 新增 `include_archived=False` 参数，默认 `WHERE BatchStatus = 1`
  2. `list_for_shelf_workbench` 新增 `include_archived=False` 参数，所有 state 分支均以 `BatchStatus = 1` 为基础
  3. `list_sellable_batches` 强制追加 `WHERE BatchStatus = 1`，无参数覆盖
  验收标准: 默认查询只返回活跃批次；`include_archived=True` 返回全部；POS 可售查询绝不包含已归档批次。

#### Service 层 — 归档/恢复 + 并发安全 + 库存操作拦截

- [X] T195 实现 ProductBatchService.archive_batch / restore_batch + 并发安全 in `app/services/product_batch_service.py`
  模块: `Service / BatchStatus Actions`
  输入依赖: `T193`, `T194`
  涉及文件或模块: `app/services/product_batch_service.py`
  目标:
  1. `archive_batch(product_id, batch_id, *, actor_id)`：
     - 使用 `UnitOfWork` + `get_by_id_for_update(batch_id)` 加行锁
     - **锁内**重新校验 `warehouse_stock + shelf_stock == 0`（防止校验后被入库/上架/销售并发修改）
     - 校验 `batch_status == 1`（防止重复归档）
     - 设置 `batch_status = 0`，写 `batch.archive` audit log
     - 不通过则抛 `ConflictError`（含具体库存数值：`"批次仍有库存，无法归档。当前仓库 {x} + 货架 {y} = {total}"`）
  2. `restore_batch(product_id, batch_id, *, actor_id)`：
     - 校验 `batch_status == 0`
     - 设置 `batch_status = 1`，写 `batch.restore` audit log
     - 已是活跃则抛 `ConflictError`
  3. `create_batch` 中显式传 `batch_status=1`
  验收标准: 非零库存归档返回 409；并发安全（行锁 + 锁内二次校验）；重复归档/恢复返回 409。

- [X] T196 所有库存写入路径服务端校验 BatchStatus = 1 in `app/services/stock_service.py`, `app/services/inbound_service.py`
  模块: `Service / BatchStatus Enforcement`
  输入依赖: `T193`
  涉及文件或模块: `app/services/stock_service.py`, `app/services/inbound_service.py`
  **真实库存写入路径审计**（基于代码追踪，非文件名猜测）:

  | # | 写入路径 | 调用者 | 变更的列 |
  |---|---------|--------|---------|
  | 1 | `StockService.add_warehouse_stock()` | `InboundService.create_inbound()` | `warehouse_stock += N` |
  | 2 | **`InboundService.revert_inbound()`** | **直接操作 batch，不经 StockService** | `warehouse_stock -= N` |
  | 3 | `StockService.putaway()` | `ShelfService.putaway()` | `warehouse_stock -= N; shelf_stock += N` |
  | 4 | `StockService.transfer()` | `ShelfService.transfer()` | `shelf_location`（要求 shelf_stock > 0） |
  | 5 | `StockService.remove_shelf_stock()` | `ShelfService.remove()` | `shelf_stock -= N; warehouse_stock += N` |
  | 6 | `StockService.scrap()` | `ScrapService.scrap()` | `warehouse_stock -= N` 或 `shelf_stock -= N` |
  | 7 | `StockService.sell()` | `CheckoutService.checkout()` | `shelf_stock -= N` |
  | 8 | `StockService.rollback_sale()` | `VoidApprovalService.approve()` | `shelf_stock += N` |

  目标:
  1. **在 `StockService` 的 7 个 mutation 方法入口统一校验**（覆盖路径 1,3,4,5,6,7,8）：
     每个方法在 `get_by_id_for_update(batch_id)` 获取 batch 后，立即校验：
     ```python
     if batch.batch_status != 1:
         raise ConflictError("已归档批次不能执行此操作。")
     ```
     方法清单：`add_warehouse_stock`、`putaway`、`transfer`、`remove_shelf_stock`、`scrap`、`sell`、`rollback_sale`
  2. **在 `InboundService.revert_inbound()` 单独校验**（路径 2，唯一绕过 StockService 直接操作 `batch.warehouse_stock` 的入口）：
     在 `get_by_id_for_update(batch_id)` 获取 batch 后，校验 `batch.batch_status != 1` → `ConflictError("已归档批次不能执行入库回退。")`
  3. `CheckoutService` 的 `list_sellable_batches()` 已在 T194 通过 Repository 层过滤 `BatchStatus=1`，POS 层面不重复校验，但 `StockService.sell()` 的校验作为最终保障。
  验收标准: 已归档批次被任意写入路径提交时返回 409，消息含"已归档"；7 个 StockService 方法 + 1 个 InboundService revert 方法共 8 处全部覆盖；文件改动集中在 `stock_service.py` 和 `inbound_service.py`。

- [X] T197 [P] AlertService 强制过滤已归档批次 in `app/services/alert_service.py`
  模块: `Service / Alert BatchStatus Filter`
  输入依赖: `T193`
  涉及文件或模块: `app/services/alert_service.py`
  目标: `_list_batches()` 方法追加 `.where(ProductBatch.batch_status == 1)`。不接受参数，不可切换。
  验收标准: 已归档批次即使过期也不出现在预警中；恢复活跃后重新进入预警扫描。

- [X] T198 [P] ReportService 库存报表支持 include_archived in `app/services/report_service.py`
  模块: `Service / Report BatchStatus Filter`
  输入依赖: `T193`
  涉及文件或模块: `app/services/report_service.py`
  目标: `_list_batches` 和 `inventory_report` 新增 `include_archived=False` 参数，默认 `WHERE BatchStatus = 1`。
  验收标准: 默认不含已归档；传 `include_archived=True` 包含全部；导出跟随相同规则。

#### Route 层

- [X] T199 新增归档/恢复路由 + 列表页 show_archived 参数 in `app/blueprints/products/routes.py`
  模块: `Routes / BatchStatus Endpoints`
  输入依赖: `T195`
  涉及文件或模块: `app/blueprints/products/routes.py`
  目标:
  1. `POST /products/<product_id>/batches/<batch_id>/archive` → 调用 `archive_batch()`
  2. `POST /products/<product_id>/batches/<batch_id>/restore` → 调用 `restore_batch()`
  3. `GET /products` 解析 `show_archived` query param 传入模板
  4. RBAC: ADMIN, WAREHOUSE
  验收标准: 归档/恢复返回正确状态码；JSON/Form 双模式支持。

- [X] T200 [P] 货架工作台 + 库存报表路由传入 include_archived in `app/blueprints/inventory/routes.py`, `app/blueprints/reports/routes.py`
  模块: `Routes / Shelf + Report Filter`
  输入依赖: `T194`, `T198`
  涉及文件或模块: `app/blueprints/inventory/routes.py`, `app/blueprints/reports/routes.py`
  目标:
  1. `shelf_page` 解析 `include_archived` 参数，传入 `ShelfService.workbench()`
  2. `inventory_report` 解析 `include_archived` 参数，传入 `ReportService.inventory_report()`；导出透传
  验收标准: 默认不含已归档；传参后包含全部。

#### Template 层

- [X] T201 [P] 商品与批次页：归档过滤 + 完结归档/恢复活跃按钮 + 显示已完结开关 in `app/templates/products/list.html`
  模块: `Templates / Product List BatchStatus`
  输入依赖: `T199`
  涉及文件或模块: `app/templates/products/list.html`
  目标:
  1. 批次行循环加条件 `{% if show_archived or batch.batch_status == 1 %}`
  2. 活跃 + `total_stock == 0` 的批次行显示"完结归档"按钮（POST 到 archive 端点）
  3. `batch_status == 0` 的批次行显示"恢复活跃"按钮（POST 到 restore 端点）
  4. 筛选栏新增"显示已完结"切换按钮（`show_archived=1` / 不传）
  验收标准: 默认隐藏已归档；开关可切换；按钮仅对符合条件批次显示。

- [X] T202 [P] 入库/报废下拉框过滤已归档批次 in `app/templates/inventory/inbound.html`, `app/templates/inventory/scrap.html`
  模块: `Templates / Inbound Scrap Dropdowns`
  输入依赖: `T193`（仅依赖 `is_archived` 属性）
  涉及文件或模块: `app/templates/inventory/inbound.html`, `app/templates/inventory/scrap.html`
  目标: 批次 `<option>` 循环加 `{% if batch.batch_status == 1 %}`，无开关（始终隐藏已归档）。
  验收标准: 已归档批次不出现在入库/报废下拉选项中。

- [X] T203 [P] 货架工作台 + 库存报表模板：归档过滤 + 恢复按钮 + 开关 in `app/templates/inventory/shelf.html`, `app/templates/reports/inventory.html`
  模块: `Templates / Shelf + Report BatchStatus`
  输入依赖: `T200`
  涉及文件或模块: `app/templates/inventory/shelf.html`, `app/templates/reports/inventory.html`
  目标:
  1. 货架工作台筛选栏新增"包含已完结"复选框（`include_archived=1`）
  2. 库存报表筛选栏新增"显示已完结"开关
  3. 库存报表已完结批次行显示"恢复活跃"按钮
  验收标准: 默认隐藏已归档；开关可切换。

#### 测试 — BatchStatus

- [X] T204 [P] 编写 BatchStatus 单元测试 in `tests/unit/test_product_batch_service.py`（如不存在则新建）及现有 stock service 测试文件
  模块: `Tests / BatchStatus Unit`
  输入依赖: `T195`, `T196`
  涉及文件或模块: `tests/unit/test_product_batch_service.py`, `tests/unit/test_stock_service.py`（或等效已有文件）
  目标: 覆盖以下场景：
  1. `archive_batch` 总库存=0 → 成功
  2. `archive_batch` warehouse>0 → 409
  3. `archive_batch` shelf>0 → 409
  4. `archive_batch` 已归档 → 409
  5. `archive_batch` 批次不存在 → 404
  6. `restore_batch` 已归档 → 200
  7. `restore_batch` 已是活跃 → 409
  8. 已归档批次调用 `add_warehouse_stock` → 409
  9. 已归档批次调用 `scrap` → 409
  10. 已归档批次调用 `putaway` → 409
  11. 已归档批次调用 `sell` → 409
  验收标准: 11 个测试用例全部通过，409 消息含"已归档"。

- [X] T205 [P] 编写 BatchStatus 集成/契约测试 in `tests/contract/test_product_pages_contract.py`, `tests/contract/test_inventory_contract.py`, `tests/integration/test_checkout_flow.py`
  模块: `Tests / BatchStatus Integration`
  输入依赖: `T199`, `T201-T203`
  涉及文件或模块: `tests/contract/test_product_pages_contract.py`, `tests/contract/test_inventory_contract.py`, `tests/integration/test_checkout_flow.py`
  目标: 覆盖以下场景：
  1. 归档 API 端点 200 / 409
  2. 恢复 API 端点 200 / 409
  3. 商品列表默认不含已归档；`show_archived=1` 含已归档
  4. 入库/报废下拉不含已归档
  5. 已归档批次 POST 入库 → 409
  6. 已归档批次 POST 报废 → 409
  7. 预警不含已归档过期批次
  8. 归档后恢复 → 预警重新出现
  9. POS 可售不含已归档
  10. 追溯页可查已归档批次完整历史
  验收标准: 10 个场景全部通过。

---

### Phase 22-2: 促销永久生效显式字段 IsPermanent (Priority: P1)

**Goal**: PromotionStrategies 新增 IsPermanent BIT 字段，替代 9999 年 EndTime 哨兵值。永久促销 EndTime 为 NULL；API 返回 `isPermanent` 和 `endTime`（null）两个独立机器字段，展示字段 `endTimeDisplay` 返回"永久生效"。非永久促销 IsPermanent=0 时 EndTime 必填。

**当前 9999 年哨兵值影响范围**（审计结论）:

| 层 | 文件 | 受影响位置 |
|----|------|-----------|
| Schema | `sql/001_core_schema.sql` L120 | `EndTime DATETIME2 NOT NULL` |
| Schema | `sql/002_*.sql` L106-116 | `CK_PromotionStrategies_Status`、`CK_PromotionStrategies_DiscountType`（无 EndTime 约束，无需改动） |
| Model | `app/models/promotion.py` L47,59-67 | `end_time` NOT NULL、`is_active()`、`is_permanent` property |
| Service | `app/services/promotion_admin_service.py` L21,203-218,224 | `PERMANENT_END_TIME` 常量、`_apply_permanent()`、`_validate` 中 `start_time > end_time` |
| Repository | `app/repositories/promotion_repository.py` L50-55,88-91 | end_date filter、permanent filter、`list_active()` |
| Routes | `app/blueprints/promotions/routes.py` L45 | `format_display(item.end_time)` — NULL 会崩溃 |
| Templates | `promotions/form.html` L53,190,264 | `end_time.strftime()`、`is_permanent`、JS 硬编码 `9999/12/31` |
| Templates | `promotions/list.html` L174 | `end_time.strftime()` + `is_permanent` property |
| Templates | `promotions/detail.html` L76 | 同上 |
| Utils | `app/utils/formatting.py` L18 | `format_display()` 无 NULL 保护 |
| Tests | 4 个文件 | `end_time.year == 9999` 断言 |

**决定**：按优先方案执行 EndTime=NULL 表示永久生效。约 10-15 个代码位置需修改。

#### Schema 迁移

- [X] T206 编写 IsPermanent 幂等 SQL 迁移 in `sql/001_core_schema.sql`
  模块: `Schema / IsPermanent Migration`
  输入依赖: `T191`（确认无冲突约束）
  涉及文件或模块: `sql/001_core_schema.sql`
  目标:
  ```sql
  -- 1. 新增 IsPermanent BIT NULL（幂等）
  IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'PromotionStrategies') AND name = N'IsPermanent')
  BEGIN
      ALTER TABLE PromotionStrategies ADD IsPermanent BIT NULL;
  END;

  -- 2. 旧数据迁移：EndTime >= '9999-01-01' → IsPermanent = 1
  UPDATE PromotionStrategies SET IsPermanent = 1
  WHERE IsPermanent IS NULL AND EndTime >= '9999-01-01';

  -- 3. 其余 → IsPermanent = 0
  UPDATE PromotionStrategies SET IsPermanent = 0
  WHERE IsPermanent IS NULL;

  -- 4. ⚠️ 先 ALTER EndTime 为 NULL，再 UPDATE EndTime = NULL
  IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'PromotionStrategies') AND name = N'EndTime' AND is_nullable = 0)
  BEGIN
      ALTER TABLE PromotionStrategies ALTER COLUMN EndTime DATETIME2 NULL;
  END;

  -- 5. 永久生效促销 EndTime 置 NULL
  UPDATE PromotionStrategies SET EndTime = NULL
  WHERE IsPermanent = 1 AND EndTime IS NOT NULL;

  -- 6. IsPermanent NOT NULL + DEFAULT 0（幂等）
  IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'PromotionStrategies') AND name = N'IsPermanent' AND is_nullable = 1)
  BEGIN
      ALTER TABLE PromotionStrategies ALTER COLUMN IsPermanent BIT NOT NULL;
  END;

  IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'PromotionStrategies') AND name = N'DF_PromotionStrategies_IsPermanent')
  BEGIN
      ALTER TABLE PromotionStrategies ADD CONSTRAINT DF_PromotionStrategies_IsPermanent DEFAULT 0 FOR IsPermanent;
  END;

  -- 7. 严格 CHECK：避免 IsPermanent=1 但 EndTime 仍有值的混合状态（幂等）
  --    (IsPermanent = 1 AND EndTime IS NULL)
  --    OR
  --    (IsPermanent = 0 AND EndTime IS NOT NULL AND EndTime >= StartTime)
  IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE parent_object_id = OBJECT_ID(N'PromotionStrategies') AND name = N'CK_PromotionStrategies_IsPermanent_EndTime')
  BEGIN
      ALTER TABLE PromotionStrategies ADD CONSTRAINT CK_PromotionStrategies_IsPermanent_EndTime
          CHECK (
              (IsPermanent = 1 AND EndTime IS NULL)
              OR
              (IsPermanent = 0 AND EndTime IS NOT NULL AND EndTime >= StartTime)
          );
  END;
  ```
  验收标准: 重复执行不报错；旧永久促销 IsPermanent=1 且 EndTime=NULL；旧非永久促销 IsPermanent=0 且 EndTime 不变；CHECK 阻止以下非法写入：
  - IsPermanent=1 但 EndTime 有值（混合状态）
  - IsPermanent=0 但 EndTime=NULL（缺少结束时间）
  - IsPermanent=0 但 EndTime < StartTime（时间倒挂）

#### Model

- [X] T207 更新 PromotionStrategy 模型：IsPermanent 字段 + is_active / is_permanent 适配 NULL EndTime in `app/models/promotion.py`
  模块: `Model / IsPermanent`
  输入依赖: `T206`
  涉及文件或模块: `app/models/promotion.py`
  目标:
  1. 新增 `is_permanent_flag: Mapped[bool] = mapped_column("IsPermanent", Boolean, nullable=False, default=False, server_default="0")`
  2. `end_time` 改为 `Mapped[datetime | None]`，`nullable=True`
  3. `is_active(when)` 改为：
     ```python
     if self.status != RecordStatus.ACTIVE:
         return False
     if self.start_time > now:
         return False
     if self.is_permanent_flag:
         return True
     return self.end_time is not None and now <= self.end_time
     ```
  4. 保留 `is_permanent` property 兼容旧模板，改为 `return self.is_permanent_flag`
  验收标准: 已到 `StartTime` 的永久促销 `is_active` 返回 True（EndTime=NULL）；未来 `StartTime` 的永久促销返回 False；非永久过期后返回 False；模板和 service 中 `.is_permanent` 调用不崩溃。

#### Service / Repository / Route / Utils 适配

- [X] T208 适配 PromotionAdminService：移除 9999 常量、_apply_permanent 写 IsPermanent、取消永久时 EndTime 必填、_validate 适配 NULL EndTime + **吸收 Phase 21 派生状态逻辑** in `app/services/promotion_admin_service.py`
  模块: `Service / IsPermanent + Derived Status`
  输入依赖: `T207`
  涉及文件或模块: `app/services/promotion_admin_service.py`
  目标:
  1. 删除 `PERMANENT_END_TIME = datetime(9999, 12, 31, 23, 59, 59)` 常量
  2. `_apply_permanent()` 改为：
     - 永久生效 ON → `strategy.is_permanent_flag = True`, `strategy.end_time = None`
     - 永久生效 OFF → `strategy.is_permanent_flag = False`, 不自动填 EndTime
  3. 新增校验：若 `is_permanent_flag == False` 且 `end_time` 为空（None 或空字符串），抛 `ValidationError("非永久生效促销必须填写结束时间。")`
  4. `_validate()` 中 `start_time > end_time` 仅当两者均非 None 时比较
  5. `_datetime()` 方法在 EndTime 为 None 或空时不再抛 ValidationError
  6. **（吸收 Phase 21 T188）新增业务状态派生 helper**：
     ```python
     @staticmethod
     def derive_business_status(strategy, *, now=None):
         now = now or datetime.utcnow()
         if strategy.status != RecordStatus.ACTIVE:
             return "inactive"
         if now < strategy.start_time:
             return "not_started"
         if strategy.is_permanent_flag:
             return "permanent-active"  # 永久生效已开始后永不过期
         if strategy.end_time is None:
             return "inactive"  # 非永久缺 EndTime 属非法持久化状态，展示兜底为停用
         if now > strategy.end_time:
             return "expired"
         return "active"
     ```
     注意：判定顺序必须先判 `Status`，再判 `StartTime > now`，再判 `IsPermanent`，再判 `EndTime` 过期；未来开始时间 + `IsPermanent=1` 必须返回 `not_started`，不能返回 active/permanent-active。
  7. `list_strategies()` 接受 `status` 参数（`all|active|inactive|expired|not_started`），委托 Repo 做 SQL 层筛选（见 T209）；`status=active` 必须包含普通 `active` 和 `permanent-active`
  验收标准: 新增永久促销不再写 9999 年；取消永久生效但未填 EndTime → ValidationError；派生状态逻辑覆盖 `inactive/not_started/permanent-active/expired/active`；`/promotions/active` 语义不变且不包含未来开始的永久促销。

- [X] T209 [P] 适配 PromotionRepository：list_active / permanent filter / end_date filter / **派生状态筛选** 使用 IsPermanent in `app/repositories/promotion_repository.py`
  模块: `Repository / IsPermanent + Status Filter`
  输入依赖: `T207`
  涉及文件或模块: `app/repositories/promotion_repository.py`
  目标:
  1. `list_active()` 必须保留 `StartTime <= now` 条件，并将结束时间条件从 `end_time >= now` 改为 `or_(PromotionStrategy.is_permanent_flag == True, PromotionStrategy.end_time >= now)`
  2. `permanent` 筛选从 `EXTRACT(YEAR FROM end_time) = 9999` 改为 `PromotionStrategy.is_permanent_flag == True`
  3. `end_date` 范围筛选追加 `or_` 保护 NULL EndTime 不被 `< next_day` 过滤
  4. **（吸收 Phase 21 T188）新增 `status` 参数派生筛选**：
     - `"inactive"` → `WHERE Status = 0`
     - `"expired"` → `WHERE Status = 1 AND IsPermanent = 0 AND EndTime < now`（永久促销永不视为过期）
     - `"not_started"` → `WHERE Status = 1 AND StartTime > now`（包含未来开始的永久促销）
     - `"active"` → `WHERE Status = 1 AND StartTime <= now AND (IsPermanent = 1 OR EndTime >= now)`（包含普通 active 与 permanent-active）
     - `"all"` 或 None → 不追加 status 条件
  验收标准: 永久促销在 `StartTime <= now` 后被 `list_active()` 返回；未来开始的永久促销只进入 not_started，不进入 active；permanent 筛选正确匹配 IsPermanent=1；expired 筛选排除永久促销；日期筛选不丢失 EndTime=NULL 记录。

- [X] T210 [P] 适配促销路由序列化 + format_display NULL 保护 + 业务状态标签 in `app/blueprints/promotions/routes.py`, `app/utils/formatting.py`
  模块: `Routes+Utils / IsPermanent Serialization + Status Label`
  输入依赖: `T207`, `T208`
  涉及文件或模块: `app/blueprints/promotions/routes.py`, `app/utils/formatting.py`
  目标:
  1. `_serialize_strategy` 新增四个字段：
     - `isPermanent`: `bool(item.is_permanent_flag)` — 机器字段，true/false
     - `endTime`: `item.end_time.isoformat() if item.end_time else None` — 机器字段，永久时为 null
     - `endTimeDisplay`: `"永久生效" if item.is_permanent_flag else (format_display(item.end_time) if item.end_time else "")` — 展示字段
     - `businessStatus`: 调用 T208 的 `derive_business_status()` — `"active"|"inactive"|"expired"|"not_started"|"permanent-active"`
     - `businessStatusLabel`: `{"active":"启用","permanent-active":"永久生效","inactive":"停用","expired":"已过期","not_started":"未生效"}` — 展示标签
  2. `format_display()` 增加 `None` 保护：`if dt is None: return ""`
  验收标准: 永久促销 JSON 中 `isPermanent: true, endTime: null, endTimeDisplay: "永久生效"`；`endTime` 机器字段不得返回中文字符串；非永久促销 `isPermanent: false, endTime: "2026-..."`；所有促销含 `businessStatus` 和 `businessStatusLabel`；不会因 NULL EndTime 500。

#### Template 适配

- [X] T211 促销列表、详情、表单页：IsPermanent 复选框 + EndTime 灰显 + **吸收 Phase 21 状态筛选 UI + 永久即时筛选** in `app/templates/promotions/list.html`, `app/templates/promotions/detail.html`, `app/templates/promotions/form.html`
  模块: `Templates / IsPermanent UI + Status Filter`
  输入依赖: `T207`, `T208`, `T210`
  涉及文件或模块: `app/templates/promotions/list.html`, `app/templates/promotions/detail.html`, `app/templates/promotions/form.html`
  目标:
  1. **list.html**：
     - 时间列改用 `is_permanent` 驱动：`{% if strategy.is_permanent %}永久生效{% else %}至 ...{% endif %}`
     - 状态 badge 改用 `businessStatusLabel`：启用/永久生效/停用/已过期/未生效
     - **（吸收 Phase 21 T189）筛选栏新增"已过期""未生效"状态按钮**（`?status=expired`、`?status=not_started`），与现有的全部/启用/停用并列
     - **（吸收 Phase 21 T189）"仅看永久生效"复选框点击后立即跳转**到 `?permanent=1&...`（保留已有 q/status/start/end 参数），不依赖"筛选"按钮；取消后移除 permanent 参数且保留其它条件
  2. **detail.html**：
     - 时间显示同 list；状态 badge 同上
  3. **form.html**：
     - 新增 `IsPermanent` 复选框（name="permanent"）
     - 勾选 → EndTime disabled + 清空值
     - 取消 → EndTime 恢复可编辑；后端不再静默填入值
     - 移除 JS 中 `endTimeInput.value = "9999/12/31"` 硬编码
     - 编辑回显：若 `strategy.is_permanent` 则复选框勾选 + EndTime 灰显
  验收标准: 状态按钮完整（全部/启用/停用/已过期/未生效）；启用筛选包含普通启用和永久生效；永久复选框点击即跳转无需再点筛选按钮；页面显示"永久生效"而非 9999/12/31；表单勾选后 EndTime 灰显。

#### 测试 — IsPermanent

- [X] T212 [P] 编写 IsPermanent + 派生状态单元测试 in `tests/unit/test_promotion_engine.py` 及新增 `tests/unit/test_promotion_admin_service.py`
  模块: `Tests / IsPermanent + Status Unit`
  输入依赖: `T208`, `T209`
  涉及文件或模块: `tests/unit/test_promotion_engine.py`, `tests/unit/test_promotion_admin_service.py`（如不存在则新建）
  目标: 覆盖以下场景：
  1. 已到 `StartTime` 的永久促销 `is_active` 返回 True（EndTime=NULL），未来 `StartTime` 的永久促销 `is_active` 返回 False
  2. 已到 `StartTime` 的永久促销被 `list_active` 包含，未来 `StartTime` 的永久促销不被包含
  3. 非永久 EndTime=NULL 但 IsPermanent=0 → ValidationError
  4. 创建永久促销 → IsPermanent=1, EndTime=NULL, 不写 9999
  5. 取消永久生效但未填 EndTime → ValidationError（不静默默认）
  6. **（吸收 Phase 21 T186/T188）`derive_business_status` 五种状态**：
     - `Status=0` → `"inactive"`
     - `Status=1` + `StartTime > now` + 永久生效 → `"not_started"`（未来开始的永久促销不能显示为 active）
     - `Status=1` + `StartTime <= now` + 永久生效 → `"permanent-active"`（EndTime=NULL 不退化为 expired）
     - `Status=1` + 非永久 + `StartTime > now` → `"not_started"`
     - `Status=1` + 非永久 + `EndTime < now` → `"expired"`
     - `Status=1` + 非永久 + 在窗口内 → `"active"`
  7. Repo status 筛选：`?status=expired` 不返回永久促销；`?status=active` 返回已开始的永久促销但不返回未来开始的永久促销
  8. 永久促销 JSON/序列化中 `endTime=None`，展示字段为"永久生效"，机器字段不返回中文
  9. 所有旧 `end_time.year == 9999` 断言替换为 `is_permanent_flag == True`
  验收标准: 9 个场景全部通过；代码中无残留 `9999` 年哨兵引用（除历史迁移注释/文档）；派生状态逻辑覆盖完整 5 态。

- [X] T213 [P] 编写 IsPermanent + 派生状态 + 永久即时筛选契约测试 in `tests/contract/test_promotion_pages_contract.py`
  模块: `Tests / IsPermanent + Status + Permanent Filter Contract`
  输入依赖: `T211`
  涉及文件或模块: `tests/contract/test_promotion_pages_contract.py`
  目标: 覆盖以下场景：
  1. 创建永久促销 → 详情页显示"永久生效"，不含 9999 年
  2. 创建非永久促销 → 详情页显示具体日期
  3. 编辑页加载永久促销 → 复选框勾选 + EndTime 灰显
  4. 编辑页加载非永久促销 → 复选框未勾选 + EndTime 可编辑
  5. JSON API 永久促销 isPermanent=true, endTime=null, endTimeDisplay="永久生效"
  6. 取消永久生效且不填 EndTime → POST 返回 400
  7. **（吸收 Phase 21 T186）状态筛选**：`?status=expired` 只返回已过期、`?status=not_started` 只返回未生效（含未来开始的永久促销）、`?status=active` 返回启用且在窗口内（含已开始的永久促销）、`?status=inactive` 只返回停用；永久促销不出现于 expired
  8. **（吸收 Phase 21 T187）永久即时筛选**：列表页"仅看永久生效"复选框具备 `data-permanent-filter` 属性；勾选后 `window.location` 目标 URL 含 `permanent=1` 且保留已有参数；取消后移除 `permanent` 且保留其它参数；不依赖"筛选"按钮
  9. HTML 状态 badge 包含启用/永久生效/停用/已过期/未生效
  10. JSON 列表含 `businessStatus` 和 `businessStatusLabel` 字段，且永久促销 `businessStatus="permanent-active"`
  11. “未来 StartTime + IsPermanent=1” 在 HTML 和 JSON 中必须显示/返回 `not_started`，不能显示为 active 或 permanent-active
  验收标准: 11 个场景全部通过。

---

### Phase 22-3: 数量字段整数化 (Priority: P1)

**Goal**: 3 个 DECIMAL(18,3) 数量列迁移为 INT，金额/单价/折扣列不变。预检失败则阻断迁移并报告具体数据。

**DECIMAL(18,3) 审计结论**:

| 表 | 列 | 当前类型 | 迁移目标 |
|----|-----|---------|---------|
| ProductBatches | WarehouseStock | DECIMAL(18,3) | INT NOT NULL |
| ProductBatches | ShelfStock | DECIMAL(18,3) | INT NOT NULL |
| OrderDetails | Quantity | DECIMAL(18,3) | INT NOT NULL |

合计仅 3 列，全部为数量类。代码层整数强制机制已就位（`_normalize`、`_aggregate_items`、前端 `step="1"`），迁移风险低。

#### Schema 迁移

- [X] T214 编写 Quantity 整数化幂等 SQL 迁移：强制预检 + ALTER COLUMN in `sql/001_core_schema.sql`
  模块: `Schema / Quantity Integer Migration`
  输入依赖: `T191`（确认 CHECK 语义兼容）
  涉及文件或模块: `sql/001_core_schema.sql`
  目标:
  ```sql
  -- 0a. 预检：ProductBatches 库存值是否超出 INT 范围（先于非整数检查，避免 CAST 溢出）
  IF EXISTS (
      SELECT 1 FROM ProductBatches
      WHERE WarehouseStock > 2147483647 OR ShelfStock > 2147483647
         OR WarehouseStock < -2147483648 OR ShelfStock < -2147483648
  )
  BEGIN
      ;THROW 50001, 'ProductBatches 库存值超出 INT 范围（-2,147,483,648 ~ 2,147,483,647），无法迁移。', 1;
  END;

  -- 0b. 预检：ProductBatches 是否存在非整数库存数据
  IF EXISTS (
      SELECT 1 FROM ProductBatches
      WHERE WarehouseStock != CAST(WarehouseStock AS INT)
         OR ShelfStock != CAST(ShelfStock AS INT)
  )
  BEGIN
      ;THROW 50002, 'ProductBatches 存在非整数库存数据，无法迁移为 INT。请先清理数据。', 1;
  END;

  -- 0c. 预检：OrderDetails 数量值是否超出 INT 范围
  IF EXISTS (
      SELECT 1 FROM OrderDetails
      WHERE Quantity > 2147483647 OR Quantity < -2147483648
  )
  BEGIN
      ;THROW 50003, 'OrderDetails 数量值超出 INT 范围。', 1;
  END;

  -- 0d. 预检：OrderDetails 是否存在非整数数量数据
  IF EXISTS (
      SELECT 1 FROM OrderDetails
      WHERE Quantity != CAST(Quantity AS INT)
  )
  BEGIN
      ;THROW 50004, 'OrderDetails 存在非整数数量数据，无法迁移为 INT。请先清理数据。', 1;
  END;

  -- 1. ProductBatches.WarehouseStock（幂等：仅当仍为 DECIMAL 时执行）
  IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'ProductBatches') AND name = N'WarehouseStock' AND system_type_id = 106)
  BEGIN
      ALTER TABLE ProductBatches ALTER COLUMN WarehouseStock INT NOT NULL;
  END;

  -- 2. ProductBatches.ShelfStock
  IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'ProductBatches') AND name = N'ShelfStock' AND system_type_id = 106)
  BEGIN
      ALTER TABLE ProductBatches ALTER COLUMN ShelfStock INT NOT NULL;
  END;

  -- 3. OrderDetails.Quantity
  IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'OrderDetails') AND name = N'Quantity' AND system_type_id = 106)
  BEGIN
      ALTER TABLE OrderDetails ALTER COLUMN Quantity INT NOT NULL;
  END;
  ```
  注：`system_type_id = 106` 对应 SQL Server 的 `DECIMAL` 类型。ALTER 为 INT 后 `CK_ProductBatches_Stocks >= 0` 和 `CK_OrderDetails_QuantityAndPrice > 0` 语义不变，无需修改 CHECK。
  验收标准: 预检通过 → ALTER 成功；预检失败 → THROW 阻断迁移，消息含具体表名和原因；重复执行不报错；ALTER 后插入小数被 DB 拒绝。

#### Model / Service / Template / Test 适配

- [X] T215 更新 Model + Service：库存和数量列改为 Integer，移除 Decimal 归一化残余 in `app/models/product_batch.py`, `app/models/order_detail.py`, `app/services/stock_service.py`, `app/services/checkout_service.py`, `app/services/common.py`
  模块: `Model+Service / Integer Quantities`
  输入依赖: `T214`
  涉及文件或模块: `app/models/product_batch.py`, `app/models/order_detail.py`, `app/services/stock_service.py`, `app/services/checkout_service.py`, `app/services/common.py`
  目标:
  1. **Model**: `warehouse_stock`、`shelf_stock`、`quantity` 的 `Numeric(18, 3)` → `Integer`，`Mapped[int]`，`default=0`
  2. **StockService._normalize()**：输入验证保留（`> 0`、`== to_integral_value()`），但返回 `int(amount)`；移除 `INTEGER_QUANTITY = Decimal("1.000")`
  3. **CheckoutService._aggregate_items()**：移除 `QUANTITY = Decimal("0.001")`；`aggregated[batch_id] += int(amount)`
  4. **format_quantity()**：移除 `Decimal(str(value))` 包装，直接 `str(value)`（value 已是 int）
  5. 所有访问 `warehouse_stock`、`shelf_stock`、`quantity` 的代码中 Decimal 运算（如 `Decimal("0")` 比较）改为 int 运算
  验收标准: 库存变动仍拒绝小数和负数；返回值类型为 int；format_quantity 输出不含 `.000`。

- [X] T216 [P] 模板适配：移除 `| int` 过滤器、`.000` 格式残余 in 所有显示 WarehouseStock / ShelfStock / Quantity 的模板
  模块: `Templates / Integer Display`
  输入依赖: `T215`
  涉及文件或模块: `app/templates/products/list.html`, `app/templates/inventory/shelf.html`, `app/templates/inventory/shelf_edit.html`, `app/templates/reports/inventory.html`, `app/templates/pos/checkout_result.html`, 以及所有渲染库存/数量的模板
  目标:
  1. `{{ batch.warehouse_stock | int }}` → `{{ batch.warehouse_stock }}`（值已是 int）
  2. `{{ detail.quantity | int }}` → `{{ detail.quantity }}`
  3. 移除所有仅用于截断 `.000` 后缀的 `| int` 过滤器
  4. 检查所有 `f"{detail.quantity:.3f}"` 等格式字符串 → 改为 `str(detail.quantity)`
  验收标准: 模板渲染整数值，无 `.000` 尾缀；无 Decimal→int 转换异常。

- [X] T217 [P] 更新测试：移除 Decimal 数量断言，改为 int in `tests/unit/test_stock_service.py`, `tests/integration/test_checkout_flow.py`, `tests/contract/test_inventory_contract.py`, `tests/integration/test_inventory_flow.py`, `tests/contract/test_product_pages_contract.py`, `tests/unit/test_product_generated_ids.py`
  模块: `Tests / Integer Quantity Assertions`
  输入依赖: `T215`
  涉及文件或模块: 所有包含 `Decimal("...000")` 数量断言的测试文件
  目标:
  1. `Decimal("5.000")` → `5`（int）
  2. `str(batch.warehouse_stock)` 断言从 `"5.000"` → `"5"`
  3. 小数数量拒绝测试（`1.500` → 400）保留，确认 ValidationError 消息不变
  4. 测试种子/工厂中的库存值改为整数
  验收标准: 所有测试不再使用 Decimal 表示数量；小数拒绝测试仍然通过；无因类型变更导致的测试失败。

---

### Phase 22-4: SQL 迁移烟雾测试 (Priority: P1)

**Goal**: 验证三组 SQL 迁移在真实数据库上的幂等性、旧数据迁移结果、约束生效。

**Independent Test**: 对含旧数据的测试数据库执行迁移脚本两次，断言第二次不报错、数据不变、约束生效。

- [X] T218 [P] 编写 SQL 迁移 smoke test + 双路径 schema 一致性验证 in `tests/integration/test_schema_migration.py`（新建）
  模块: `Tests / Migration Smoke + Dual-Path`
  输入依赖: `T192`, `T206`, `T214`
  涉及文件或模块: `tests/integration/test_schema_migration.py`
  目标:
  1. **BatchStatus 旧数据回填测试**：在测试数据库创建含旧批次（无 BatchStatus 列）的表，执行迁移，断言所有旧批次 BatchStatus=1。
  2. **BatchStatus 默认值测试**：INSERT 不指定 BatchStatus → 断言为 1。
  3. **BatchStatus 非法值约束测试**：尝试 INSERT BatchStatus=2 → 断言被 CHECK 拒绝。
  4. **IsPermanent 旧数据迁移测试**：创建含 `EndTime='9999-12-31'` 和 `EndTime='2026-06-01'` 的测试促销，执行迁移，断言前者 IsPermanent=1 且 EndTime=NULL；后者 IsPermanent=0 且 EndTime 不变。
  5. **IsPermanent CHECK 约束全覆盖测试**：
     - 插入 IsPermanent=0 且 EndTime=NULL → 被拒绝
     - 插入 IsPermanent=0 且 EndTime < StartTime → 被拒绝
     - 插入 IsPermanent=1 且 EndTime IS NOT NULL → 被拒绝（混合状态）
  6. **Quantity 非整数数据阻断测试**：在测试表插入 `Quantity=1.500`，执行迁移 → 断言 THROW 阻断。
  7. **Quantity INT 范围超限阻断测试**：在测试表插入 `Quantity=3000000000`，执行迁移 → 断言先于非整数检查阻断。
  8. **Quantity 整数数据迁移成功测试**：清理非整数数据后执行迁移 → 断言列类型变为 INT（`system_type_id = 56`）。
  9. **幂等性测试**：连续执行完整迁移脚本两次 → 断言第二次无错误、数据不变。
  10. **双路径 schema 一致性测试**：分别从 `CREATE TABLE`（新建数据库）和 `ALTER TABLE`（迁移已有数据库）两条路径执行脚本，比较两张最终表的列名、类型（`system_type_id`）、is_nullable、default 定义和 CHECK 定义，断言完全一致。
  验收标准: 10 个 smoke test 全部通过；测试结束后清理临时表/数据。

---

### Phase 22-5: 全量回归 + 人工验收 (Priority: P1)

- [X] T219 运行三组 schema 变更的全量测试回归 + 浏览器人工验收
  模块: `验收 / Full Regression`
  输入依赖: `T191-T218`
  涉及文件或模块: 所有上述文件
  目标:
  1. 运行 `pytest tests/ -v --tb=short` 全量测试。
  2. 确认所有新测试通过，旧测试无回归。
  3. 若有与本 Phase 无关的预存失败，记录失败测试名称及原因。
  4. 浏览器手动验证：
     - 新建批次 → 出现在默认列表；可归档（total_stock=0）；入库后不可归档（total_stock>0）；卖光后可归档
     - 归档后批次不出现在入库/报废下拉、预警、货架工作台默认列表、库存报表默认列表；POS 可售不出现
     - 归档后批次直接 POST 入库/报废/上架/下架 → 409
     - 追溯页可查已归档批次完整历史
     - 创建已开始的永久促销 → 详情显示"永久生效"，EndTime 为空；结账持续生效；创建未来开始的永久促销 → 显示未生效且不参与当前结账
     - 创建非永久促销 → 不填 EndTime 报错
     - 入库/上架/销售数量均为整数，前端 step=1 不可输入小数
  验收标准: 全量测试通过；手工验收覆盖三组变更的关键路径和边界场景。

---

### Phase 22 Dependencies & Execution Notes

**Phase 内依赖**:
- **T191**（前置审计）必须最先完成，输出结论后 T192/T206/T214 并行或串行登记。
- **T192**（BatchStatus 迁移）、**T206**（IsPermanent 迁移）、**T214**（Quantity 迁移）均修改 `sql/001_core_schema.sql`，应写入同一个脚本但互不阻塞登记。
- **T193** 依赖 T192；**T207** 依赖 T206；**T215** 依赖 T214（Model 层可并行）。
- **T194** 依赖 T193；**T195** 依赖 T193+T194；**T196** 依赖 T193（Service 层批量校验）。
- **T197、T198** 依赖 T193 可并行；**T208、T209、T210** 依赖 T207 可部分并行。
- **T199** 依赖 T195；**T200** 依赖 T194+T198。
- **T201-T203** 依赖各自 Route 任务；**T211** 依赖 T207+T208。
- **T204-T205** 依赖 T195+T196+T199+T201-T203。
- **T212-T213** 依赖 T208+T209+T211。
- **T217** 依赖 T215。
- **T218** 依赖 T192+T206+T214（迁移脚本完成后可先写 smoke test）。
- **T219** 必须在所有 T191-T218 完成后执行。

**建议执行顺序**:
1. **T191** — 前置审计
2. **T192 + T206 + T214** — SQL 迁移（同一脚本）
3. **T193 + T207 + T215** — Model 层（三组并行）
4. **T194 + T208 + T209** — Repo/Service 层（按依赖，T208/T209 串行但可与其他组并行）
5. **T195 + T196 + T197 + T198 + T210** — Service/Utils 层
6. **T199 + T200** — Route 层
7. **T201 + T202 + T203 + T211 + T216** — Template 层
8. **T204 + T205 + T212 + T213 + T217** — 测试
9. **T218** — Smoke test
10. **T219** — 全量回归

**与现有 Phase 的冲突处理**:
- 与 **Phase 21**：Phase 21 的未执行任务（T186–T190）已 superseded/absorbed by Phase 22-2，不再单独执行。T208-T213 直接基于 IsPermanent + EndTime=NULL 构建派生状态筛选，不再经过 9999 年哨兵中间态。Phase 21 仅保留已完成文档 T185。
- 与 **Phase 20**（时间精度）有交集：Phase 20 的促销时间精度规则由 Phase 22 接管永久生效表达，最终以 `IsPermanent=1, EndTime=NULL` 为准；Phase 20 仍保留 `DATETIME2` 精度和用户可见时间格式化要求。
- 与预警导出和商品聚合预警职责收口无关；该后续范围已由 2026-05-15 Phase 23 接管。

---

**总任务数**: T191–T219，共 **29 个任务**

**Schema 双路径覆盖**：T192、T206、T214 对 `sql/001_core_schema.sql` 的每次修改须同时覆盖新建库 `CREATE TABLE` 和已有库 `ALTER TABLE` 两个入口；T218.10 用自动化测试验证两条路径最终 schema 完全一致。

---

## Phase 23: Remediation - Alert Aggregation, Expiry Actions, and Export / 库存预警商品聚合、到期批次处理入口与导出收口

**Status**: T220-T230 已实施并完成真实验收。2026-05-15 已将 Phase 23 规格写入 `spec.md`、`plan.md`、`contracts/http-interface.md`、`sql/004_helpdoc_seed.sql` 和本任务清单；2026-05-19 完成 Phase 23 回归、浏览器验收和 Excel workbook 验收。T231-T235 为 2026-05-19 追加的展示增强待办，用于补齐组合处理建议和到期风险库存位置汇总。

**Purpose**: 收口 `/alerts` 页面职责，使库存预警以商品聚合为主视图，仅对临期或过期批次提供批次级处理入口，并新增独立 `GET /alerts/export` Excel 导出能力。

**Numbering Note**: 当前最大任务为 `T230`，本阶段补丁继续顺延使用 `T231-T235`；不回填 Phase 21 已废弃的 `T186-T190`，不重排旧任务。T069 的“当前不放导出按钮”作为历史决策保留，但执行口径由本 Phase supersede。

**Independent Test**: 同一商品存在多个批次时，`/alerts` 主表按商品聚合展示库存总和；普通低库存预警不显示下架/报废入口；临期或过期批次可逐批跳转到货架作业或报废页；`/alerts/export` 导出商品预警汇总并按权限限制访问。

### Phase 23-1: 测试先行 (Priority: P1)

- [X] T220 [P] [US4] Add alert product aggregation page contract tests in `tests/contract/test_reporting_system_contract.py`
  模块: `Tests / Alert Product Aggregation`
  输入依赖: `T041`, `T197`, `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  涉及文件或模块: `tests/contract/test_reporting_system_contract.py`
  目标:
  1. 覆盖 `/alerts` 页面按商品聚合展示，而不是普通每批次一行。
  2. 覆盖同一商品多批次时仓库库存总和、货架库存总和、总库存计算正确。
  3. 覆盖普通低库存预警只展示处理建议，不显示直接“去下架 / 去报废”入口。
  4. 覆盖批次追溯能力仍存在，但不要求主表每批次一行。
  验收标准: HTML/JSON 断言能证明主视图为商品维度汇总，普通非到期批次未被展开为主表行。

- [X] T221 [P] [US4] Add expiry-risk action entry tests in `tests/contract/test_reporting_system_contract.py`
  模块: `Tests / Alert Expiry Actions`
  输入依赖: `T041`, `T087`, `T099`, `T197`, `specs/001-supermarket-system/contracts/http-interface.md`
  涉及文件或模块: `tests/contract/test_reporting_system_contract.py`
  目标:
  1. 商品只有一个临期或过期批次时，页面提供该批次的 `/shelf/{batchId}/edit` 和 `/inventory/scrap?batch_id={batchId}` 链接。
  2. 商品存在多个到期风险批次时，页面不对商品汇总行直接执行操作，而是展示“查看到期批次”或展开式批次列表。
  3. 多个风险批次列表中每个批次分别提供“去下架 / 去报废 / 追溯”入口。
  4. 入口只导航，不在 `/alerts` 内渲染库存写入表单或提交按钮。
  验收标准: 单风险批次和多风险批次两类 HTML 断言均通过，且 `/alerts` 页面不包含 `action="/shelf/remove"` 或 `action="/inventory/scrap"`。

- [X] T222 [P] [US2] Add scrap preselection contract tests in `tests/contract/test_inventory_contract.py`
  模块: `Tests / Scrap Preselect`
  输入依赖: `T087`, `T202`, `specs/001-supermarket-system/contracts/http-interface.md`
  涉及文件或模块: `tests/contract/test_inventory_contract.py`
  目标:
  1. 覆盖 `/inventory/scrap?batch_id=...` 可以预选对应活跃批次。
  2. 覆盖预选后页面展示或触发现有预检信息：商品、仓库库存、货架库存、货位、到期日。
  3. 覆盖不存在或已归档批次不会绕过最终 `POST /inventory/scrap` 服务端校验。
  验收标准: 页面预选只作为用户便利，最终报废提交仍要求批次存在、未归档、正整数数量、库存位置和原因。

- [X] T223 [P] [US4] Add alerts export contract tests in `tests/contract/test_reporting_system_contract.py`
  模块: `Tests / Alert Export Contract`
  输入依赖: `T043`, `T069`, `T220`, `T221`, `specs/001-supermarket-system/contracts/http-interface.md`
  涉及文件或模块: `tests/contract/test_reporting_system_contract.py`
  目标:
  1. 覆盖 `/alerts/export` 权限：管理员、仓库员可调用；未登录用户、收银员和财务禁止。
  2. 覆盖 `/alerts/export` 返回 Excel 文件，MIME、文件名和 workbook 可被解析。
  3. 覆盖“商品预警汇总”字段：商品编号、商品名称、供应商、仓库库存总和、货架库存总和、总库存、阈值、预警类型、严重程度、到期风险批次数、最近到期日、最近到期批次号、处理建议。
  4. 覆盖可选“到期批次明细” sheet 只包含临期或已过期风险批次，不展开普通非风险批次。
  验收标准: Excel 字段与 `contracts/http-interface.md` 完全一致；导出范围覆盖当前筛选下全部商品预警结果，而非当前分页。

- [X] T224 [P] [US4] Add alert aggregation and export integration tests in `tests/integration/test_reporting_system_flow.py`
  模块: `Tests / Alert Integration`
  输入依赖: `T220-T223`
  涉及文件或模块: `tests/integration/test_reporting_system_flow.py`
  目标:
  1. 构造同一商品多个批次，验证 `/alerts` 商品聚合库存总和和预警类型。
  2. 验证普通低库存预警没有直接下架/报废入口。
  3. 验证一个到期风险批次和多个到期风险批次的入口行为。
  4. 验证 `/alerts/export` 与页面汇总口径一致。
  5. 验证 HelpDoc 不再提示 alerts 无导出按钮。
  验收标准: 集成流覆盖页面、JSON、Excel 和 HelpDoc 的一致性，批次追溯入口仍可访问。

### Phase 23-2: 商品聚合读模型与页面入口 (Priority: P1)

- [X] T225 [US4] Implement product-level alert aggregation in `app/services/alert_service.py`
  模块: `Service / Alert Aggregation`
  输入依赖: `T220`, `T221`, `T197`
  涉及文件或模块: `app/services/alert_service.py`
  目标:
  1. 将 `/alerts` payload 主列表调整为商品预警汇总，按 `ProductID` 聚合同一商品全部活跃批次。
  2. 汇总 `warehouseStockTotal`、`shelfStockTotal`、`totalStock`，并输出阈值、预警类型、严重程度、到期风险批次数、最近到期日、最近到期批次号和处理建议。
  3. 只为临期或已过期批次输出 `expiryRiskBatches` 明细；普通非风险批次不得全部展开。
  4. 保持已归档批次默认排除，保持数量整数格式化。
  验收标准: T220/T224 中商品聚合和库存总和断言通过；暂存不可售批次仍不混同为普通低库存或临期预警。

- [X] T226 [US4] Update alerts page to render product summaries and expiry-risk action links in `app/templates/reports/alerts.html`
  模块: `Template / Alert Page`
  输入依赖: `T221`, `T225`
  涉及文件或模块: `app/templates/reports/alerts.html`
  目标:
  1. 主表按商品显示商品编号、商品名称、供应商、仓库库存总和、货架库存总和、总库存、阈值、预警类型、严重程度和处理建议。
  2. 普通低库存等非到期预警不显示“去下架 / 去报废”入口。
  3. 单个到期风险批次直接显示 `/shelf/{batchId}/edit` 和 `/inventory/scrap?batch_id={batchId}` 链接。
  4. 多个到期风险批次显示“查看到期批次”或展开列表，并逐批提供下架、报废和追溯入口。
  5. 页面只提供导航链接，不渲染库存写入表单。
  验收标准: T220/T221 页面契约测试通过；移动端和桌面表格文本不重叠。

- [X] T227 [US2] Implement scrap page batch preselection in `app/blueprints/inventory/routes.py` and `app/templates/inventory/scrap.html`
  模块: `Inventory / Scrap Preselect`
  输入依赖: `T222`, `T202`
  涉及文件或模块: `app/blueprints/inventory/routes.py`, `app/templates/inventory/scrap.html`
  目标:
  1. `GET /inventory/scrap?batch_id=...` 将目标批次作为页面初始预选值。
  2. 若批次存在且活跃，页面加载后展示或触发现有预检信息。
  3. 若批次不存在或已归档，页面给出明确反馈但不放宽最终 POST 校验。
  4. 保持报废页按商品筛选批次和最终事务校验不变。
  验收标准: T222 通过；直接绕过页面提交非法批次仍被服务端拒绝。

### Phase 23-3: 独立 alerts Excel 导出 (Priority: P1)

- [X] T228 [US4] Implement independent alerts export route and workbook generation in `app/blueprints/reports/routes.py` and `app/services/export_service.py`
  模块: `Export / Alert Workbook`
  输入依赖: `T223`, `T225`
  涉及文件或模块: `app/blueprints/reports/routes.py`, `app/services/export_service.py`, `app/services/alert_service.py`
  目标:
  1. 新增 `GET /alerts/export`，RBAC 为管理员、仓库员，不复用 `/reports/export`。
  2. 主 sheet “商品预警汇总”导出商品聚合字段。
  3. 如生成第二个 sheet “到期批次明细”，仅包含临期或已过期风险批次。
  4. 导出全部符合当前筛选条件的商品预警结果，不限当前分页。
  验收标准: T223/T224 Excel 契约和集成测试通过；财务、收银员和未登录用户不可调用。

- [X] T229 [US4] Add alerts export button and HelpDoc alignment in `app/templates/reports/alerts.html`, `sql/004_helpdoc_seed.sql`, and `app/services/help_service.py`
  模块: `UI+Help / Alert Export Help`
  输入依赖: `T226`, `T228`, `T224`
  涉及文件或模块: `app/templates/reports/alerts.html`, `sql/004_helpdoc_seed.sql`, `app/services/help_service.py`
  目标:
  1. 在 `/alerts` 筛选区或筛选区右侧操作位显示“导出 Excel”按钮。
  2. 按管理员、仓库员可见；收银员、财务不可见且不可调用。
  3. HelpDoc 不再提示“当前页面不提供预警导出按钮”，改为说明商品聚合汇总、到期批次处理入口和独立 `alerts/export`。
  4. 若 `HelpService` 默认文案仍有旧描述，同步修正。
  验收标准: T224 HelpDoc 一致性断言通过；SQL seed 重复执行仍幂等。

### Phase 23-4: 回归与验收 (Priority: P1)

- [X] T230 [US4] Run alert aggregation/export regression and document results
  模块: `Validation / Alert Phase 23`
  输入依赖: `T220-T229`
  涉及文件或模块: `tests/contract/test_reporting_system_contract.py`, `tests/contract/test_inventory_contract.py`, `tests/integration/test_reporting_system_flow.py`, `/alerts`, `/alerts/export`, `/inventory/scrap?batch_id=...`
  目标:
  1. 运行与预警、报废预选、货架入口、导出和 HelpDoc 相关的契约与集成测试。
  2. 浏览器人工验证：商品聚合主表、单到期风险批次入口、多到期风险批次展开、导出按钮、Excel workbook、报废页预选。
  3. 确认批次追溯入口仍保留，但主表不是每批次一行。
  4. 若存在与本 Phase 无关的预存失败，记录测试名和原因。
  验收标准: Phase 23 相关测试通过；人工验证结果记录到本任务或验收说明中。
  完成记录: 2026-05-19 已完成 Phase 23 真实验收：
  1. 自动化回归：`.venv\Scripts\python.exe -m pytest tests\contract\test_reporting_system_contract.py tests\contract\test_inventory_contract.py tests\integration\test_reporting_system_flow.py` 通过，共 44 项；`.venv\Scripts\python.exe -m ruff check .` 通过。
  2. 浏览器验收：使用临时 SQLite 验收库和仓库员账号打开 `http://127.0.0.1:5055/alerts`，确认主表为 3 条商品聚合行；`P-LOW` 只展示低库存建议且没有“去下架 / 去报废”；`P-SINGLE` 单风险批次提供 `/shelf/ACC-SINGLE-NEAR/edit` 与 `/inventory/scrap?batch_id=ACC-SINGLE-NEAR`；`P-MULTI` 通过“查看到期批次”展开后逐批提供 `ACC-MULTI-OLD`、`ACC-MULTI-NEAR` 的追溯、下架和报废入口；页面不存在 `/alerts` 内直接写库存的表单。
  3. 跳转验收：`/shelf/ACC-SINGLE-NEAR/edit` 正常进入批次货架作业页；`/inventory/scrap?batch_id=ACC-SINGLE-NEAR` 初始选中对应商品和批次，并展示仓库库存、货架库存、货位和到期日。
  4. 导出验收：仓库员实际下载 `/alerts/export`，响应为 `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`；workbook 包含“商品预警汇总”和“到期批次明细”两个 sheet；主 sheet 字段与契约一致，包含 3 条商品汇总；明细 sheet 仅包含 `ACC-MULTI-OLD`、`ACC-MULTI-NEAR`、`ACC-SINGLE-NEAR` 三个到期风险批次。
  5. 验收残留：仅有既存 `datetime.utcnow()` DeprecationWarning，不影响 Phase 23 功能验收；未发现与本 Phase 无关的失败。

### Phase 23-5: Recommendation Detail and Expiry Quantity Polish (Priority: P1)

**Accepted UI Direction**: 采纳 2026-05-19 前端建议中的核心方向：处理建议改为多条短建议的竖向堆叠；到期批次列承载临期/过期按仓库和货架拆分的紧凑摘要；展开批次时补充仓库库存、货架库存和货位；行级严重程度可用轻量左边框或极浅背景提升扫描效率；导出按钮旁可用简短 tooltip 说明页面为摘要、Excel 为完整字段。具体图标、emoji、颜色值和表头折叠组不是硬性实现要求，最终以不增加主表横向列数和不造成视觉拥挤为准。

- [X] T231 [US4] Sync alert recommendation and expiry quantity contracts in `spec.md` and `contracts/http-interface.md`
  模块: `Docs / Alert Recommendation Contract`
  输入依赖: `T230`
  涉及文件或模块: `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, `specs/001-supermarket-system/tasks.md`
  目标:
  1. 明确 `/alerts` 商品主表不新增大量横向库存列，避免一行信息过载。
  2. 明确主表“处理建议”必须覆盖同一商品同时命中的全部预警类型，不得只显示最高优先级单句建议；建议以结构化数组输出，页面可竖向渲染为短建议徽章或等价紧凑元素。
  3. 明确到期风险库存按风险类型和位置汇总：临期仓库数量、临期货架数量、过期仓库数量、过期货架数量；页面在“到期批次”列用紧凑摘要承载，不新增四个独立主表列。
  4. 明确展开到期批次时，每个风险批次除批次号和处理入口外，还需显示仓库库存、货架库存、货位和到期日。
  5. 明确 Excel 主 sheet 可增加上述四个汇总字段；批次明细 sheet 继续只展开临期或已过期风险批次。
  6. 明确 HelpDoc 或页面提示应说明“页面为紧凑摘要，完整风险数量字段可通过 Excel 核对”。
  验收标准: 文档清楚说明“主表紧凑摘要 + 展开批次明细 + Excel 完整字段”的展示边界，不引入 SQL schema 变更或多货位分布模型。
  完成记录: 2026-05-19 已同步 `spec.md` 与 `contracts/http-interface.md`，明确组合建议、到期风险仓库/货架拆分摘要、展开批次字段、Excel 新增四个风险数量字段和页面/HelpDoc 提示边界。

- [X] T232 [P] [US4] Add combined recommendation and expiry quantity summary tests
  模块: `Tests / Alert Recommendation Detail`
  输入依赖: `T231`
  涉及文件或模块: `tests/contract/test_reporting_system_contract.py`, `tests/integration/test_reporting_system_flow.py`
  目标:
  1. 构造同一商品同时存在低库存、临期批次和已过期批次的场景。
  2. 覆盖 JSON payload 同时返回全部预警类型、组合处理建议，以及临期/过期按仓库和货架拆分的数量汇总。
  3. 覆盖 `/alerts` 页面把多个处理建议渲染为多条可区分的短元素，而不是拼成一条不可扫描长文本。
  4. 覆盖 `/alerts` 页面不把四个风险数量全部扩成主表独立列，而是在“到期批次”区域使用临期/过期、仓库/货架拆分的紧凑摘要；无数据的风险类型行不渲染。
  5. 覆盖展开到期批次时，每个风险批次显示仓库库存、货架库存、货位、到期日和对应处理入口。
  6. 覆盖严重级别视觉提示存在且不影响低库存普通行的可读性，例如 high/medium 行有轻量 class 或样式钩子，低库存行保持干净。
  验收标准: 新测试在实现前能暴露当前单句 `recommendation` 和缺少风险位置汇总的问题；实现后通过。
  完成记录: 2026-05-19 已新增契约与集成测试，RED 阶段确认失败点为缺少 `recommendations`、`expiryRiskSummary` 和导出四个风险数量字段；GREEN 阶段聚焦测试通过。

- [X] T233 [US4] Add combined recommendations and expiry risk stock summary in `app/services/alert_service.py`
  模块: `Service / Alert Recommendation Detail`
  输入依赖: `T232`, `T225`
  涉及文件或模块: `app/services/alert_service.py`
  目标:
  1. 保留现有 `category`, `categoryLabel`, `categories`, `recommendation` 兼容字段。
  2. 新增结构化组合建议字段，例如 `recommendations`，按已过期、临期、低库存、暂存不可售、不可售等命中类型逐项输出短建议；每条建议应至少包含类型、严重程度或样式等级、展示文本。
  3. 新增 `expiryRiskSummary` 或等价字段，汇总临期仓库数量、临期货架数量、过期仓库数量、过期货架数量，并可提供临期/过期两组是否有库存的布尔或总量辅助字段，方便模板隐藏空行。
  4. 汇总只统计临期或已过期风险批次，不统计普通非风险批次；已归档批次仍默认排除。
  5. `recommendation` 兼容字段可由多条建议合并生成，但不得丢失已命中的预警类型。
  验收标准: T232 中 JSON 和组合建议断言通过；既有 T220-T230 行为不回退。
  完成记录: 2026-05-19 已新增结构化 `recommendations`、兼容合并 `recommendation` 和 `expiryRiskSummary`，只统计临期/过期风险批次且继续排除普通非风险批次。

- [X] T234 [US4] Render compact recommendation summary and export risk quantity fields
  模块: `Template+Export / Alert Recommendation Detail`
  输入依赖: `T233`
  涉及文件或模块: `app/templates/reports/alerts.html`, `app/services/export_service.py`, `app/services/help_service.py`, `sql/004_helpdoc_seed.sql`
  目标:
  1. `/alerts` 页面在“处理建议”中展示多条短建议，优先使用竖向堆叠的紧凑徽章、左边框提示或等价样式；不依赖 emoji，不使用大面积彩色背景，不新增四个横向主表列。
  2. “到期批次”列显示临期/过期按仓库和货架拆分的紧凑摘要；只有对应风险类型的仓库+货架数量大于 0 时才显示该摘要行。
  3. 展开批次时显示每个风险批次的仓库库存、货架库存、货位、到期日和批次级“去下架 / 去报废 / 追溯”入口。
  4. 行级严重程度可增加轻量视觉提示，例如 high/medium 行左边框或极浅背景；低库存行不强制着色，保持表格扫描性。
  5. `/alerts/export` 主 sheet 增加临期仓库数量、临期货架数量、过期仓库数量、过期货架数量字段。
  6. 导出按钮旁可增加简短 tooltip 或等价帮助入口，提示页面为紧凑摘要、完整数量字段可下载 Excel 核对；HelpDoc 同步说明该边界。
  验收标准: 页面可快速扫描且不横向堆积；Excel 字段与 T231 契约一致；T232 页面和导出断言通过。
  完成记录: 2026-05-19 已将处理建议渲染为竖向短建议，到期批次列显示临期/过期仓库/货架紧凑摘要，展开明细展示仓库库存、货架库存、货位和批次入口；`/alerts/export` 主 sheet 新增四个风险数量字段，HelpDoc 与按钮提示同步页面/Excel边界。

- [X] T235 [US4] Run Phase 23-5 regression and document results
  模块: `Validation / Alert Recommendation Detail`
  输入依赖: `T231-T234`
  涉及文件或模块: `tests/contract/test_reporting_system_contract.py`, `tests/integration/test_reporting_system_flow.py`, `/alerts`, `/alerts/export`
  目标:
  1. 运行 Phase 23 相关契约与集成测试，至少覆盖 T220-T224、T232 新增场景和既有 T230 回归路径。
  2. 浏览器确认三类预警同时存在时，页面处理建议完整但主表不拥挤；主表列数不因四个风险数量字段横向增加。
  3. 浏览器确认到期批次摘要按临期/过期和仓库/货架拆分，展开明细能看到每个风险批次的仓库库存、货架库存和货位。
  4. 下载并核对 `/alerts/export` workbook 主 sheet 新增字段和到期批次明细。
  5. 记录任何与本补丁无关的既存 warning 或失败，不用本任务修改无关模块。
  验收标准: Phase 23-5 自动化和浏览器验收通过；结果记录到本任务或验收说明中。
  完成记录: 2026-05-19 已完成 Phase 23-5 验收：
  1. TDD 聚焦测试：`.venv\Scripts\python.exe -m pytest tests\contract\test_reporting_system_contract.py::test_alerts_combined_recommendations_and_expiry_quantity_summary tests\contract\test_reporting_system_contract.py::test_alerts_export_contract_and_roles tests\integration\test_reporting_system_flow.py::test_alert_phase23_5_combined_recommendations_stay_compact` 先失败于缺少组合建议、到期风险摘要和导出字段，修复后通过 3 项。
  2. Phase 23 回归：`.venv\Scripts\python.exe -m pytest tests\contract\test_reporting_system_contract.py tests\contract\test_inventory_contract.py tests\integration\test_reporting_system_flow.py` 通过 46 项。
  3. Lint：`.venv\Scripts\python.exe -m ruff check .` 通过。
  4. 浏览器验收：使用临时 SQLite 数据和仓库员账号打开 `http://127.0.0.1:5056/alerts`，确认主表仍为 11 列；同一商品同时存在已过期、临期和低库存时展示三条处理建议；到期批次列显示“已过期 仓 6 架 1”和“临期 仓 2 架 1”；展开后每个风险批次显示仓库库存、货架库存和货位，并保留追溯、去下架和去报废入口。
  5. 导出验收：通过本地服务实际下载 `/alerts/export`，workbook 包含“商品预警汇总”和“到期批次明细”；主 sheet 字段包含临期仓库数量、临期货架数量、过期仓库数量、过期货架数量，样例值为 `2, 1, 6, 1`。
  6. 验收残留：仍仅有既存 `datetime.utcnow()` DeprecationWarning，不属于本补丁范围。

### Phase 23 Dependencies & Execution Notes

**Phase 内依赖**:
- T220-T224 为测试先行，可并行编写，其中 T224 依赖 T220-T223 的场景定义。
- T225 依赖 T220/T221，先完成商品聚合读模型。
- T226 依赖 T225，负责页面呈现和处理入口。
- T227 可与 T225/T226 并行，但必须满足 T222。
- T228 依赖 T223 和 T225，避免导出沿用旧批次级口径。
- T229 依赖 T226/T228，保证页面行为和 HelpDoc 同步。
- T230 必须在 T220-T229 完成后执行。
- T231-T235 是 T230 后的展示增强补丁；T231 先明确文档和契约，T232 测试先行，T233/T234 实现服务与展示/导出，T235 回归验收。

**与现有 Phase 的关系**:
- 与 **T041**：Phase 23 不删除库存预警能力，而是将现有批次级 alert payload 升级为商品聚合主视图，并保留到期风险批次明细。
- 与 **T042**：批次追溯能力继续保留；追溯入口可出现在到期风险批次明细中，但不决定主表粒度。
- 与 **T069**：本 Phase supersedes T069 的“继续延后 / 当前不放导出按钮”执行口径；独立 `/alerts/export` 仍沿用 T069 已确认的不复用 `/reports/export` 和管理员/仓库员 RBAC。
- 与 **T087/T202**：报废页已有预检和已归档过滤；Phase 23 只新增 `batch_id` 查询参数预选，不改变最终报废事务规则。
- 与 **T099/T050**：下架仍通过 `/shelf/{batchId}/edit` 的批次上下文执行，`/alerts` 不渲染或提交下架表单。
- 与 **Phase 22**：不修改 SQL schema，不引入多货位库存表；继续依赖 `ProductBatches.WarehouseStock`、`ShelfStock`、`ShelfLocation` 和 `BatchStatus`。

**建议执行顺序**: T220-T224 → T225 → T226/T227 → T228 → T229 → T230
**Phase 23-5 建议执行顺序**: T231 → T232 → T233 → T234 → T235

**总任务数**: T220–T235，共 **16 个任务**。

---

## Phase 24: Comprehensive Seed Data / 全覆盖种子数据脚本

**Status**: T236-T239 已实施并完成真实验收。

**Purpose**: 生成一份中等量级（~170行INSERT）、覆盖全部数据库约束维度、使用真实中文业务名称的SQL种子脚本 `sql/006_comprehensive_seed_data.sql`。该脚本覆盖10张核心业务表（HelpDoc除外，由004覆盖），每种约束情况2-3例，可供开发联调、手动验收和约束回归使用。

**使用前提与注意事项**（脚本头部注释将明确标注）:
1. 推荐**清空整个 SupermarketDB 数据库**后重新执行 001→002→004→006 流程，避免主键或UNIQUE约束冲突。
2. 默认 `sql/001_core_schema.sql` 和 `sql/002_constraints_and_reference_data.sql` 已执行（表和CHECK/FK约束已存在）。
3. 不要忘记执行 `sql/004_helpdoc_seed.sql`（HelpDoc 数据不在006覆盖范围内）。
4. 脚本使用相对日期变量（`DATEADD` 相对于 `GETDATE()`），无论何时执行数据都以"当前日期"为锚点分布。

**Independent Test**: 在清空的 SupermarketDB 上依次执行 001→002→004→006，全部INSERT成功无约束违反；订单金额TotalAmount/ActualAmount与OrderDetails和PromotionRelations计算一致；所有FK引用可解析。

**设计输入**: `tmp/coverage-analysis.md`（维度覆盖分析）、`tmp/design-spec.md`（设计方案规格）。

### Phase 24-1: 实现脚本 (Priority: P1)

- [X] T236 [P] Generate comprehensive seed SQL script in `sql/006_comprehensive_seed_data.sql`
  模块: `Database / Seed`
  输入依赖: `tmp/coverage-analysis.md`, `tmp/design-spec.md`, `sql/001_core_schema.sql`, `sql/002_constraints_and_reference_data.sql`
  涉及文件或模块: `sql/006_comprehensive_seed_data.sql`
  目标:
  1. 脚本头部包含：用途说明、执行前提（001/002已存在）、清库建议、004提醒。
  2. 声明日期变量（@d0~@d365, @f7~@f365），所有日期值和ID生成均引用变量。
  3. 按FK依赖顺序分节：Staff(8人) → Suppliers(6家) → Products(17个) → ProductBatches(31个) → Members(12人) → PromotionStrategies(15个) → Orders(12单) → OrderDetails(~36行) → PromotionRelations(~13条) → SystemLogs(18条)。
  4. 每节包含中文注释标注覆盖的维度（角色/状态/边界值等）。
  5. 使用生产环境真实ID格式：PRD/BAT/VIP/ORD+日期+序号、M+自增、SUP+自增、DIS+年份+序号。
  6. 密码统一使用 'password123' 的Werkzeug scrypt哈希。
  7. OrderDetails和PromotionRelations不指定IDENTITY列（OrderDetailID/RelationID），由数据库自动生成。
  验收标准: 脚本在清空DB上执行无错误；所有CHECK/FK/UNIQUE约束通过；Order金额与明细和促销折扣一致。

### Phase 24-2: 验证与收口 (Priority: P1)

- [X] T237 Verify seed data integrity and constraint coverage in `sql/006_comprehensive_seed_data.sql`
  模块: `Database / Validation`
  输入依赖: `T236`
  涉及文件或模块: `sql/006_comprehensive_seed_data.sql`
  目标:
  1. 逐表核对覆盖矩阵中每个维度是否都有2-3例数据。
  2. 验证金额一致性：每单 TotalAmount = SUM(Quantity×SalesPrice)，ActualAmount = TotalAmount - SUM(DiscountAmount)。
  3. 验证日期约束：ManufactureDate ≤ ExpiryDate，StartTime ≤ EndTime，IsPermanent=1 ⟹ EndTime IS NULL。
  4. 验证库存逻辑：归档批次(BatchStatus=0)零库存；过期Active批次允许有库存。
  5. 验证FK完整性：所有引用ID在父表中存在。
  6. 对比 `tmp/coverage-analysis.md` 中的排除清单，确认无违规数据。
  验收标准: 全部约束验证通过；覆盖矩阵每项均有对应数据行。

- [X] T238 [P] Document seed data usage in `sql/006_comprehensive_seed_data.sql` header and update project references
  模块: `Documentation / Seed Usage`
  输入依赖: `T236`, `T237`
  涉及文件或模块: `sql/006_comprehensive_seed_data.sql`, `specs/001-supermarket-system/quickstart.md`（如存在）
  目标:
  1. 脚本头部补充：数据量级概览表、使用步骤、常见FAQ。
  2. 如有 quickstart.md 或开发文档，补充种子数据执行顺序说明。
  验收标准: 新开发者可按头部注释独立完成数据库初始化。

- [X] T239 Phase 24 regression and acceptance
  模块: `Validation / Phase 24`
  输入依赖: `T236-T238`
  涉及文件或模块: `sql/006_comprehensive_seed_data.sql`
  目标:
  1. 清空SupermarketDB后依序执行 001→002→004→006。
  2. 浏览器登录系统，验证各页面正常加载数据（商品列表、会员列表、订单查询、促销管理、库存管理等）。
  3. 验证订单金额、促销折扣、库存数量在页面上显示一致。
  4. 记录验收结果。
  验收标准: 全部页面可正常访问；无500错误；无数据不一致警告。
  完成记录: 2026-05-20 已在 `MARTIX.SupermarketDB` 清空全部用户表数据后，依序执行 `sql/001_core_schema.sql`、`sql/002_constraints_and_reference_data.sql`、`sql/004_helpdoc_seed.sql`、`sql/006_comprehensive_seed_data.sql`。执行后 SQL 校验通过：HelpDoc=28、Staff=8、Suppliers=6、Products=17、ProductBatches=31、Members=12、PromotionStrategies=15、Orders=12、OrderDetails=27、PromotionRelations=12、SystemLogs=18；FK 约束未禁用/未失信，订单金额与促销折扣无不一致，核心页面 HelpDoc 均存在。浏览器以管理员账号登录后访问 `/products`、`/members`、`/sales`、`/promotions`、`/inventory/inbound`、`/shelf`、`/reports/inventory`、`/reports/sales`、`/alerts` 均正常加载且无 500；库存报表页面显示批次数 27、仓库库存 1871、货架库存 636，与 SQL 活跃批次汇总一致；销售报表显示订单数 12、实收净额 432.43，与 SQL 有效订单汇总一致。

### Phase 24 Dependencies & Execution Notes

**Phase 内依赖**: T236 → T237/T238（并行） → T239

**与现有 Phase 的关系**:
- 与 **Phase 2 (T004/T005)**：依赖 001 建表和 002 约束已存在，不修改任何DDL。
- 与 **Phase 9 (Course Acceptance Closure)**：006 的覆盖维度远超 005_acceptance_sample_data.sql，可作为后续验收的主要数据来源。
- 与 **Phase 23**：无直接依赖。006 的临期/过期/低库存数据可间接支持 `/alerts` 页面验收。

**建议执行顺序**: T236 → T237 + T238 → T239

**总任务数**: T236–T239，共 **4 个任务**。

---

## Phase 25: Business Reachability Remediation / 业务可达性核验修正与改进项收口

**Status**: T240-T270 已完成并通过 Phase 25 聚焦回归、相关全量回归、lint 与浏览器/人工验收；T264 已按产品和宪法决策跳过，审批驳回订单仍不得再次提交作废申请。

**Purpose**: 根据 `tmp/业务可达性分析报告.md`（2026-05-19 二次核验修订版）修复真实缺陷、规格偏差和明确风险，同时把报告中降级为“体验/维护性改进”的项目作为本 Phase 的可交付增强项处理。剔除项 L2/L3/L4/L5/L11 不进入实现范围。

**Independent Test**: 完成后，销售报表结束日期半开区间、促销 JSON 秒级格式、已归档批次入库预览拒绝、备份文件名唯一性、会员搜索防枚举、预警日志扫描收敛、货架分页、POS 库存刷新和各改进项均有自动化或浏览器验收覆盖；`pytest` 聚焦测试、相关契约/集成测试和 `ruff check .` 通过。

**设计输入**: `tmp/业务可达性分析报告.md`, `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, 现有 Phase 22/23 时间格式与预警导出约定。

### Phase 25-1: 测试与契约先行 (Priority: P1)

- [X] T240 [P] [US4] Add sales report half-open end-boundary regression tests in `tests/integration/test_reporting_system_flow.py`
  模块: `Tests / Sales Report Boundary`
  输入依赖: `tmp/业务可达性分析报告.md`, `T041`, `T160`
  涉及文件或模块: `tests/integration/test_reporting_system_flow.py`, `app/services/report_service.py`
  目标:
  1. 构造结束日期为 D 的销售报表查询，包含三笔订单：D 当天 23:59:59、D+1 00:00:00、D+1 00:00:00.000001。
  2. 断言报表只包含 D 当天订单，不包含等于或晚于 D+1 00:00:00 的订单。
  3. 覆盖页面报表和 `/reports/export?report=sales` 共享同一筛选口径。
  验收标准: 当前实现因 `order.transaction_time > filters.end` 会失败；修复后通过，并证明 FR-028C 半开区间成立。

- [X] T241 [P] [US4] Add promotion JSON datetime formatting regression tests in `tests/contract/test_promotion_pages_contract.py`
  模块: `Tests / Promotion Datetime`
  输入依赖: `tmp/业务可达性分析报告.md`, `T028`, `T175`
  涉及文件或模块: `tests/contract/test_promotion_pages_contract.py`, `app/blueprints/promotions/routes.py`, `app/services/promotion_admin_service.py`
  目标:
  1. 构造 `end_time` 带微秒的促销策略，例如 `2026-06-15T23:59:59.987654`。
  2. 调用返回 JSON 的促销列表或详情接口，断言 `endTime` 和 `endTimeDisplay` 均不包含小数秒。
  3. 断言 `startTime`、`endTime` 都经过统一 helper 输出，不出现裸 `datetime.isoformat()` 的微秒泄漏。
  验收标准: 当前 `endTime=item.end_time.isoformat()` 会失败；修复后符合 FR-030D。

- [X] T242 [P] [US2] Add archived inbound batch preview rejection tests in `tests/contract/test_inventory_contract.py`
  模块: `Tests / Inbound Preview Archive Guard`
  输入依赖: `tmp/业务可达性分析报告.md`, `T227`, `T203`
  涉及文件或模块: `tests/contract/test_inventory_contract.py`, `app/blueprints/inventory/routes.py`
  目标:
  1. 构造 `BatchStatus=0` 且零库存的已归档批次。
  2. 调用 `GET /inventory/inbound/batch-preview?batch_id={archivedBatch}`。
  3. 断言接口返回 404 或 409，并且响应文案明确“批次不存在或已归档，无法预览/入库”。
  4. 断言活跃批次预览仍正常返回生产日期、到期日期、仓库库存、货架库存和货位。
  验收标准: 当前接口只判空不判 `batch_status` 会失败；修复后符合 FR-056 默认隐藏已归档批次。

- [X] T243 [P] [US4] Add SQL Server backup filename uniqueness tests in `tests/contract/test_reporting_system_contract.py`
  模块: `Tests / Database Backup Naming`
  输入依赖: `tmp/业务可达性分析报告.md`, `T077`, `T209`
  涉及文件或模块: `tests/contract/test_reporting_system_contract.py`, `app/services/system_service.py`
  目标:
  1. 固定同一个 `generated_at` 秒级时间，连续调用 `_build_backup_file_name()` 两次或模拟两次 `create_backup()`。
  2. 断言备份文件名包含秒以下精度或唯一后缀，不能得到相同路径。
  3. 断言文件名仍只包含安全字符，保留数据库名、`full`、时间戳和 `.bak` 后缀。
  验收标准: 当前 `%Y%m%d%H%M%S` 命名会失败；修复后同秒备份不会因 `WITH INIT` 覆盖旧文件。

- [X] T244 [P] [US1] Add member phone search anti-enumeration tests in `tests/contract/test_member_pages_contract.py`
  模块: `Tests / Member Search Guard`
  输入依赖: `tmp/业务可达性分析报告.md`, `T027`
  涉及文件或模块: `tests/contract/test_member_pages_contract.py`, `app/blueprints/members/routes.py`
  目标:
  1. 对同一登录会话或同一来源连续请求 `/api/members/search?phone=...` 超过阈值。
  2. 断言超过阈值后返回 429 或等价业务错误，不继续泄露会员存在性。
  3. 断言正常低频查询仍可绑定会员，且管理员/收银员 RBAC 不回退。
  4. 若采用审计告警，断言触发 `member.search_throttled` 或等价日志。
  验收标准: 当前无频率限制会失败；修复后会员手机号搜索具备基本防枚举能力。

- [X] T245 [P] [US4] Create alert shelf-remove log scan narrowing tests in `tests/unit/test_alert_service.py`
  模块: `Tests / Alert Log Scan Performance`
  输入依赖: `tmp/业务可达性分析报告.md`, `T225`
  涉及文件或模块: `tests/unit/test_alert_service.py`, `app/services/alert_service.py`, `app/repositories/system_repository.py`
  目标:
  1. 创建活跃批次和已归档批次各自的 `stock.shelf_remove` 日志。
  2. 断言 `_latest_shelf_remove_statuses()` 只处理与活跃批次或限定日期范围有关的日志，不全量解析历史归档日志。
  3. 断言最终 `/alerts` 预警结果仍排除已归档批次，暂存不可售状态仍可被活跃批次识别。
  验收标准: 当前仅按 `operation_type` 全量读取会失败；修复后功能不变、扫描范围收敛。

- [X] T246 [US2] Add shelf pagination and active-batch loading tests in `tests/contract/test_inventory_contract.py`
  模块: `Tests / Shelf Pagination & Batch Loading`
  输入依赖: `tmp/业务可达性分析报告.md`, `T024`, `T202`
  涉及文件或模块: `tests/contract/test_inventory_contract.py`, `app/services/shelf_service.py`, `app/repositories/product_repository.py`
  目标:
  1. 构造超过一页的批次数据，访问 `/shelf?page=2` 后断言只返回当前页批次，并提供上一页/下一页状态。
  2. 断言筛选条件 `batch_id`、`product_id`、货位、状态、`include_archived` 在分页时保持。
  3. 对入库/报废页面的商品加载路径增加断言：默认只加载活跃批次；显式管理视图需要已归档批次时才加载。
  验收标准: 当前 `/shelf` 无分页且 `list_all()` 无条件加载全部批次会失败；修复后查询规模受控。

- [X] T247 [P] [US1] Add POS freshness and cashier-experience tests in `tests/contract/test_pos_contract.py`
  模块: `Tests / POS Freshness & UX`
  输入依赖: `tmp/业务可达性分析报告.md`, `T030`, `T031`
  涉及文件或模块: `tests/contract/test_pos_contract.py`, `app/static/js/pos.js`, `app/templates/pos/index.html`, `app/templates/pos/checkout_result.html`
  目标:
  1. 覆盖按商品编号查询时前端可直接添加 `defaultBatchId` 对应 FEFO 批次，同时仍可人工选择其他候选批次。
  2. 覆盖购物车数量增减或提交结账前会刷新批次库存；服务端库存变少时，前端提示最新库存而不是只依赖旧 `shelfStock`。
  3. 覆盖购物车出现“一键清空”操作，清空后草稿、促销预览和会员绑定状态按既有规则处理。
  4. 覆盖结账结果页展示行小计、本单获得积分，并使用统一时间格式 helper。
  验收标准: 当前 POS 前端和小票页缺少这些能力会失败；修复后收银体验增强且不破坏结账事务。

- [X] T248 [US3] Add staff audit, void-rejection finality, and session-role maintenance tests in `tests/unit/test_staff_service.py`, `tests/unit/test_order_state_machine.py`, `tests/contract/test_sales_contract.py`, and `tests/contract/test_reporting_system_contract.py`
  模块: `Tests / Admin Audit & Void Polish`
  输入依赖: `tmp/业务可达性分析报告.md`, `T012`, `T033`, `T077`
  涉及文件或模块: `tests/unit/test_staff_service.py`, `tests/unit/test_order_state_machine.py`, `tests/contract/test_sales_contract.py`, `tests/contract/test_reporting_system_contract.py`
  目标:
  1. 员工编辑角色、在职状态、手机号、密码时，断言 `staff.update` 日志 metadata 包含敏感字段 before/after；密码只记录“已变更”布尔，不记录明文或哈希。
  2. 断言审批驳回订单不得再次提交作废申请：直接 `POST /sales/{orderId}/void-request` 返回冲突或等价业务错误，页面不展示重新提交入口，FR-033/FR-034/FR-035 保持成立。
  3. 断言正常 RBAC 不读取 session 中的 `staff_role`；维护模式下数据库维护页仍可用受控的 session role fallback。
  验收标准: 员工审计明细、作废驳回终态和 session role 维护性断言均具备回归保护；不得放宽作废状态机。

- [X] T249 [US4] Add HelpDoc fallback, traceability status, shelf-transfer copy, and date-helper consistency tests in `tests/contract/test_reporting_system_contract.py`, `tests/contract/test_inventory_contract.py`, and `tests/unit/test_datetime_formatting.py`
  模块: `Tests / Low Risk Polish`
  输入依赖: `tmp/业务可达性分析报告.md`, `T042`, `T199`, `T229`
  涉及文件或模块: `tests/contract/test_reporting_system_contract.py`, `tests/contract/test_inventory_contract.py`, `tests/unit/test_datetime_formatting.py`
  目标:
  1. 缺少 HelpDoc seed 时，帮助面板展示面向用户的友好兜底提示，同时保留 missing 标记供验收定位。
  2. 批次追溯页展示活跃/已归档状态标签。
  3. 货架转移页面明确“转移当前全部货架库存位置”，避免误认为可部分转移。
  4. 为 `date` 输出增加轻量 helper 或一致性测试，保证库存报表 date 字段保持 `YYYY-MM-DD`。
  验收标准: 当前页面/格式一致性不足会失败；修复后低风险改进可验证。

### Phase 25-2: 真实问题修复 (Priority: P1)

- [X] T250 [US4] Fix sales report end-date half-open filtering in `app/services/report_service.py`
  模块: `Service / Sales Report`
  输入依赖: `T240`
  涉及文件或模块: `app/services/report_service.py`
  目标:
  1. 将 `_matches_sales_filters()` 的结束时间判断从 `order.transaction_time > filters.end` 改为 `order.transaction_time >= filters.end` 时排除，保持语义为 `< filters.end`。
  2. 确认 `SalesQueryService.parse_datetime_filter(..., is_end=True)` 仍返回次日 `00:00:00`。
  3. 确认销售报表页面、JSON、导出路径共用修复后的筛选结果。
  验收标准: T240 通过；FR-028C 半开区间不再误包含边界订单。

- [X] T251 [US4] Fix promotion JSON datetime formatting in `app/blueprints/promotions/routes.py` and `app/services/promotion_admin_service.py`
  模块: `Route+Service / Promotion Datetime`
  输入依赖: `T241`
  涉及文件或模块: `app/blueprints/promotions/routes.py`, `app/services/promotion_admin_service.py`, `app/utils/formatting.py`
  目标:
  1. `_serialize_strategy()` 中 `endTime` 改为 `format_display(item.end_time)` 或等价统一 helper。
  2. 对 `start_time`、`end_time` 的 datetime 输入执行秒级截断，避免新写入促销业务时间携带微秒。
  3. 保持永久促销 `endTime=None`、`endTimeDisplay="永久生效"` 的现有语义。
  验收标准: T241 通过；促销页面、JSON 和编辑回填均不展示小数秒。

- [X] T252 [US2] Reject archived batches in inbound preview in `app/blueprints/inventory/routes.py`
  模块: `Route / Inbound Preview`
  输入依赖: `T242`
  涉及文件或模块: `app/blueprints/inventory/routes.py`, `app/templates/inventory/inbound.html`
  目标:
  1. `preview_inbound_batch()` 在 `batch is None or batch.batch_status != 1` 时返回明确错误。
  2. 前端预览失败时隐藏批次上下文，并展示或保留现有错误反馈，不暴露已归档批次详情。
  3. 不改变 `POST /inventory/inbound`、入库回退和库存写入路径的强校验。
  验收标准: T242 通过；已归档批次默认从入库预览视图隐藏。

- [X] T253 [US4] Make SQL Server backup file names unique in `app/services/system_service.py`
  模块: `Service / Backup`
  输入依赖: `T243`
  涉及文件或模块: `app/services/system_service.py`
  目标:
  1. `_build_backup_file_name()` 增加微秒、毫秒或短随机/递增唯一后缀，确保同库同秒调用不产生同名 `.bak`。
  2. 保持文件名只包含 `[A-Za-z0-9_.-]` 安全字符。
  3. 备份结果 metadata 中继续记录 `backupFileName`、`backupPath`、`generatedAt` 和验证方法。
  验收标准: T243 通过；同秒多次备份不会因 `WITH INIT` 覆盖。

- [X] T254 [US1] Add member phone search throttling and audit guard in `app/blueprints/members/routes.py`
  模块: `Route / Member Search Security`
  输入依赖: `T244`
  涉及文件或模块: `app/blueprints/members/routes.py`, `app/services/member_service.py`, `app/utils/security.py`, `app/services/audit_log_service.py`
  目标:
  1. 增加轻量频率限制：按登录员工、session 或来源 IP 对 `/api/members/search` 做短窗口计数。
  2. 超过阈值时返回 429 或等价 JSON 错误，页面可显示“查询过于频繁，请稍后再试”。
  3. 记录 `member.search_throttled` 或等价审计日志，metadata 包含 actor、来源、窗口和次数，不记录完整批量手机号列表。
  4. 不改变正常收银绑定会员路径。
  验收标准: T244 通过；会员手机号搜索具备基础防枚举能力。

- [X] T255 [US4] Narrow shelf-remove log scanning in `app/services/alert_service.py`
  模块: `Service / Alert Performance`
  输入依赖: `T245`
  涉及文件或模块: `app/services/alert_service.py`, `app/repositories/system_repository.py`
  目标:
  1. 先取得活跃批次集合，再仅保留这些批次相关的 `stock.shelf_remove` 状态。
  2. 对日志查询增加合理日期窗口或 page size 上限；若无法在 SQL 层按 JSON metadata 过滤，至少避免解析无关历史日志后影响最终结果。
  3. 保持暂存不可售、低库存、临期/过期预警现有行为不回退。
  验收标准: T245 和 Phase 23 预警回归通过；该改动只降低扫描成本，不改变业务结果。

- [X] T256 [US2] Add shelf pagination and use-case-specific active batch loading in `app/services/shelf_service.py`, `app/repositories/product_batch_repository.py`, and `app/repositories/product_repository.py`
  模块: `Service+Repository+Template / Inventory Performance`
  输入依赖: `T246`
  涉及文件或模块: `app/services/shelf_service.py`, `app/repositories/product_batch_repository.py`, `app/repositories/product_repository.py`, `app/blueprints/inventory/routes.py`, `app/templates/inventory/shelf.html`, `app/templates/inventory/inbound.html`, `app/templates/inventory/scrap.html`
  目标:
  1. 为 `/shelf` 增加 `page`、`pageSize`、`totalPages`、`hasPrevious`、`hasNext`，并在模板中渲染分页控件。
  2. `ProductBatchRepository.list_for_shelf_workbench()` 支持分页和 total count，筛选条件保持原语义。
  3. 为入库/报废下拉新增只加载活跃批次的 repository/service 方法，避免 `ProductRepository.list_all()` 无条件加载全部批次。
  4. 保留商品管理列表显式 `show_archived=1` 时查看已归档批次的能力。
  验收标准: T246 通过；仓储页面批次量增长时查询与渲染规模可控。

### Phase 25-3: 收银与审计改进项 (Priority: P2)

- [X] T257 [US1] Improve POS default FEFO add, stock freshness, and clear-cart flows in `app/templates/pos/index.html` and `app/static/js/pos.js`
  模块: `Template+JS / POS Polish`
  输入依赖: `T247`, `T251`, `T256`
  涉及文件或模块: `app/templates/pos/index.html`, `app/static/js/pos.js`, `app/static/css/pos.css`, `app/blueprints/pos/routes.py`, `app/services/pos_catalog_service.py`
  目标:
  1. 商品编号查询结果使用 `defaultBatchId` 渲染“快速添加 FEFO 批次”操作，同时保留候选批次逐项添加。
  2. 购物车数量增减或提交结账前调用批次查询刷新当前 `shelfStock`；库存不足时更新行内库存和提示，不只依赖加入时缓存。
  3. 增加“一键清空购物车”按钮；清空后删除 sessionStorage 草稿、清空购物车行和促销预览，但会员绑定状态按现有规则保留到本页会话。
  4. 避免新按钮造成移动端布局溢出。
  验收标准: T247 中 POS 相关断言通过；收银效率和并发库存提示提升。

- [X] T258 [US1] Enhance checkout receipt summary in `app/templates/pos/checkout_result.html`
  模块: `Template / Receipt`
  输入依赖: `T247`, `T251`
  涉及文件或模块: `app/templates/pos/checkout_result.html`, `app/services/checkout_service.py`, `app/utils/formatting.py`
  目标:
  1. 商品明细表增加“行小计”列，值为 `quantity * sales_price`，格式为两位小数。
  2. 有会员订单展示“本单获得积分”，优先复用结账日志 metadata 或按 `actual_amount` 一致计算；散客订单显示“不产生积分”。
  3. 小票交易时间改用统一时间格式 helper，而不是模板内直接 `strftime()`。
  验收标准: T247 中小票断言通过；展示增强不改变订单金额和积分写入规则。

- [X] T259 [US2] Add clear archived/active status labels to traceability in `app/services/traceability_service.py`
  模块: `Service+Template / Traceability Polish`
  输入依赖: `T249`
  涉及文件或模块: `app/services/traceability_service.py`, `app/templates/reports/traceability.html`
  目标:
  1. 追溯上下文返回 `batchStatus`、`isArchived` 或等价字段。
  2. 页面在批次摘要区展示“活跃”或“已归档”标签。
  3. 不改变已归档批次仍可完整追溯的 FR-057 行为。
  验收标准: T249 中追溯状态标签断言通过。

- [X] T260 [US2] Clarify shelf transfer full-stock semantics in `app/templates/inventory/shelf_edit.html`
  模块: `Template / Shelf Transfer Polish`
  输入依赖: `T249`
  涉及文件或模块: `app/templates/inventory/shelf_edit.html`, `app/services/help_service.py`, `sql/004_helpdoc_seed.sql`
  目标:
  1. 在货架转移表单中明确文案为“转移当前全部货架库存位置”或等价短句。
  2. HelpDoc 同步说明转移不输入数量；部分下架/转回仓库使用下架处理表单。
  3. 不新增部分转移库存模型或多货位库存表。
  验收标准: T249 中货架转移文案断言通过；服务端 `stock.transfer()` 语义不变。

- [X] T261 [US4] Replace technical HelpDoc missing fallback with friendly guidance in `app/services/help_service.py` and `app/templates/help/panel.html`
  模块: `Service+Template / HelpDoc Polish`
  输入依赖: `T249`
  涉及文件或模块: `app/services/help_service.py`, `app/templates/help/panel.html`, `sql/004_helpdoc_seed.sql`
  目标:
  1. `_missing_help_doc()` 的用户可见标题和正文改为业务友好提示，例如“此页面帮助尚未初始化”。
  2. 保留缺口诊断信息在 metadata、HTML 注释、管理员可见小字或日志中，方便验收定位 `ModuleFileName`。
  3. 不掩盖 seed 缺失事实，接口仍可返回 `missing=true` 或等价字段。
  验收标准: T249 中 HelpDoc fallback 断言通过；未执行 seed 的环境不再向普通用户展示生硬 SQL 错误。

- [X] T262 [US4] Add date output helper consistency for inventory report date fields in `app/utils/formatting.py` and `app/services/report_service.py`
  模块: `Utility+Service / Date Formatting Polish`
  输入依赖: `T249`
  涉及文件或模块: `app/utils/formatting.py`, `app/services/report_service.py`, `tests/unit/test_datetime_formatting.py`
  目标:
  1. 增加 `format_date_display(date | None)` 或等价 helper，统一输出 `YYYY-MM-DD`。
  2. 将库存报表中的 `expiryDate`、`expiringBefore` 等 date 字段改为 helper 输出。
  3. 保持 FR-030D 对 datetime 的严格 helper 要求不变，date helper 仅用于一致性。
  验收标准: T249 中 date helper 断言通过；库存报表 JSON 字段格式不变但来源统一。

- [X] T263 [US4] Add field-level metadata for staff update audit logs in `app/services/staff_service.py`
  模块: `Service / Staff Audit Enhancement`
  输入依赖: `T248`
  涉及文件或模块: `app/services/staff_service.py`, `app/services/audit_log_service.py`, `app/repositories/system_repository.py`
  目标:
  1. 在应用 payload 前捕获 `staff_name`、`role`、`employment_status`、`staff_phone` 等字段旧值。
  2. 提交日志时使用结构化 metadata 记录 changed fields 的 before/after；角色和在职状态同时给出 code 与 label。
  3. 密码变更只记录 `password_changed: true`，不得记录明文、哈希或可逆摘要。
  4. 无实际变化时可记录空 changes 或提示“无字段变化”，但不得误报权限变更。
  验收标准: T248 中员工审计断言通过；FR-029 覆盖权限调整日志，审计能力增强。

- [X] T264 [US3] Skipped - keep void rejection final; do not allow resubmission in `app/services/order_state_machine.py` or `app/templates/sales/detail.html`
  模块: `Decision / Void State Machine`
  输入依赖: `T248`
  涉及文件或模块: `app/services/order_state_machine.py`, `app/services/void_request_service.py`, `app/templates/sales/detail.html`, `app/blueprints/sales/routes.py`, `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`
  目标:
  1. 保持 `spec.md` 中 FR-033/FR-034/FR-035 的作废状态机约束：审批驳回订单不得再次进入待作废审批。
  2. 不修改 `order_state_machine.py`、`void_request_service.py`、销售详情页或 HTTP contract 来支持 `VOID_REJECTED -> PENDING_VOID`。
  3. 由 T248 补齐或保留“驳回后再次提交被拒绝”的回归测试。
  4. 如后续产品重新提出该能力，必须先重新走 `plan -> tasks -> implement` 并显式修订规格；本 Phase 不实施。
  验收标准: T264 作为跳过记录完成；实现阶段不得把驳回后重提作为待办或改进项执行。

- [X] T265 [US4] Isolate and document session `staff_role` maintenance fallback in `app/__init__.py` and `app/utils/security.py`
  模块: `App Core / Session Maintenance`
  输入依赖: `T248`
  涉及文件或模块: `app/__init__.py`, `app/utils/security.py`, `app/policies/rbac.py`, `app/services/help_service.py`
  目标:
  1. 明确正常鉴权只依赖 `g.current_staff.staff_auth`，不读取 session role。
  2. 将维护模式数据库维护页使用 session role 的逻辑封装为命名 helper 或添加短注释，说明仅用于数据库不可用时展示维护页。
  3. 若移除 session role 存储，必须提供等价维护模式访问能力；否则保留存储但限制使用范围。
  4. 增加测试防止未来把 session role 当作正常 RBAC 来源。
  验收标准: T248 中 session role 维护性断言通过；安全边界更清楚。

### Phase 25-4: 文档、HelpDoc 与回归验收 (Priority: P1)

- [X] T266 [P] Sync Phase 25 behavior into `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, and `sql/004_helpdoc_seed.sql`
  模块: `Docs / Phase 25 Contract Sync`
  输入依赖: `T250-T263`, `T265`
  涉及文件或模块: `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, `specs/001-supermarket-system/quickstart.md`, `sql/004_helpdoc_seed.sql`, `tmp/业务可达性分析报告.md`
  目标:
  1. 同步销售报表半开区间、促销 JSON 秒级输出、入库预览归档拒绝、备份唯一命名、会员搜索防枚举的最终契约。
  2. 对 POS 快速 FEFO 添加、清空购物车、小票展示、追溯状态标签、货架转移文案、HelpDoc 兜底说明补充用户可见帮助。
  3. 明确记录 T264 已因宪法和现有规格约束跳过；规格和契约继续声明审批驳回订单不得再次提交作废申请。
  4. 不重新引入剔除项 L2/L3/L4/L5/L11。
  验收标准: 文档与实现一致；HelpDoc seed 重复执行仍幂等。
  完成记录: 2026-05-20 已同步 `spec.md`、`contracts/http-interface.md`、`quickstart.md`、`sql/004_helpdoc_seed.sql` 和 `tmp/业务可达性分析报告.md`。规格新增 Phase 25 收口说明、POS 默认 FEFO 快速添加、清空购物车保留会员、会员搜索防枚举、追溯状态标签、HelpDoc 友好兜底、备份文件名同秒唯一和 T264 跳过决策；HTTP 契约同步入库预览拒绝归档批次、货架分页、POS/小票、HelpDoc 和数据库维护边界；HelpDoc seed 仅更新 `MERGE ... HOLDLOCK` upsert 文案，重复执行仍幂等；L2/L3/L4/L5/L11 未重新写回缺陷或实现范围。

- [X] T267 Phase 25 focused automated regression for `tests/contract/`, `tests/integration/`, and `tests/unit/`
  模块: `Validation / Phase 25 Focused`
  输入依赖: `T240-T266`
  涉及文件或模块: `tests/contract/test_reporting_system_contract.py`, `tests/contract/test_promotion_pages_contract.py`, `tests/contract/test_inventory_contract.py`, `tests/contract/test_member_pages_contract.py`, `tests/contract/test_pos_contract.py`, `tests/contract/test_sales_contract.py`, `tests/integration/test_reporting_system_flow.py`, `tests/unit/test_alert_service.py`, `tests/unit/test_staff_service.py`, `tests/unit/test_datetime_formatting.py`, `tests/unit/test_order_state_machine.py`
  目标:
  1. 运行本 Phase 新增和修改的聚焦测试。
  2. 对失败项区分“Phase 25 回归失败”和“既存环境/SQL Server 不可用”。
  3. 修复所有 Phase 25 引入的失败，不在本任务中处理无关旧失败。
  验收标准: Phase 25 聚焦测试全部通过，结果记录到本任务完成记录中。
  完成记录: 2026-05-20 已运行 Phase 25 聚焦回归：
  `.\.venv\Scripts\python.exe -m pytest tests/integration/test_reporting_system_flow.py tests/contract/test_promotion_pages_contract.py tests/contract/test_inventory_contract.py tests/contract/test_member_pages_contract.py tests/unit/test_alert_service.py tests/contract/test_pos_contract.py tests/contract/test_reporting_system_contract.py tests/unit/test_staff_service.py tests/unit/test_order_state_machine.py tests/contract/test_sales_contract.py tests/unit/test_datetime_formatting.py`
  结果: `124 passed`。无 Phase 25 回归失败。

- [X] T268 Phase 25 full relevant regression and lint for `tests/` and `app/`
  模块: `Validation / Phase 25 Full`
  输入依赖: `T267`
  涉及文件或模块: `tests/contract/`, `tests/integration/`, `tests/unit/`, `app/`
  目标:
  1. 运行 `.venv\Scripts\python.exe -m pytest tests\contract tests\integration tests\unit` 或当前环境等价命令。
  2. 运行 `.venv\Scripts\python.exe -m ruff check .`。
  3. 如 SQL Server 相关测试需要真实数据库，按现有项目约定记录跳过或环境缺失原因。
  4. 确认 Phase 22/23 的时间格式、预警导出、报表导出和 HelpDoc 行为不回退。
  验收标准: 自动化回归和 lint 通过；任何未执行项都有明确环境原因。
  完成记录: 2026-05-20 已运行相关全量回归：
  `.\.venv\Scripts\python.exe -m pytest tests\contract tests\integration tests\unit`
  结果: `266 passed, 11 skipped`。11 个跳过项均来自 `tests\integration\test_schema_migration.py` 的 SQL Server migration smoke，原因是当前环境未提供 `PHASE22_MSSQL_URL` 或 mssql `DATABASE_URL`。已运行 `.\.venv\Scripts\python.exe -m ruff check .`，结果 `All checks passed!`。Phase 22/23 时间格式、预警导出、报表导出和 HelpDoc 回归包含在上述测试集中，未发现回退。

- [X] T269 Browser/manual acceptance for POS, inventory, reporting, and system maintenance recorded in `specs/001-supermarket-system/tasks.md`
  模块: `Validation / Browser Acceptance`
  输入依赖: `T268`
  涉及文件或模块: `/pos`, `/pos/checkout-result/{orderId}`, `/inventory/inbound`, `/shelf`, `/reports/sales`, `/reports/inventory`, `/alerts`, `/promotions`, `/system/database-maintenance`, `/help`
  目标:
  1. 以收银员验证：商品编号快速添加默认 FEFO 批次、候选批次人工添加、库存刷新提示、清空购物车、结账结果行小计和积分展示。
  2. 以仓储员验证：已归档批次无法通过入库预览查看；货架管理分页；货架转移文案清楚；追溯页显示批次状态。
  3. 以财务/管理员验证：销售报表结束边界、促销 JSON 时间格式、HelpDoc 友好兜底。
  4. 以管理员验证：备份文件名连续两次不重复；员工更新日志包含字段级 metadata；审批驳回订单不可再次提交作废申请。
  验收标准: 四类角色手动验收通过；发现的残留问题记录为后续任务，不混入本 Phase 已完成项。
  完成记录: 2026-05-20 已使用临时 SQLite 验收库启动本地服务 `http://127.0.0.1:5055` 并以管理员账号完成浏览器验收：
  1. `/pos` 商品编号 `PRD1` 查询后默认 FEFO 批次 `B-FEFO` 自动进入购物车，候选批次仍显示 `B-FEFO` 与 `B-LATE` 可人工添加；绑定会员后点击“清空购物车”，购物车为空、促销预览重置、会员 chip 仍保留 `Member One / 13900000001 / gold`。
  2. `/pos/checkout-result/ORD-BROWSER` 显示批次 `B-FEFO`、商品明细“行小计”和“获得积分”。
  3. `/inventory/inbound/batch-preview?batch_id=B-ARCH` 对已归档批次返回 409，响应文案为“批次 B-ARCH 不存在或已归档，无法入库预览。”；`/shelf` 显示分页控件、活跃标签和批次 `B-FEFO`。
  4. `/reports/sales` 可见销售报表和日期筛选入口，`/promotions` 可见促销数据且时间不含小数秒，`/system/database-maintenance` 可见 `.bak` 备份按钮和维护模式恢复说明。
  5. 帮助弹窗可加载数据库维护 HelpDoc；未种子模块 `/api/help/not.seeded.module` 返回友好标题“此页面帮助尚未初始化”，保留 `missingModuleName`，且不暴露 `sql/004_helpdoc_seed.sql` 或 SQL Server 技术路径。
  环境限制: 浏览器验收使用 SQLite 临时库；真实 SQL Server `.bak` 备份/恢复未在本机执行。备份同秒唯一性、员工字段级审计和审批驳回不可重提已由 T248/T253/T263/T267/T268 自动化覆盖；真实 SQL Server 备份/恢复仍需目标数据库环境按 quickstart 执行。

- [X] T270 Phase 25 closeout and report reconciliation in `tmp/业务可达性分析报告.md` and `specs/001-supermarket-system/tasks.md`
  模块: `Validation / Closeout`
  输入依赖: `T267-T269`
  涉及文件或模块: `tmp/业务可达性分析报告.md`, `specs/001-supermarket-system/tasks.md`, `docs/verification-checklist.md`（如需要）
  目标:
  1. 在本 Phase 各任务完成记录中写明测试命令、浏览器验收结果和任何环境限制。
  2. 对照 `tmp/业务可达性分析报告.md` 的“真实保留问题”“降级为改进项”“剔除项”，确认真实问题和改进项均有任务覆盖。
  3. 若某改进项被产品决定延后，记录延后原因和建议后续 Phase。
  4. 确认剔除项 L2/L3/L4/L5/L11 未被误实现或重新写入缺陷清单。
  验收标准: Phase 25 可追踪闭环完成；tasks.md、报告和验收记录之间无冲突。
  完成记录: 2026-05-20 已在 `tmp/业务可达性分析报告.md` 追加“Phase 25 实施闭环”章节，逐项映射 M1-M9、L1 和降级改进项到 T240-T270，并记录聚焦回归、相关全量回归、lint、浏览器/HTTP 验收及 SQL Server 环境限制。没有改进项被产品延后；T264 作为跳过决策保留，审批驳回订单不可再次提交作废申请。剔除项 L2/L3/L4/L5/L11 继续保持剔除结论，未被误实现或重新写入缺陷清单。`docs/verification-checklist.md` 未新增修改，当前闭环记录已在 tasks.md、quickstart 和报告中覆盖。

### Phase 25 Dependencies & Execution Notes

**Phase 内依赖**:
- T240-T249 为测试先行；T240/T241/T244/T245/T247 可并行，T242/T246 共享 `tests/contract/test_inventory_contract.py` 需串行，T243/T248/T249 共享 `tests/contract/test_reporting_system_contract.py` 需串行。
- T250-T256 修复真实保留问题，优先级最高；其中 T250/T251/T252/T253 可并行，T255 与 Phase 23 预警测试关联较强，T256 涉及仓储查询和模板。
- T257-T263 与 T265 为改进项实现；T257/T258 共享 POS 文件，应顺序执行；T263/T265 涉及管理员审计与安全边界，可与 POS/仓储改进并行。
- T264 已按产品和宪法决策跳过，不进入实现队列；T266 必须记录该决策且不得把驳回后重提写回规格或契约。
- T267-T270 为收口任务，必须在实现与文档同步完成后执行。

**与现有 Phase 的关系**:
- 与 **Phase 22**：继续遵守统一 datetime helper 和半开日期筛选要求；本 Phase 修复遗漏点。
- 与 **Phase 23**：预警服务性能收敛不得改变商品聚合、到期批次明细和 `/alerts/export` 既有验收口径。
- 与 **Phase 24**：无直接依赖；如综合种子数据已完成，可复用 006 数据做浏览器验收。
- 与 **T077/T209**：备份命名改动只增强文件名唯一性，不改变真实 SQL Server `.bak` 备份/恢复流程。
- 与 **剔除项 L2/L3/L4/L5/L11**：这些经核验不成立或证据不足，本 Phase 不为它们创建实现任务。

**建议执行顺序**: T240-T249 → T250-T256 → T257-T263 与 T265（T264 跳过）→ T266 → T267 → T268 → T269 → T270

**总任务数**: T240–T270，共 **31 个编号**；其中 T264 为已跳过决策记录，实际待实施 **30 个任务**。

---

## Phase 26: Product/Batch Shelf Boundary and Product Ordering

**Goal**: 收紧商品与批次页面的货位边界：`ShelfLocation` 只作为货架作业结果只读展示，所有货位变更统一走 `/shelf` 作业；同时在商品与批次列表“全部”状态下启用商品优先、停用商品靠后。

**Independent Test**: 以仓储员打开商品与批次新增/编辑批次页面，不出现货位选择器；直接向批次新增或编辑接口提交货位字段返回校验错误且不会修改 `ShelfLocation`；访问 `/products?status=all` 时启用商品排序早于停用商品。

- [X] T271 [US2] Update product/batch shelf boundary specs and contracts
  模块: `US2 / Product Batch Shelf Boundary`
  涉及文件或模块: `specs/001-supermarket-system/spec.md`, `specs/001-supermarket-system/contracts/http-interface.md`, `specs/001-supermarket-system/data-model.md`, `specs/001-supermarket-system/quickstart.md`, `specs/001-supermarket-system/tasks.md`
  目标: 明确批次新增/编辑不再接收或修改货位字段，商品与批次页面只读展示当前货位；记录商品列表全部状态启用优先排序。
  验收标准: 规格、契约、数据模型、快速验收步骤和任务记录一致，不再把货架位置描述为普通批次主数据编辑项。
  完成记录: 2026-05-20 已更新 `spec.md`、HTTP contract、data model、quickstart、verification checklist 和本任务记录；旧 T104-T106 中关于批次新增/编辑可维护货位的口径已追加 Phase 26 收口说明。

- [X] T272 [US2] Add failing contract/integration tests for shelf read-only and product ordering
  模块: `Tests / Product Batch Boundary`
  涉及文件或模块: `tests/contract/test_product_pages_contract.py`, `tests/integration/test_inventory_flow.py`
  目标: 先用测试固定新增/编辑批次无货位选择器、批次接口拒绝货位字段、全部商品启用优先排序。
  验收标准: 新增目标测试在当前实现下失败，失败原因分别指向排序、模板选择器和直接货位写入仍存在。
  完成记录: 2026-05-20 已新增/调整 `tests/contract/test_product_pages_contract.py` 和 `tests/integration/test_inventory_flow.py`。RED 命令：`$env:PYTHONPATH='.'; pytest tests/contract/test_product_pages_contract.py::TestProductListBatchActionButtons::test_product_list_all_status_orders_active_products_before_inactive tests/contract/test_product_pages_contract.py::TestNewBatchCreatePage::test_new_batch_page_has_batch_creation_form_fields tests/contract/test_product_pages_contract.py::TestBatchEditPage::test_batch_edit_page_allows_editing_dates_and_price_only tests/contract/test_product_pages_contract.py::TestBatchCreatePost::test_batch_create_rejects_shelf_location_fields tests/integration/test_inventory_flow.py::test_batch_edit_rejects_direct_shelf_location_change -q`，结果 5 个目标断言失败，失败原因符合预期。

- [X] T273 [US2] Implement shelf read-only behavior in product/batch module
  模块: `US2 / Product Batch Implementation`
  涉及文件或模块: `app/templates/products/batch_form.html`, `app/services/product_batch_service.py`, `app/blueprints/products/routes.py`, `app/services/help_service.py`, `sql/004_helpdoc_seed.sql`
  目标: 移除商品与批次新增/编辑中的货位选择器；批次新增/编辑接口拒绝 `shelf_location`、`shelf_area`、`shelf_number`、`shelf_level` 等货位字段；帮助文案同步说明货位需通过货架管理维护。
  验收标准: 批次新增/编辑不能绕过 `/shelf` 直接改 `ShelfLocation`，已有当前货位仍可只读展示。
  完成记录: 2026-05-20 已移除 `products/batch_form.html` 中新增/编辑批次货位选择器；`ProductBatchService` 在新增/编辑批次时拒绝货位字段并保持 `ShelfLocation` 仅由货架作业维护；产品路由不再传递货位选项；HelpDoc 默认文案和 SQL seed 已同步。

- [X] T274 [US2] Implement active-first ordering for `/products?status=all`
  模块: `US2 / Product List Ordering`
  涉及文件或模块: `app/repositories/product_repository.py`, `app/services/product_service.py`
  目标: 商品与批次列表无状态筛选或 `status=all` 时先按 `ProductStatus` 启用优先，再按商品编号稳定排序；启用/停用单独筛选保持原行为。
  验收标准: `status=all` 下启用商品早于停用商品；分页总数和关键词筛选不变。
  完成记录: 2026-05-20 已在 `ProductRepository.list_filtered()` 中对无状态筛选查询按 `ProductStatus, ProductID` 排序；指定启用/停用筛选时仍按商品编号排序。

- [X] T275 [US2] Run focused regression and lint
  模块: `Validation / Product Batch Boundary`
  输入依赖: `T271-T274`
  涉及文件或模块: `tests/contract/test_product_pages_contract.py`, `tests/integration/test_inventory_flow.py`, `app/`, `specs/`
  目标: 运行本 Phase 聚焦测试和 lint；如全量测试受环境限制，记录限制。
  验收标准: 目标测试通过，ruff 通过；任何未执行项都有明确原因。
  完成记录: 2026-05-20 已运行目标 GREEN：`$env:PYTHONPATH='.'; pytest tests/contract/test_product_pages_contract.py::TestProductListBatchActionButtons::test_product_list_all_status_orders_active_products_before_inactive tests/contract/test_product_pages_contract.py::TestNewBatchCreatePage::test_new_batch_page_has_batch_creation_form_fields tests/contract/test_product_pages_contract.py::TestBatchEditPage::test_batch_edit_page_allows_editing_dates_and_price_only tests/contract/test_product_pages_contract.py::TestBatchCreatePost::test_batch_create_defaults_stock_to_zero tests/contract/test_product_pages_contract.py::TestBatchCreatePost::test_batch_create_rejects_shelf_location_fields tests/integration/test_inventory_flow.py::test_batch_edit_rejects_direct_shelf_location_change -q`，结果 `6 passed`。已运行产品/库存聚焦回归 `pytest tests/contract/test_product_pages_contract.py tests/integration/test_inventory_flow.py -q`，结果 `56 passed`。已运行相关全量回归 `$env:PYTHONPATH='.'; pytest tests/contract tests/integration tests/unit -q`，结果 `269 passed, 11 skipped`；11 个 skip 均为 SQL Server migration smoke 缺少 `PHASE22_MSSQL_URL` 或 mssql `DATABASE_URL`。直接 `ruff check .` 与 `python -m ruff check .` 在系统 PATH/Python 下不可用，已使用项目虚拟环境运行 `.\.venv\Scripts\python.exe -m ruff check .`，结果 `All checks passed!`。

---

## Phase 27: Shelf Batch Operation Layout and Frontend Feedback

**Goal**: 将 `/shelf/{batchId}/edit` 从“批次上下文 + 三个原始 POST 表单”收口为可直接交付给仓储员使用的批次货架作业界面：批次上下文更易扫描，操作区按当前库存状态启用/禁用，提交后留在页面内给出成功或错误反馈，不改变后端库存语义。

**Investigation Basis**: 2026-05-20 只读巡检目标页 `http://127.0.0.1:5000/shelf/BAT202604300001/edit`。当前批次上下文为 `仓库 0 / 货架 48 / A-01-01 / 2026-11-16 / 可售`。页面信息架构符合 `/shelf` 列表选择批次再进入专用作业页的规格，但存在普通表单直接跳转 JSON、三个主按钮权重一致、当前货位未显式预选、动作可用性不随库存状态变化等前端体验问题。

**Accepted Layout Direction**:
1. 保留 `/shelf` 列表页“选择批次”入口和 `/shelf/{batchId}/edit` 专用作业页边界，不把动作表单重新放回列表页。
2. 作业页顶部保持返回入口、批次号、商品名称和可售状态；其下使用一条紧凑批次摘要区展示仓库库存、货架库存、当前货位、到期日，便于扫码或人工核对后立即判断可操作项。
3. 操作区仍分为上架、货架转移、下架处理三块，桌面三列、移动端纵向堆叠；每块只展示本动作必要字段，不新增营销式说明区或无关装饰。
4. 当前批次不可执行的动作应在前端弱化或禁用，并显示短原因。例如仓库库存为 0 时禁用上架；货架库存为 0 时禁用转移和下架。服务端仍保留最终库存、归档、货位和数量校验。
5. 货架转移应默认选中当前货位组件；下架数量应提示并限制到当前货架库存；上架数量应提示并限制到当前仓库库存。
6. 三个动作的按钮层级应区分风险：上架可用主按钮，转移用普通主/次按钮，下架和暂存不可售使用更谨慎的样式与文案；暂存不可售时原因必填规则继续保留。
7. 表单提交必须通过前端处理 JSON 响应，成功后显示反馈并刷新或同步批次摘要，失败时在当前页面显示错误，不让用户看到原始 JSON 页面。

**Independent Test**: 以仓储员打开两个样例批次的作业页：A 批次 `warehouse_stock=0, shelf_stock=48, shelf_location=A-01-01`，B 批次 `warehouse_stock=5, shelf_stock=0, shelf_location=None`。A 页应禁用上架、启用转移和下架、货位下拉预选 `A-01-01`、下架数量最大值为 48；B 页应启用上架、禁用转移和下架、当前货位显示未上架。三类动作提交后不跳转原始 JSON，成功和失败均在当前页面可见；桌面和移动端布局不重叠、不横向溢出。

- [X] T276 [US2] Add failing shelf edit layout and feedback contract tests
  模块: `Tests / Shelf Edit UX`
  输入依赖: `T249`, `T260`, `T275`
  涉及文件或模块: `tests/contract/test_inventory_contract.py`, `tests/integration/test_inventory_flow.py`
  目标:
  1. 覆盖 `/shelf/{batchId}/edit` 渲染批次摘要区，包含批次号、商品、仓库库存、货架库存、当前货位、到期日和状态 badge。
  2. 覆盖库存状态驱动的操作可用性：仓库库存为 0 时上架按钮禁用并显示原因；货架库存为 0 时转移和下架禁用并显示原因。
  3. 覆盖上架和下架数量输入包含 `min="1"`、`step="1"` 与当前可用库存对应的 `max`；下架目标为暂存不可售时原因字段仍会被前端标记为 required。
  4. 覆盖货架转移表单按当前 `ShelfLocation` 预选区域、货架、层位选项。
  5. 覆盖三个动作表单具备前端 JSON 提交所需的稳定选择器和统一反馈容器，例如 `data-shelf-action-form` 与 `data-shelf-feedback`。
  验收标准: 新增目标测试在当前实现下失败，失败原因分别指向缺少动作状态、缺少当前货位预选、缺少反馈容器或表单仍会直接跳转 JSON。
  完成记录: 2026-05-20 已在 `tests/contract/test_inventory_contract.py` 新增 shelf edit 页面契约测试，并在 `tests/integration/test_inventory_flow.py` 新增库存动作后的页面状态同步测试。RED 命令：`$env:PYTHONPATH='.'; .\.venv\Scripts\python.exe -m pytest tests\contract\test_inventory_contract.py::test_shelf_edit_page_renders_state_aware_layout_and_feedback_contract tests\integration\test_inventory_flow.py::test_shelf_batch_edit_page_keeps_layout_state_in_sync_with_stock_actions -q`，结果 2 个目标测试失败，失败点为缺少 `data-shelf-summary` / `data-shelf-feedback` 等 Phase 27 前端契约。

- [X] T277 [US2] Implement scan-friendly batch summary and responsive action layout in `app/templates/inventory/shelf_edit.html`
  模块: `Template / Shelf Edit Layout`
  输入依赖: `T276`
  涉及文件或模块: `app/templates/inventory/shelf_edit.html`
  目标:
  1. 将顶部批次信息整理为“标题区 + 批次摘要区”：标题区保留返回货架管理、批次号、商品和状态 badge；摘要区四项固定展示仓库库存、货架库存、当前货位、到期日。
  2. 保留三块操作区，但统一为紧凑边框表单面板，不在页面中嵌套卡片；桌面使用 `row g-3` 与 `col-lg-4`，移动端自然纵向堆叠。
  3. 每块操作区标题下只放短说明：上架说明“从仓库转入货架”，转移说明“移动当前全部货架库存位置”，下架说明“从货架转回仓库或暂存不可售”。
  4. 为每个表单增加稳定数据属性，供 JS 和测试定位；保留原有 `action`、`method`、`name` 字段，保证无 JS 时仍可提交到服务端。
  5. 增加页面级反馈区域，放在批次摘要区和操作区之间，用于显示成功、校验错误或网络错误。
  验收标准: 页面视觉层级先展示批次上下文，再展示可执行动作；移动端无表单字段重叠；既有 `T249/T260` 关于上下文和转移语义的断言不回退。
  完成记录: 2026-05-20 已重构 `app/templates/inventory/shelf_edit.html`：标题区保留返回入口、批次号、商品和状态 badge；批次摘要区增加稳定 `data-shelf-summary`；三类动作保持桌面三列/移动堆叠的紧凑边框表单面板，并增加页面级 `data-shelf-feedback`。

- [X] T278 [US2] Add state-aware action availability, quantity hints, and shelf-location defaults
  模块: `Template+Service / Shelf Edit State`
  输入依赖: `T276`, `T277`
  涉及文件或模块: `app/services/shelf_service.py`, `app/templates/inventory/shelf_edit.html`, `tests/contract/test_inventory_contract.py`
  目标:
  1. 在 `ShelfService.get_batch_context()` 的序列化结果中补充货位组件字段，例如 `shelfArea`、`shelfNumber`、`shelfLevel`；未上架批次保持空字符串。
  2. 模板根据 `warehouseStock` 是否为 0 禁用上架数量和确认按钮，并显示“仓库库存为 0，无法上架。”。
  3. 模板根据 `shelfStock` 是否为 0 禁用转移和下架控件，并显示“货架库存为 0，无法转移或下架。”。
  4. 上架数量 `max` 使用当前仓库库存，下架数量 `max` 使用当前货架库存；对应输入下方显示短提示，避免仓储员超量试错。
  5. 转移表单的区域、货架、层位下拉默认选中当前货位；未上架时保持第一个合法选项但整体禁用。
  验收标准: 前端状态与服务端最终校验一致，不能执行的动作被清楚解释；目标批次 `BAT202604300001` 的上架被禁用，转移默认显示 `A-01-01`。
  完成记录: 2026-05-20 已在 `ShelfService.get_batch_context()` 序列化中补充 `shelfArea`、`shelfNumber`、`shelfLevel`；模板按仓库/货架库存禁用不可执行动作，补充 `max` 与短提示，转移下拉默认选中当前货位。

- [X] T279 [US2] Intercept shelf action form submits and show inline JSON feedback
  模块: `Template JS / Shelf Edit Feedback`
  输入依赖: `T277`, `T278`
  涉及文件或模块: `app/templates/inventory/shelf_edit.html`
  目标:
  1. 为 `data-shelf-action-form` 添加 submit 监听，调用 `event.preventDefault()` 后使用 `fetch()` 提交 `FormData`，请求头包含 `Accept: application/json`。
  2. 提交期间禁用当前表单按钮并显示“正在处理...”；其他表单不被永久禁用。
  3. 响应成功时在 `data-shelf-feedback` 显示成功消息，并通过刷新当前 edit 页或同步返回 payload 更新仓库库存、货架库存和当前货位；优先选择能保证页面状态与数据库一致的方案。
  4. 响应失败时读取 JSON `error` 字段并在当前页面显示，不跳转到原始 JSON；网络异常显示“操作失败，请检查网络后重试。”。
  5. 保留现有暂存不可售原因 required 同步逻辑，并与新的 submit 逻辑共存。
  验收标准: 三类动作提交后用户留在批次作业页；成功、库存不足、非法货位、暂存不可售缺少原因等错误均在当前页面反馈；无 JS fallback 仍由服务端校验保护。
  完成记录: 2026-05-20 已为 `data-shelf-action-form` 增加提交拦截、`fetch(FormData)`、JSON Accept、提交中按钮文案和页面内成功/失败反馈；成功后刷新当前作业页以同步库存状态。同步修正 `app/utils/errors.py`，使普通表单携带 `Accept: application/json` 时也返回 JSON 错误。

- [X] T280 [US2] Sync shelf edit HelpDoc and manual verification notes
  模块: `Docs+Help / Shelf Edit UX`
  输入依赖: `T277-T279`
  涉及文件或模块: `app/services/help_service.py`, `sql/004_helpdoc_seed.sql`, `docs/verification-checklist.md`, `specs/001-supermarket-system/tasks.md`
  目标:
  1. HelpDoc 说明批次作业页的三类动作、当前库存决定动作可用性、货架转移为完整货架库存移动。
  2. 验收清单补充“不会跳转原始 JSON”“当前货位预选”“库存为 0 的动作禁用并说明原因”等人工核对点。
  3. 不修改后端库存模型，不新增多货位批次库存能力。
  验收标准: HelpDoc、任务计划和人工验收清单对前端行为描述一致；重复执行 HelpDoc seed 仍幂等。
  完成记录: 2026-05-20 已同步 `app/services/help_service.py`、`sql/004_helpdoc_seed.sql` 和 `docs/verification-checklist.md`：说明库存状态决定动作可用性、转移移动当前完整货架库存、当前页内显示成功/错误反馈，以及人工验收需核对不跳转原始 JSON。

- [X] T281 [US2] Run focused regression, lint, and browser acceptance for shelf edit layout
  模块: `Validation / Shelf Edit UX`
  输入依赖: `T276-T280`
  涉及文件或模块: `tests/contract/test_inventory_contract.py`, `tests/integration/test_inventory_flow.py`, `app/templates/inventory/shelf_edit.html`, `/shelf`, `/shelf/{batchId}/edit`
  目标:
  1. 运行货架相关聚焦测试：`.\.venv\Scripts\python.exe -m pytest tests/contract/test_inventory_contract.py tests/integration/test_inventory_flow.py -q`。
  2. 运行 lint：`.\.venv\Scripts\python.exe -m ruff check .`。
  3. 浏览器验收桌面宽度下 `/shelf` 进入 `/shelf/BAT202604300001/edit`，确认批次摘要、动作启用/禁用、当前货位预选和提交反馈行为。
  4. 浏览器验收移动宽度下操作区纵向堆叠且按钮、输入、说明不重叠；如 Browser viewport 不可用，记录替代截图或人工观察限制。
  5. 记录真实 SQL Server 环境限制；若只使用 SQLite 或临时库验收，明确说明。
  验收标准: 聚焦测试和 lint 通过；浏览器验收确认目标页不再暴露原始 JSON 提交体验，且布局在桌面和移动端均可用。
  完成记录: 2026-05-20 已运行 RED 后 GREEN 目标测试，并在发现浏览器原生 required 拦截暂存不可售错误反馈后补充 `novalidate` 契约断言修复。最终聚焦回归 `$env:PYTHONPATH='.'; .\.venv\Scripts\python.exe -m pytest tests\contract\test_inventory_contract.py tests\integration\test_inventory_flow.py -q` 结果 `38 passed`。Lint `.\.venv\Scripts\python.exe -m ruff check .` 结果 `All checks passed!`。相关全量 SQLite 回归 `$env:PYTHONPATH='.'; .\.venv\Scripts\python.exe -m pytest tests\contract tests\integration tests\unit -q` 结果 `272 passed, 11 skipped`；11 个 skip 均为 SQL Server migration smoke 缺少 `PHASE22_MSSQL_URL` 或 mssql `DATABASE_URL`。浏览器验收使用临时 SQLite 验收库和 `127.0.0.1:5001` 临时服务，不触碰当前 5000 端口或真实 SQL Server 数据；桌面 1280px 下确认 `BAT202604300001` 摘要显示 `仓库库存 0 / 货架库存 48 / A-01-01 / 2026-11-16`，上架禁用，转移和下架启用，转移预选 `A-01-01`，下架 `max=48`，提交暂存不可售且缺少原因时停留当前页显示 `暂存不可售必须填写原因。` 而非原始 JSON。移动 390px 下三块动作纵向堆叠，无横向溢出。截图证据保存在 `tmp/phase27_shelf_edit_desktop.png` 与 `tmp/phase27_shelf_edit_mobile.png`。

### Phase 27 Dependencies & Execution Notes

**Phase 内依赖**:
- T276 必须先执行，固定当前 UI 问题的 RED 测试。
- T277 和 T278 都改 `shelf_edit.html`，建议串行执行；T278 可能同时改 `ShelfService` 序列化。
- T279 依赖 T277 的稳定表单选择器和反馈容器。
- T280 在行为定稿后同步 HelpDoc 与验收清单。
- T281 作为收口验收，不提前执行。

**与现有 Phase 的关系**:
- 与 **T099/T249/T260**：继续保留 `/shelf` 列表选择批次、`/shelf/{batchId}/edit` 专用作业页、货架转移移动完整货架库存的既有决策。
- 与 **Phase 26**：继续保持 `ShelfLocation` 只能通过货架作业维护，商品与批次新增/编辑不重新开放货位字段。
- 与 **StockService**：本 Phase 只增强前端可用性和反馈，不放松服务端对归档批次、库存上限、货位组件、正整数数量和原因必填的最终校验。

**建议执行顺序**: T276 → T277 → T278 → T279 → T280 → T281

**总任务数**: T276-T281，共 **6 个待执行任务**。

---

## Phase 28: Full-Site Frontend UI/UX Systemization

**Goal**: 在不改变 SQL schema、不重写业务逻辑、不破坏既有后端行为的前提下，完成全站已登录页面的前端样式、布局、交互反馈、状态表达和帮助文案统一，使系统形成一致的 Bootstrap 5 后台管理体验。

**Investigation Basis**: 2026-05-20 并行只读探查覆盖规格契约、前端结构、HelpDoc 和后端接口风险。结论为：业务闭环已基本完整，当前前端主要问题是页头、筛选区、数据区、分页、空状态、表单控件、状态 badge、只读字段、操作按钮组和日期控件分散重复；`dashboard` 与 `/shelf/{batchId}/edit` 可作为精调参考，但 POS、库存预警、数据库维护等高交互页面需要保持业务边界后再小步统一。

**Scope Guardrails**:
1. SQL schema 绝对不变；不得新增、删除或迁移数据库字段、表、约束或索引。
2. 不修改核心业务规则：库存真值仍为 `WarehouseStock`、`ShelfStock`、`ShelfLocation`、`BatchStatus`；库存动作仍落到具体 `BatchID`；POS 仍只销售货架库存和正整数数量。
3. 不删除已有功能入口，不把可操作功能改成只读，不隐藏后端已返回且用户需要理解的数据。
4. 不改变 `/shelf` 列表页与 `/shelf/{batchId}/edit` 作业页边界；不把货架动作表单放回列表页。
5. 不改变 `/alerts` 商品聚合边界；普通低库存预警不展开所有普通批次，只有临期/过期批次提供批次级处理入口。
6. 不改变 POS FEFO 默认批次、候选批次人工添加、购物车 sessionStorage、清空购物车保留会员、库存刷新和结账阻断规则。
7. 不改变销售报表、库存报表、系统日志和预警导出的筛选口径；导出必须继续使用当前筛选条件。
8. 帮助入口必须继续覆盖全部已登录页面；`moduleName` 与 SQL `HelpDoc.ModuleFileName` 稳定映射。

**Accepted UI Direction**:
1. 优先新增轻量公共 CSS 与 shared template/macro，复用 Bootstrap 5，不引入新的前端框架或重依赖。
2. 全站统一页面结构：页头区、查询/筛选区、状态/摘要区、数据区、操作区、帮助提示区、分页区。
3. 统一字号、标题层级、表格密度、按钮层级、状态 badge、提示信息、空状态、错误状态、表单控件、搜索栏、筛选栏和分页。
4. 操作按钮使用水平或自适应按钮组，窄屏下自然换行，不出现拥挤、竖排、错位或遮挡。
5. 建立全站 SVG 图标系统，替换 dashboard 首字临时图标，并为页头、操作按钮、空状态、状态提示和帮助提示提供统一图标来源。
6. 高风险页面先保留结构和行为，只做安全样式对齐；公共基础稳定后再做 POS、库存预警、数据库维护、货架作业等复杂页面微调。

**Independent Test**: 分别以管理员、仓储员、收银员、财务访问 dashboard、商品与批次、批次表单、会员、员工、供应商、POS、销售、入库、报废、货架、库存预警、追溯、销售报表、库存报表、促销、系统日志和数据库维护页面。所有页面应使用统一页头、筛选/数据/操作/分页样式；dashboard 首字临时图标被语义 SVG 图标替换，后续页面可复用同一图标系统；所有原有按钮、表单、导出和帮助入口仍可用；桌面与 390px 窄屏下无严重错位；自动化契约、集成、单元测试与 lint 通过。

### Phase 28-1: UI Foundation and Regression Guardrails

- [X] T282 [P] [US4] Add failing UI contract tests for shared layout primitives and unchanged routes in `tests/contract/test_ui_system_contract.py`
  模块: `Tests / UI System Foundation`
  输入依赖: `T281`
  涉及文件或模块: `tests/contract/test_ui_system_contract.py`, `app/templates/base.html`, `app/templates/shared/`
  目标:
  1. 新增 UI 系统契约测试，固定 `static/css/ui.css` 被 `base.html` 引入。
  2. 断言 shared macro 或片段存在统一页头、分页、空状态、状态 badge、SVG icon 和只读字段/状态开关样式入口。
  3. 断言全局帮助按钮仍按当前页面 `current_help_module` 渲染，不改 `/api/help/{moduleName}` 调用方式。
  4. 断言主要页面仍包含原有关键路由入口：`/products/new`、`/members/new`、`/suppliers/new`、`/staff/new`、`/promotions/new`、`/alerts/export`、`/reports/export`、`/system/database-maintenance`。
  验收标准: 现有实现下测试应因缺少 `ui.css` 或 shared UI primitives 失败；失败不得指向业务路由缺失。

- [X] T283 [P] [US4] Add responsive and empty-state contract tests for representative pages in `tests/contract/test_ui_system_contract.py`
  模块: `Tests / Page Layout Contracts`
  输入依赖: `T282`
  涉及文件或模块: `tests/contract/test_ui_system_contract.py`, `app/templates/products/list.html`, `app/templates/members/list.html`, `app/templates/reports/sales.html`, `app/templates/inventory/shelf.html`
  目标:
  1. 覆盖主数据列表页存在统一查询区、数据区、分页区和空状态 class。
  2. 覆盖销售报表、库存报表、系统日志等查询类页面存在统一筛选卡片和导出操作位。
  3. 覆盖 `/shelf` 文案从“已上架批次数”收敛为“符合条件批次数”或等价筛选语义。
  4. 覆盖表格操作按钮容器使用统一 action group class，避免按钮松散堆叠。
  验收标准: 测试先失败，失败点集中在模板缺少统一 class 或旧文案仍存在。

- [X] T284 [US4] Create shared UI stylesheet and include it globally in `app/static/css/ui.css` and `app/templates/base.html`
  模块: `CSS / UI Foundation`
  输入依赖: `T282`
  涉及文件或模块: `app/static/css/ui.css`, `app/templates/base.html`
  目标:
  1. 新增 `ui.css`，定义 `.ui-page-header`、`.ui-filter-card`、`.ui-data-card`、`.ui-table`、`.ui-actions`、`.ui-pagination`、`.ui-empty-state`、`.ui-summary-grid`、`.ui-status-badge`、`.ui-icon`、`.system-readonly-field`、`.status-switch-card`。
  2. 样式基于 Bootstrap 5 变量和现有蓝/绿/灰状态，不引入单一重色调或大面积装饰渐变。
  3. 表格默认密度适合后台管理：紧凑但保留可读行高，数字列可使用 `.text-end`。
  4. 移动端保证查询控件、按钮组、分页和浮动帮助按钮不遮挡主要操作。
  验收标准: `ui.css` 全局生效；dashboard 和 POS 现有专用样式不被覆盖破坏。

- [X] T285 [US4] Add shared UI macros for page headers, pagination, badges, empty states, and filter actions in `app/templates/shared/ui.html`
  模块: `Templates / Shared UI`
  输入依赖: `T284`
  涉及文件或模块: `app/templates/shared/ui.html`
  目标:
  1. 新增 `page_header(title, subtitle, actions="", badge="", back_href="", back_label="返回")`。
  2. 新增 `pagination(previous_href, next_href, has_previous, has_next, label, aria_label="分页")`。
  3. 新增 `empty_state(message, colspan=None)`，支持表格空行和卡片空状态两种使用方式。
  4. 新增 `status_badge(label, variant="secondary")`，统一 `success`、`warning`、`danger`、`secondary`、`primary` 语义。
  5. 新增 `filter_actions(primary_label="筛选", reset_href=None)`，统一查询/筛选按钮和重置按钮。
  验收标准: 宏不包含业务判断，只接收调用方传入的文案、URL 和状态；模板可逐步引入而不影响现有路由。

- [X] T286 [US4] Add reusable SVG icon system and dashboard icon replacement in `app/templates/shared/icons.html`
  模块: `Templates+Assets / Shared Icons`
  输入依赖: `T284`, `T285`
  涉及文件或模块: `app/templates/shared/icons.html`, `app/static/css/ui.css`, `app/templates/dashboard.html`, `app/utils/navigation.py`, `tests/contract/test_ui_system_contract.py`
  目标:
  1. 选定 Bootstrap Icons 作为首选开源 SVG 来源，记录 MIT license 来源，优先本地化精选 SVG 或内联 symbol/macro，不引入整套 icon font 或新的重依赖。
  2. 新增统一 `icon(name, label=None, class_name="", size="1em")` 或等价 macro，保证装饰图标 `aria-hidden`、有语义图标可提供 label。
  3. 在 `ui.css` 中定义 `.ui-icon`、`.ui-icon-button`、`.ui-page-title-icon`、`.ui-empty-icon`、`.dashboard-shortcut-icon` 的尺寸、对齐和窄屏行为。
  4. 在 `app/utils/navigation.py` 为 dashboard 快捷入口透传稳定 icon key，替换 `item["label"][0]` 首字临时图标。
  5. 建立首批模块 icon map：员工/人员、供应商、POS、会员、销售订单、商品与批次、入库、报废、货架、库存预警、批次追溯、库存报表、促销、销售报表、系统日志、数据库维护。
  6. 图标语义优先表达业务对象或操作，不用纯装饰图形替代关键文字；所有原文字标题和按钮文案必须保留。
  验收标准: dashboard 不再渲染首字图标；后续页面任务可复用同一 icon key；没有网络图标依赖；缺失 icon key 时有安全 fallback 且不导致模板报错。

- [X] T287 [US4] Rename date-picker stylesheet responsibility without breaking imports in `app/static/css/sales-list.css` and `app/templates/base.html`
  模块: `CSS / Date Picker Foundation`
  输入依赖: `T284`
  涉及文件或模块: `app/static/css/sales-list.css`, `app/static/css/ui.css`, `app/templates/base.html`, `app/templates/shared/date_field.html`
  目标:
  1. 将日期控件样式职责记录到 `ui.css` 或保留兼容注释，明确 `sales-list.css` 仅为 legacy import。
  2. 不一次性删除 `sales-list.css`，避免已引入页面失效；后续页面迁移完成后再考虑清理。
  3. 确认 `shared/date_field.html` 输出的 class 与全局样式一致。
  验收标准: 所有日期控件仍可显示日历按钮和面板；现有 `sales-date-field.js` 无需改 API。

### Phase 28-2: Master Data Lists and Basic Management Pages

- [X] T288 [US4] Unify product list header, filters, product cards, batch tables, actions, and pagination in `app/templates/products/list.html`
  模块: `Template / Products List`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/products/list.html`
  目标:
  1. 使用 shared 页头和 `.ui-filter-card` 统一商品搜索、状态筛选和“显示已完结”开关。
  2. 保留“新增商品”“编辑商品”“新增批次”“编辑批次”“完结归档”“恢复活跃”入口和原有 `url_for()`。
  3. 商品卡片中的商品状态、批次状态、货位、库存数量保持可见，不隐藏后端已返回数据。
  4. 批次行操作按钮改用 `.ui-actions`，窄屏下可换行。
  5. 分页改用统一 `.ui-pagination`。
  验收标准: `tests/contract/test_product_pages_contract.py` 仍通过；`/products?status=all` 启用优先排序不回退。

- [X] T289 [P] [US4] Unify member list search, level filter, table, actions, empty state, and pagination in `app/templates/members/list.html`
  模块: `Template / Members List`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/members/list.html`
  目标:
  1. 使用统一页头、查询区、数据区和分页样式。
  2. 保留会员编号、姓名、手机号、等级、积分和编辑入口。
  3. 等级筛选不使用内联 `style="max-width: 200px;"`，改用公共 class。
  4. 空记录和无结果使用统一空状态。
  验收标准: `tests/contract/test_member_pages_contract.py` 仍通过；会员搜索和等级筛选 query 参数不变。

- [X] T290 [P] [US4] Unify supplier list role-aware header, filters, table actions, readonly badge, and pagination in `app/templates/suppliers/list.html`
  模块: `Template / Suppliers List`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/suppliers/list.html`
  目标:
  1. 使用统一页头表达管理员可维护、仓储/财务只读的角色差异。
  2. 保留非管理员“只读”状态提示和管理员“新增供应商”“编辑”“停用”入口。
  3. 状态筛选按钮统一为 segmented/filter button 风格。
  4. 表格操作按钮使用统一 `.ui-actions`。
  验收标准: 非管理员仍看不到新增/停用按钮；供应商停用表单 action 和 hidden `_method` 不变。

- [X] T291 [P] [US4] Unify staff list status filters, current-user badge, table actions, and pagination in `app/templates/staff/list.html`
  模块: `Template / Staff List`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/staff/list.html`
  目标:
  1. 使用统一页头、筛选卡片、状态筛选按钮和分页。
  2. 保留“我” badge、角色、在职状态和编辑入口。
  3. 员工状态筛选继续提交 `status` 和 `page=1`。
  验收标准: 管理员员工列表页面原有字段和路由可见；自编辑保护仍由表单页和后端控制。

- [X] T292 [US4] Run focused contract tests for master-data list pages in `tests/contract/test_ui_system_contract.py`
  模块: `Validation / Master Lists`
  输入依赖: `T288-T291`
  涉及文件或模块: `tests/contract/test_product_pages_contract.py`, `tests/contract/test_member_pages_contract.py`, `tests/contract/test_inventory_contract.py`, `tests/contract/test_ui_system_contract.py`
  目标:
  1. 运行商品、会员、供应商、员工相关契约测试。
  2. 确认所有新增/编辑/停用/恢复/分页/筛选入口仍存在。
  3. 修复仅由本 Phase 引入的模板回归。
  验收标准: 聚焦测试通过；如发现旧测试对纯样式 class 过度脆弱，只调整测试到稳定业务选择器。

### Phase 28-3: Shared Form Surfaces and Date Controls

- [X] T293 [US4] Unify product form shell, readonly generated ID, unit builder layout, and action bar in `app/templates/products/form.html`
  模块: `Template / Product Form`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/products/form.html`
  目标:
  1. 使用统一表单容器、只读编号样式和底部操作栏。
  2. 保留供应商选择、状态、商品名称、单位 builder、零售价、分类字段。
  3. 不新增任何批次、库存、货位字段。
  4. 移除重复 `.system-readonly-field` 内联 CSS，改用 `ui.css`。
  验收标准: `tests/contract/test_product_pages_contract.py` 中商品表单边界测试仍通过。

- [X] T294 [P] [US4] Unify member form shell, readonly level display, birthday date field, delete action, and action bar in `app/templates/members/form.html`
  模块: `Template / Member Form`
  输入依赖: `T284`, `T285`, `T286`, `T287`
  涉及文件或模块: `app/templates/members/form.html`, `app/templates/shared/date_field.html`
  目标:
  1. 使用统一表单容器、只读编号和只读等级样式。
  2. 将生日日期控件尽量迁移到 `shared/date_field.html`，或保证手写结构与公共样式一致。
  3. 保留编辑会员时“删除会员”按钮和原有提交 action。
  4. 不改变会员等级由积分规则集中计算的业务语义。
  验收标准: 会员表单等级规则、积分字段和删除入口测试仍通过。

- [X] T295 [P] [US4] Unify supplier form shell, status switch, readonly ID, and action bar in `app/templates/suppliers/form.html`
  模块: `Template / Supplier Form`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/suppliers/form.html`
  目标:
  1. 移除重复 `.system-readonly-field` 和 `.status-switch-card` 内联 CSS，使用 `ui.css`。
  2. 保留 checkbox switch 提交语义：隐藏停用值和 checked 启用值仍能被后端规范化。
  3. 修正编辑页中停用按钮显示条件如发现文案或样式误导，但不改变服务端停用逻辑。
  验收标准: `test_supplier_form_uses_status_switch_and_normalizes_submitted_status` 仍通过。

- [X] T296 [P] [US4] Unify staff form shell, WTForms errors, status switch, self-edit readonly state, and action bar in `app/templates/staff/form.html`
  模块: `Template / Staff Form`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/staff/form.html`
  目标:
  1. 使用统一表单容器、错误 alert、只读字段、状态开关和底部操作栏。
  2. 保留 `form.hidden_tag()`、WTForms 字段错误输出和自编辑时角色/在职状态不可改提示。
  3. 不改变密码留空保持不变的语义。
  验收标准: 员工创建、编辑、自编辑保护和审计相关测试仍通过。

- [X] T297 [US4] Extend shared date macro for required, disabled, readonly, max-date, and custom class usage in `app/templates/shared/date_field.html`
  模块: `Template / Date Field Macro`
  输入依赖: `T287`
  涉及文件或模块: `app/templates/shared/date_field.html`, `app/static/js/sales-date-field.js`
  目标:
  1. 支持 `required`、`disabled`、`readonly`、`max_date`、`placeholder`、`input_class` 参数。
  2. 保持已有调用签名兼容，避免报表和系统日志模板立即失效。
  3. 不改变 `sales-date-field.js` 的 data attribute 契约。
  验收标准: 已使用 macro 的销售报表、库存报表、系统日志日期控件仍可渲染。

- [X] T298 [US4] Migrate duplicated date picker markup in `app/templates/sales/list.html` and `app/templates/promotions/list.html` to the shared macro
  模块: `Template / Date Field Migration`
  输入依赖: `T297`
  涉及文件或模块: `app/templates/sales/list.html`, `app/templates/promotions/list.html`
  目标:
  1. 将销售列表开始/结束日期迁移到 `date_field()`，保留 `data-max-date="today"`。
  2. 将促销列表开始/结束日期迁移到 `date_field()`，保留当前 value 和查询参数。
  3. 保留销售姓名关键词、状态筛选和分页返回 query。
  4. 保留促销状态筛选、永久生效即时筛选和 `page=1` 语义。
  验收标准: 销售列表和促销列表相关契约测试仍通过；日期按钮和错误提示仍工作。

- [X] T299 [US4] Unify promotion form shell, permanent date behavior, business status controls, and form feedback in `app/templates/promotions/form.html`
  模块: `Template / Promotion Form`
  输入依赖: `T284`, `T285`, `T286`, `T297`
  涉及文件或模块: `app/templates/promotions/form.html`
  目标:
  1. 使用统一表单容器、错误 alert、只读策略编号和底部操作栏。
  2. 保留永久生效 checkbox 对结束时间 disabled/required 的前端逻辑。
  3. 保留折扣类型切换时优惠值和门槛金额的 readonly/required 逻辑。
  4. 时间输出继续到秒；不得恢复 `9999-12-31` 或小数秒。
  验收标准: 促销页面编辑入口、有限值选项、错误回显、永久生效和状态筛选测试仍通过。

- [X] T300 [US4] Unify product batch form shell, QR label panel, readonly stock display, and date controls in `app/templates/products/batch_form.html`
  模块: `Template / Product Batch Form`
  输入依赖: `T284`, `T285`, `T286`, `T297`
  涉及文件或模块: `app/templates/products/batch_form.html`
  目标:
  1. 使用统一表单容器、商品上下文摘要、只读批次号和底部操作栏。
  2. 保留新增/编辑批次时库存只读或不提交，货位只读展示且不能提交。
  3. 保留二维码折叠懒加载、缓存、批次号标注和 PNG 下载按钮。
  4. 日期控件迁移或样式对齐，不改变生产日期、到期日期和采购价字段语义。
  验收标准: 批次页面边界、二维码契约和货位拒绝测试仍通过。

- [X] T301 [US4] Run focused form and date-control regression tests in `tests/contract/test_promotion_pages_contract.py`
  模块: `Validation / Forms and Date Controls`
  输入依赖: `T293-T300`
  涉及文件或模块: `tests/contract/test_product_pages_contract.py`, `tests/contract/test_promotion_pages_contract.py`, `tests/contract/test_member_pages_contract.py`, `tests/contract/test_inventory_contract.py`, `tests/unit/test_datetime_formatting.py`
  目标:
  1. 运行主数据表单、促销表单、日期格式和批次表单相关测试。
  2. 确认日期输入仍接受项目既有 `YYYY/MM/DD` 页面输入格式。
  3. 确认所有服务端错误仍能在页面内回显。
  验收标准: 聚焦测试通过；不出现因宏迁移导致的字段 name/id 变化。

### Phase 28-4: Inventory, Sales, Reports, Promotion Detail, and System Pages

- [X] T302 [US2] Unify inbound page layout in `app/templates/inventory/inbound.html` and add inline submit feedback without changing `POST /inventory/inbound` semantics
  模块: `Template JS / Inbound UX`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/inventory/inbound.html`, `app/blueprints/inventory/routes.py`（仅在选择后端 PRG 分流时）
  目标:
  1. 使用统一页头、表单区、批次上下文摘要和反馈区。
  2. 保留商品到活跃批次筛选关系、批次预览和备注字段。
  3. 解决普通表单提交后落到 JSON 页面问题：优先前端 fetch + 页面内反馈；若改后端，只做 `Accept`/`request.is_json` 分流并保持 JSON API 原行为。
  4. 已归档批次预览失败时继续隐藏上下文，不暴露已归档批次详情。
  验收标准: 入库成功、校验失败、归档批次预览失败均在当前页面有明确反馈；库存服务语义不变。
  完成记录: 2026-05-21 已将入库页迁移到共享页头、筛选卡、批次上下文摘要和 fetch 页面内反馈；浏览器验收在临时 SQLite 服务 `http://127.0.0.1:5055` 以仓储员提交 `B001` 入库返回 `POST /inventory/inbound` 201，页面显示“入库成功”，未修改 JSON API 语义。

- [X] T303 [US2] Unify scrap page layout in `app/templates/inventory/scrap.html` and add inline submit feedback without changing `POST /inventory/scrap` semantics
  模块: `Template JS / Scrap UX`
  输入依赖: `T284`, `T285`, `T286`, `T302`
  涉及文件或模块: `app/templates/inventory/scrap.html`, `app/blueprints/inventory/routes.py`（仅在选择后端 PRG 分流时）
  目标:
  1. 使用统一页头、表单区、批次预览、反馈区和操作按钮。
  2. 保留 `batch_id` 查询参数预选活跃批次能力。
  3. 解决普通表单提交后落到 JSON 页面问题，策略与 T302 保持一致。
  4. 报废原因必填、库存位置和正整数数量仍由服务端最终校验。
  验收标准: 报废页契约测试仍通过；预选缺失/归档批次提示不回退。
  完成记录: 2026-05-21 已将报废页迁移到共享页头、表单卡、批次预检和 fetch 页面内反馈；浏览器验收以仓储员访问 `/inventory/scrap?batch_id=B001` 后提交仓库报废返回 `POST /inventory/scrap` 200，页面显示“报废成功”，服务端必填和库存校验仍保留。

- [X] T304 [US2] Unify shelf workbench list filters, status text, table density, actions, and pagination in `app/templates/inventory/shelf.html`
  模块: `Template / Shelf Workbench`
  输入依赖: `T284`, `T285`, `T286`, `T283`
  涉及文件或模块: `app/templates/inventory/shelf.html`
  目标:
  1. 使用统一页头和筛选卡片，顶部统计文案改为“符合条件批次数”或等价语义。
  2. 保留批次号、商品、区域/货架/层位、状态、显示未上架、包含已完结、排序方式和分页 query。
  3. 保留列表页只展示“选择批次”入口，不渲染上架/转移/下架表单。
  4. 表格状态 badge、批次状态 badge 和操作按钮使用公共样式。
  验收标准: `/shelf` 工作台筛选、分页和 edit 入口测试仍通过。
  完成记录: 2026-05-21 已统一货架工作台页头、筛选区、状态文案、表格密度、badge、操作入口和分页；桌面与 390px 验收均保留“选择批次”进入作业页的边界。

- [X] T305 [US2] Apply global UI polish to shelf edit without changing Phase 27 behavior in `app/templates/inventory/shelf_edit.html`
  模块: `Template / Shelf Edit Polish`
  输入依赖: `T284`, `T285`, `T286`, `T281`, `T304`
  涉及文件或模块: `app/templates/inventory/shelf_edit.html`
  目标:
  1. 将 Phase 27 已完成的批次摘要、三块动作面板、反馈区对齐到 `ui.css`。
  2. 保留 `data-shelf-summary`、`data-shelf-feedback`、`data-shelf-action-form`、`data-shelf-action-submit` 和占用提示 data 属性。
  3. 不改变 JSON fetch 提交、禁用原因、当前货位预选和 `novalidate` 行为。
  验收标准: Phase 27 货架相关契约和集成测试仍通过。
  完成记录: 2026-05-21 已将批次摘要、三块动作面板和反馈区接入共享 UI 样式；浏览器验收提交“暂存不可售”且缺少原因时仍停留当前页并显示“暂存不可售必须填写原因。”，`novalidate` 与 data 属性保留。

- [X] T306 [US3] Unify sales list and sales detail layout in `app/templates/sales/list.html` and `app/templates/sales/detail.html`
  模块: `Template / Sales Pages`
  输入依赖: `T284`, `T285`, `T286`, `T298`
  涉及文件或模块: `app/templates/sales/list.html`, `app/templates/sales/detail.html`
  目标:
  1. 销售列表使用统一页头、筛选卡、数据卡、状态 badge、操作按钮和分页。
  2. 销售详情使用统一摘要区、审批操作区、商品明细表和促销明细表。
  3. 保留返回列表时携带 query、作废申请、批准、驳回和当前状态下无操作提示。
  4. 不为审批驳回订单重新显示作废申请入口。
  验收标准: 销售契约、作废状态机和报表口径测试仍通过。
  完成记录: 2026-05-21 已统一销售列表、详情摘要、审批操作区、商品明细和促销明细样式；浏览器验收以收银员提交 `ORD-UI-001` 作废申请后订单进入待审批状态，原作废状态机未改变。

- [X] T307 [US4] Unify sales report, inventory report, and system log query pages in `app/templates/reports/sales.html`, `app/templates/reports/inventory.html`, and `app/templates/system/logs.html`
  模块: `Template / Reports and Logs`
  输入依赖: `T284`, `T285`, `T286`, `T297`
  涉及文件或模块: `app/templates/reports/sales.html`, `app/templates/reports/inventory.html`, `app/templates/system/logs.html`
  目标:
  1. 三类查询页使用统一页头、筛选卡、导出操作位、数据表和分页。
  2. 保留销售报表和库存报表当前筛选条件导出 URL。
  3. 保留仓储员库存报表无导出入口、财务/管理员可导出的 RBAC 可见性。
  4. 系统日志页不得出现备份/恢复表单。
  验收标准: 报表导出、日志导出、权限和日期半开区间测试仍通过。
  完成记录: 2026-05-21 已统一销售报表、库存报表和系统日志查询页；聚焦与全量回归覆盖导出 URL、仓储员库存报表无导出入口、系统日志页无维护表单和日期半开区间。

- [X] T308 [US4] Unify alert page UI in `app/templates/reports/alerts.html`, including recommendation chips, export help, empty state, and pagination
  模块: `Template / Alerts`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/reports/alerts.html`
  目标:
  1. 保持商品聚合主表，不回退为每批次主行。
  2. 处理建议使用统一紧凑 chip/badge，保留多建议堆叠。
  3. 到期批次摘要和展开明细继续承载临期/过期仓库/货架数量，不新增四个主表列。
  4. 导出 tooltip 补充“页面为紧凑摘要，完整风险数量字段可通过 Excel 核对”。
  5. 保留单个/多个风险批次的“去下架 / 去报废”导航。
  验收标准: `/alerts` 聚合、导出、批次级处理入口和 HelpDoc/contract 断言仍通过。
  完成记录: 2026-05-21 已统一库存预警页表格、建议 chip、导出说明、空状态和分页；桌面与 390px 截图验收保留商品聚合主表、到期批次展开和去下架/去报废导航。

- [X] T309 [US4] Unify traceability lookup and detail pages in `app/templates/reports/traceability_lookup.html` and `app/templates/reports/traceability.html`
  模块: `Template / Traceability`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/reports/traceability_lookup.html`, `app/templates/reports/traceability.html`
  目标:
  1. 查询页使用统一表单页头和大输入控件样式。
  2. 详情页摘要区补充活跃/已归档状态 badge，匹配 HelpDoc 当前描述。
  3. 生命周期表使用统一表格密度和空状态。
  4. 保留从库存报表/库存预警返回的 ref 导航。
  验收标准: 追溯状态标签测试通过；已归档批次仍可追溯。
  完成记录: 2026-05-21 已统一追溯查询与详情页，并在详情摘要补充活跃/已归档状态 badge；浏览器验收覆盖 `/traceability` 与 `/traceability/B001`，回归覆盖已归档批次仍可追溯。

- [X] T310 [US4] Unify promotion list and detail pages in `app/templates/promotions/list.html` and `app/templates/promotions/detail.html` without changing split-page boundary
  模块: `Template / Promotion Pages`
  输入依赖: `T284`, `T285`, `T286`, `T298`, `T299`
  涉及文件或模块: `app/templates/promotions/list.html`, `app/templates/promotions/detail.html`
  目标:
  1. 促销列表使用统一页头、筛选卡、状态筛选、永久生效开关、表格和空状态。
  2. 保留列表只进入详情页，不在列表页直接展开编辑表单。
  3. 促销详情使用统一详情摘要/定义列表样式，保留返回列表和编辑入口。
  4. 状态 badge 继续使用业务派生状态，不直接等同数据库 `Status`。
  验收标准: 促销拆页、状态筛选、永久生效、错误回显和 HelpDoc 映射测试仍通过。
  完成记录: 2026-05-21 已统一促销列表和详情页，继续保留列表到详情再编辑的拆页边界；浏览器验收创建永久生效策略 `DIS2026-01`，数据库记录为 `IsPermanent=1` 且 `EndTime=NULL`，派生状态和错误回显由契约覆盖。

- [X] T311 [US1] Apply restrained UI polish to POS and checkout result in `app/templates/pos/index.html` and `app/templates/pos/checkout_result.html` without changing cart behavior
  模块: `Template+CSS / POS`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/pos/index.html`, `app/templates/pos/checkout_result.html`, `app/static/css/pos.css`, `app/static/js/pos.js`
  目标:
  1. 保持 POS 专用高效率布局，只统一表格密度、按钮组、候选批次、空购物车、促销预览、会员 chip 和小票摘要样式。
  2. 如调整“查询商品”按钮文案，必须明确其会快速添加默认 FEFO 批次；不得误导为只查询不添加。
  3. 保留候选批次人工添加、一键清空购物车保留会员、库存刷新、sessionStorage 草稿和空购物车结账阻断。
  4. 小票页保留订单明细行小计、积分展示、促销结果和返回收银台入口。
  验收标准: POS contract 和 checkout integration 测试仍通过；移动端按钮不溢出。
  完成记录: 2026-05-21 已对 POS 和小票页做共享 UI 对齐，同时保留 POS 专用交互；桌面与 390px 截图覆盖 `/pos`，契约和集成回归覆盖默认 FEFO、候选批次、清空购物车、会员和结账行为。

- [X] T312 [US4] Unify database maintenance panels and high-risk action styling in `app/templates/system/database_maintenance.html` without changing maintenance semantics
  模块: `Template / Database Maintenance`
  输入依赖: `T284`, `T285`, `T286`
  涉及文件或模块: `app/templates/system/database_maintenance.html`
  目标:
  1. 使用统一页头、维护状态区、备份面板、恢复面板、结果面板和风险确认样式。
  2. 保留 `.bak` 备份、上传文件、服务器路径、恢复原因、强确认、维护模式状态和最近结果所有字段。
  3. 恢复按钮继续使用高风险 `danger` 层级，备份按钮使用 primary。
  4. 不把任何数据库维护控件放到系统日志页。
  验收标准: 数据库维护 RBAC、日志页无维护表单、备份/恢复 HTML 合同测试仍通过。
  完成记录: 2026-05-21 已统一数据库维护页状态、备份、恢复、结果和高风险操作样式；桌面与 390px 截图覆盖 `/system/database-maintenance`，真实 SQL Server `.bak` 恢复仍按既有说明在目标环境人工执行。

- [X] T313 [US4] Run focused regression for inventory, sales, reporting, POS, promotion, and system pages in `tests/contract/`
  模块: `Validation / Core Page Groups`
  输入依赖: `T302-T312`
  涉及文件或模块: `tests/contract/`, `tests/integration/`, `tests/unit/`
  目标:
  1. 运行库存、销售、POS、促销、报表、系统相关聚焦测试。
  2. 对失败项区分模板样式回归、业务行为回归和环境限制。
  3. 修复本 Phase 引入的回归，不在本任务处理无关旧失败。
  验收标准: 聚焦测试通过；所有页面功能入口仍可由测试或人工路径覆盖。
  完成记录: 2026-05-21 已运行 `$env:PYTHONPATH='.'; .\.venv\Scripts\python.exe -m pytest tests\contract\test_inventory_contract.py tests\contract\test_sales_contract.py tests\contract\test_pos_contract.py tests\contract\test_promotion_pages_contract.py tests\contract\test_reporting_system_contract.py tests\contract\test_ui_system_contract.py -q`，结果 `101 passed, 358 warnings`。

### Phase 28-5: HelpDoc, Documentation, Browser Acceptance, and Closeout

- [X] T314 [US4] Sync HelpDoc seed, default help, and visible page hints in `sql/004_helpdoc_seed.sql`, `app/services/help_service.py`, and `app/templates/help/panel.html`
  模块: `Docs+Help / UI Copy Sync`
  输入依赖: `T288-T312`
  涉及文件或模块: `sql/004_helpdoc_seed.sql`, `app/services/help_service.py`, `app/templates/help/panel.html`, `app/templates/base.html`
  目标:
  1. 修正商品列表帮助中“维护库存信息”的误导表达，改为商品状态和批次主数据维护，库存仅查看且库存动作走入库/货架/报废。
  2. 修正销售列表帮助中“自己的业务订单”的误导表达，改为按员工/会员/状态筛选订单和按权限发起或审批作废。
  3. 修正会员帮助文案，说明会员列表支持编号、姓名、手机号搜索和等级筛选；会员手机号防枚举属于收银绑定接口保护。
  4. 追溯页在 T309 补状态 badge 后保留 HelpDoc “活跃或已归档状态”描述。
  5. 预警导出帮助同步“页面紧凑摘要、Excel 完整风险数量字段”。
  6. 将帮助面板用户可见 badge 从“SQL 已覆盖 / SQL 缺失”调整为更业务化的“帮助已更新 / 帮助待补充”，但保留 `hasSqlHelpDoc` 和 `missingModuleName` 数据用于验收定位。
  验收标准: HelpDoc fallback 仍友好；SQL seed 重复执行仍幂等；不暴露技术路径给普通用户。
  完成记录: 2026-05-21 已同步 HelpDoc seed、默认帮助和帮助面板 badge，用户可见状态改为“帮助已更新 / 帮助待补充”，同时保留 `hasSqlHelpDoc` 与 `missingModuleName` 用于验收定位。

- [X] T315 [US4] Update verification checklist and quickstart manual UI acceptance paths in `docs/verification-checklist.md` and `specs/001-supermarket-system/quickstart.md`
  模块: `Docs / Manual Verification`
  输入依赖: `T314`
  涉及文件或模块: `docs/verification-checklist.md`, `specs/001-supermarket-system/quickstart.md`, `specs/001-supermarket-system/tasks.md`
  目标:
  1. 增加全站 UI 验收路径：管理员、仓储员、收银员、财务分别访问各自主要页面。
  2. 记录桌面和 390px 窄屏核对点：页头、筛选区、表格、操作按钮、分页、帮助按钮不重叠。
  3. 移除或标记旧促销永久生效文档冲突，确保验收口径使用 `IsPermanent=1` 且 `EndTime=NULL`。
  4. 保留真实 SQL Server `.bak` 备份/恢复需要目标环境执行的限制说明。
  验收标准: 文档与当前规格、契约和页面行为一致。
  完成记录: 2026-05-21 已更新 `docs/verification-checklist.md` 与 `specs/001-supermarket-system/quickstart.md`，记录管理员、仓储员、收银员、财务的全站 UI 验收路径、桌面与 390px 核对点、当前促销永久生效口径和真实 SQL Server `.bak` 验收限制。

- [X] T316 [US4] Run full automated regression and lint after full-site UI changes in `tests/contract/`, `tests/integration/`, and `tests/unit/`
  模块: `Validation / Full Regression`
  输入依赖: `T313-T315`
  涉及文件或模块: `tests/contract/`, `tests/integration/`, `tests/unit/`, `app/`, `specs/`, `docs/`
  目标:
  1. 运行 `$env:PYTHONPATH='.'; .\.venv\Scripts\python.exe -m pytest tests\contract tests\integration tests\unit -q`。
  2. 运行 `.\.venv\Scripts\python.exe -m ruff check .`。
  3. 如 SQL Server migration smoke 因缺少 `PHASE22_MSSQL_URL` 或 mssql `DATABASE_URL` 跳过，按既有项目格式记录。
  4. 确认 Phase 22-27 的时间格式、预警导出、报表导出、HelpDoc、货架作业、商品批次边界和 POS 行为不回退。
  验收标准: 自动化回归和 lint 通过；任何跳过项都有明确环境原因。
  完成记录: 2026-05-21 已运行 `$env:PYTHONPATH='.'; .\.venv\Scripts\python.exe -m pytest tests\contract tests\integration tests\unit -q`，结果 `282 passed, 11 skipped, 603 warnings`；11 个 skip 均为 SQL Server migration smoke 缺少 `PHASE22_MSSQL_URL` 或 mssql `DATABASE_URL`。已运行 `.\.venv\Scripts\python.exe -m ruff check .`，结果 `All checks passed!`。

- [X] T317 [US4] Perform browser/manual acceptance across all logged-in page groups and record evidence for `/dashboard`, `/products`, `/pos`, `/alerts`, and `/system/database-maintenance`
  模块: `Validation / Browser Acceptance`
  输入依赖: `T316`
  涉及文件或模块: `/dashboard`, `/products`, `/products/new`, `/products/{productId}/batches/new`, `/members`, `/members/new`, `/staff`, `/suppliers`, `/pos`, `/sales`, `/inventory/inbound`, `/inventory/scrap`, `/shelf`, `/shelf/{batchId}/edit`, `/alerts`, `/traceability`, `/reports/sales`, `/reports/inventory`, `/promotions`, `/system/logs`, `/system/database-maintenance`
  目标:
  1. 使用临时 SQLite 验收库或可用 SQL Server 环境启动本地服务，记录使用环境。
  2. 桌面宽度核对全部页面：页头、查询区、数据区、操作区、状态区、帮助入口、分页和导出入口。
  3. 390px 窄屏核对代表页面：主数据列表、商品批次表单、POS、货架作业、库存预警、销售报表、数据库维护。
  4. 验证关键表单仍可提交或由页面内反馈处理：入库、报废、货架动作、促销保存、会员保存、销售作废申请。
  5. 验证所有帮助按钮可打开并加载当前 `moduleName` 内容。
  验收标准: 主要页面无严重错位、重叠或按钮不可达；发现的问题记录为待修复任务或在本 Phase 内修复。
  完成记录: 2026-05-21 已使用临时 SQLite 验收库 `.tmp/phase28_browser.sqlite3` 和本地服务 `http://127.0.0.1:5055` 验收，账号覆盖 `admin`、`warehouse`、`cashier`、`finance`（密码 `password123`）。桌面访问 `/dashboard`、`/products`、`/products/new`、`/products/PRD1/batches/new`、`/members`、`/members/new`、`/staff`、`/suppliers`、`/pos`、`/pos/checkout-result/ORD-UI-001`、`/sales`、`/sales/ORD-UI-001`、`/inventory/inbound`、`/inventory/scrap?batch_id=B001`、`/shelf`、`/shelf/B001/edit`、`/alerts`、`/traceability`、`/traceability/B001`、`/reports/sales`、`/reports/inventory`、`/promotions`、`/promotions/PROMO-UI`、`/promotions/new`、`/system/logs`、`/system/database-maintenance` 均返回 200，帮助 API 可按当前 `moduleName` 返回面板内容。390px 截图覆盖主数据列表、商品批次表单、POS、货架作业、库存预警、销售报表和数据库维护；截图证据保存在 `.tmp/phase28_acceptance/`。关键表单验收：入库 `POST /inventory/inbound` 201、报废 `POST /inventory/scrap` 200、货架暂存不可售缺少原因 `POST /shelf/remove` 400 且页面内反馈、促销创建跳转 `/promotions/DIS2026-01` 且 `IsPermanent=1/EndTime=NULL`、会员创建跳转 `/members`、销售作废申请使 `ORD-UI-001` 进入待审批状态。浏览器中外部 Bootstrap CDN 会拖慢自动化脚本；表单提交验收使用 Playwright 本地 stub 仅替代 Bootstrap 静态资源，不替代应用业务接口。

- [X] T318 [US4] Phase 28 closeout and task reconciliation in `specs/001-supermarket-system/tasks.md`
  模块: `Validation / Phase 28 Closeout`
  输入依赖: `T316-T317`
  涉及文件或模块: `specs/001-supermarket-system/tasks.md`, `tmp/业务可达性分析报告.md`（如需要）
  目标:
  1. 在 T316 和 T317 完成记录中写明测试命令、结果、浏览器验收 URL、角色和环境限制。
  2. 对照本 Phase 的所有页面范围，确认没有遗漏已登录页面。
  3. 记录没有修改 SQL schema、没有修改核心业务规则、没有删除功能入口、没有将可操作功能改成只读。
  4. 若存在因风险过高延后的视觉项，明确延后原因和后续 Phase 建议。
  验收标准: Phase 28 可追踪闭环完成；tasks.md、HelpDoc、验证清单和实际页面行为无冲突。
  完成记录: 2026-05-21 已对 T302-T318 完成勾选和记录；本 Phase 未修改 SQL schema，未修改核心业务规则，未删除功能入口，未将可操作功能改为只读。真实 SQL Server `.bak` 备份/恢复仍属于目标 SQL Server 环境人工验收范围；本次 UI 收口没有登记新的延后视觉项。可选 `speckit.git.commit` pre/post hook 已发现但未自动执行。

### Phase 28 Dependencies & Execution Notes

**Phase 内依赖**:
- T282-T283 必须先执行，用失败测试固定公共 UI 与代表页面契约。
- T284-T287 是公共基础，阻塞多数模板改造。
- T288-T291 可在 T284-T286 后并行，但 T288 涉及商品/批次入口，应优先执行并保留产品契约测试。
- T293-T296 可并行；T297 必须早于 T298-T300。
- T302-T305 共享库存模板和可能的 inventory route 小适配，建议串行执行。
- T306-T312 分属销售、报表、预警、追溯、促销、POS、系统维护，可在公共基础完成后并行推进。
- T314 必须在页面文案稳定后执行；T315-T318 为收口任务，不提前执行。

**与现有 Phase 的关系**:
- 与 **Phase 22**：继续遵守 datetime helper、页面/JSON/Excel 时间格式和销售半开日期筛选。
- 与 **Phase 23**：继续保持库存预警商品聚合、到期批次处理入口和 `/alerts/export` 独立导出边界。
- 与 **Phase 25**：保留 POS 默认 FEFO、清空购物车保留会员、HelpDoc 友好兜底、备份文件名唯一和审批驳回不可重提。
- 与 **Phase 26**：商品与批次表单不得重新引入货位或库存可提交字段。
- 与 **Phase 27**：货架作业页保留页面内 JSON 反馈、库存驱动禁用和当前货位预选。

**建议执行顺序**:
T282-T283 → T284-T287 → T288-T292 → T293-T301 → T302-T313 → T314-T315 → T316 → T317 → T318

**Parallel Opportunities**:
- T289/T290/T291 可并行。
- T294/T295/T296 可并行。
- T306/T307/T308/T309/T310/T311/T312 可在公共基础完成后并行，但各任务必须保持文件写入范围互不重叠。

**总任务数**: T282-T318，共 **37 个待执行任务**。

## Phase 29: Search Input UI Consolidation

**Purpose**: 在不重写 Git 历史、不重新做完整 spec、不重构所有表单 input 的前提下，统一列表页/筛选区文本搜索输入框 UI，并通过新增修复提交收口 Phase 28 后遗留的搜索图标与清空按钮实现差异。

**Scope**:
- 统一列表页/筛选区中承担文本搜索或文本筛选职责的输入框，优先覆盖 `products/list`、`suppliers/list`、`members/list`、`promotions/list`、`reports/inventory`、`sales/list`。
- 保留大号和小号两种搜索输入框 variant；页面只声明 variant，不复制一套图标、清空按钮和 JS。
- 搜索图标使用 `shared/icons.html` 中的灰色 SVG `search` 图标；清空按钮统一为真实 `button type="button"`，显示灰色 `×`，有 `aria-label`，hover 时为 pointer。
- 清空按钮只清空当前 wrapper 内的 input，不刷新、不提交、不影响其它分类、状态、日期、等级、归档等筛选控件。
- 搜索动作只修改当前搜索框对应的 query 参数，保留 URL 中已有的其它筛选参数，删除 `page` 参数，不主动读取或提交同表单中其它控件尚未应用的新值。
- 可选审计 `inventory/shelf`、`reports/sales`、`system/logs`、traceability 查询页；这些页面可复用视觉组件，但仅允许按已批准约束调整 `reports/sales` 员工号/批次号和 `system/logs` 操作员为部分编号模糊匹配，其他后端搜索语义不得被误改。

**Non-Goals**:
- 不修改 SQL schema，不改 RBAC，不改库存、销售、会员、促销业务逻辑。
- 不改变后端查询语义，除已批准的 `reports/sales` 员工号/批次号和 `system/logs` 操作员改为部分编号模糊匹配外，原本模糊搜索的仍保持模糊，原本精确筛选的仍保持精确。
- 不引入大型前端框架，不把所有普通文本输入框都改造成搜索组件。

- [X] T319 [P] Add focused search input UI contract tests in `tests/contract/test_ui_system_contract.py`
  模块: `Tests / Search Input UI`
  涉及文件或模块: `tests/contract/test_ui_system_contract.py`
  目标:
  1. 覆盖公共搜索输入框 macro、灰色 SVG 搜索图标、大号/小号 variant、真实清空按钮、`type="button"`、`aria-label` 和 pointer cursor 样式。
  2. 覆盖清空按钮使用 data 属性绑定当前 wrapper，不依赖浏览器原生 `::-webkit-search-cancel-button` 作为主实现。
  3. 覆盖页面模板不再复制多段内联清空脚本，公共 JS 支持同页多个搜索输入框。
  验收标准: 当前混合实现下测试应能暴露重复 DOM/JS 或原生清空按钮依赖；失败不得指向业务路由或后端查询缺失。

- [X] T320 Add shared search input macro in `app/templates/shared/ui.html`
  模块: `Templates / Shared Search Macro`
  输入依赖: `T319`
  涉及文件或模块: `app/templates/shared/ui.html`, `app/templates/shared/icons.html`
  目标:
  1. 新增可复用搜索输入框 macro，统一渲染 wrapper、label/input、搜索图标、清空按钮和 data 属性。
  2. 支持 `lg` 与 `sm` 两种 size variant，命名、尺寸和 DOM 结构保持一致。
  3. 清空按钮必须是 `button type="button"`，显示灰色 `×`，并由调用方传入或生成明确 `aria-label`。
  4. 搜索图标复用 `icons.icon("search")`，保持灰色视觉和装饰/按钮语义清晰。
  验收标准: 各页面可以只声明 id、name、value、placeholder、label 和 size variant，不再手写 SVG 图标或清空按钮结构。

- [X] T321 Add shared search input CSS and JS in `app/static/css/ui.css`, `app/static/js/ui-search.js`, and `app/templates/base.html`
  模块: `CSS+JS / Shared Search Behavior`
  输入依赖: `T320`
  涉及文件或模块: `app/static/css/ui.css`, `app/static/js/ui-search.js`, `app/templates/base.html`
  目标:
  1. 将搜索图标、清空按钮、输入框右侧 padding、lg/sm 尺寸和 hover cursor 收敛到公共 CSS。
  2. 公共 JS 负责清空当前 wrapper 内 input、同步清空按钮可见性和 `has-clear` 状态，不触发表单提交或页面刷新。
  3. 公共 JS 负责搜索动作：只更新当前 input 对应 query 参数，保留 URL 既有其它筛选参数，删除 `page`，不读取同表单其它控件尚未应用的新值。
  4. 移除对浏览器原生 search cancel 伪元素作为主清空按钮的依赖，避免跨浏览器和无障碍差异。
  验收标准: 同一页面存在多个搜索输入框时，清空和搜索动作都只作用于当前 wrapper；无大型前端框架依赖。

- [X] T322 Migrate large master-data search fields in `app/templates/products/list.html`, `app/templates/suppliers/list.html`, and `app/templates/members/list.html`
  模块: `Templates / Master Data Lists`
  输入依赖: `T321`
  涉及文件或模块: `app/templates/products/list.html`, `app/templates/suppliers/list.html`, `app/templates/members/list.html`
  目标:
  1. 商品、供应商、会员列表搜索框改用共享 macro 的大号 variant。
  2. 保留原有 `q` 参数、分页链接、状态/等级/归档筛选参数和当前业务查询口径。
  3. 清空搜索只清空当前搜索框，不提交、不清空状态、等级或归档筛选。
  4. 搜索动作只更新 `q` 并删除 `page`，保留 URL 中已有状态、等级、归档等筛选参数。
  验收标准: 商品、供应商、会员列表 contract 测试仍通过；模糊搜索字段和分页保留当前语义。

- [X] T323 Migrate small filter-row search fields in `app/templates/promotions/list.html`, `app/templates/reports/inventory.html`, and `app/templates/sales/list.html`
  模块: `Templates / Operational Search Filters`
  输入依赖: `T321`
  涉及文件或模块: `app/templates/promotions/list.html`, `app/templates/reports/inventory.html`, `app/templates/sales/list.html`
  目标:
  1. 促销关键词、库存报表批次号、销售列表员工编号/姓名关键词改用共享 macro 的小号 variant。
  2. 保留促销日期、状态、永久生效筛选；库存报表商品、供应商、日期、状态、归档筛选；销售日期和订单状态筛选。
  3. 清空任一搜索框只清空当前输入框，不提交、不影响其它筛选。
  4. 搜索动作只更新当前输入框对应 query 参数并删除 `page`，不主动读取或提交同表单里其它尚未应用的新值。
  验收标准: 促销、库存报表、销售列表现有查询和分页测试仍通过；后端模糊/精确查询语义不变。

- [X] T324 Audit optional text filter adoption in `app/templates/inventory/shelf.html`, `app/templates/reports/sales.html`, `app/templates/system/logs.html`, and traceability query templates
  模块: `Templates / Optional Filter Audit`
  输入依赖: `T321`
  涉及文件或模块: `app/templates/inventory/shelf.html`, `app/templates/reports/sales.html`, `app/templates/system/logs.html`, `app/templates/reports/traceability_lookup.html`, `app/templates/reports/traceability.html`
  目标:
  1. 审计这些页面是否应复用共享搜索视觉组件，或仅保留普通文本输入。
  2. `inventory/shelf` 批次号若迁移，必须继续保持现有模糊筛选语义。
  3. `reports/sales` 员工号/批次号和 `system/logs` 操作员按本次约束支持部分编号模糊匹配；traceability 批次查询不得被误改为新的模糊搜索语义。
  4. 若某页面不迁移，应在任务完成记录中写明原因，避免后续误判为遗漏。
  验收标准: 可选页面的视觉复用和业务语义边界清晰；除已批准的报表/日志部分编号模糊匹配外，不修改后端查询、RBAC 或 SQL schema。

- [X] T325 Run focused regression, lint, and search UI closeout verification
  模块: `Validation / Search Input Closeout`
  输入依赖: `T319-T324`
  涉及文件或模块: `tests/contract/test_ui_system_contract.py`, `tests/contract/test_inventory_contract.py`, `tests/contract/test_sales_contract.py`, `tests/contract/test_reporting_system_contract.py`, `tests/contract/test_promotion_pages_contract.py`, `app/`, `specs/001-supermarket-system/tasks.md`
  目标:
  1. 运行搜索 UI contract 测试和受影响页面的聚焦业务 contract 测试。
  2. 运行 `ruff check .`。
  3. 验证清空按钮不提交、不刷新、不影响其它筛选；搜索动作保留 URL 其它筛选参数并删除 `page`。
  4. 记录本 Phase 未修改 SQL schema、未修改 RBAC、未修改库存/销售/会员/促销业务逻辑；除已批准的 `/reports/sales` 员工号/批次号与 `/system/logs` 操作员部分编号模糊匹配外，未改变后端查询语义。
  验收标准: 聚焦测试和 lint 通过；如存在环境性跳过或非本 Phase 旧失败，按项目既有格式记录。

**Phase 29 Dependencies & Execution Notes**:
- T319 先执行，用失败测试固定统一搜索输入框契约。
- T320-T321 是公共基础，阻塞页面迁移。
- T322 与 T323 可在 T321 后分组推进，但同一模板文件不可并行写入。
- T324 是审计任务，仅允许本次批准的 `reports/sales` 员工号/批次号和 `system/logs` 操作员改为部分编号模糊匹配，不得把其他精确筛选误改为模糊搜索。
- T325 为收口验证任务，不提前执行。

**总任务数**: T319-T325，共 **7 个待执行任务**。
