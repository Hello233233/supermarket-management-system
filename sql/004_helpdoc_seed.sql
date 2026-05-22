SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_ID(N'SupermarketDB') IS NULL
BEGIN
    RAISERROR(N'SupermarketDB does not exist. Run sql/001_core_schema.sql before sql/004_helpdoc_seed.sql.', 16, 1);
    RETURN;
END;

USE SupermarketDB;

IF OBJECT_ID(N'dbo.HelpDoc', N'U') IS NULL
BEGIN
    RAISERROR(N'HelpDoc table does not exist. Run sql/001_core_schema.sql before sql/004_helpdoc_seed.sql.', 16, 1);
    RETURN;
END;

DECLARE @HelpDoc TABLE (
    ModuleFileName NVARCHAR(255) NOT NULL PRIMARY KEY,
    HelpTitle NVARCHAR(120) NOT NULL,
    HelpContent NVARCHAR(MAX) NOT NULL
);

INSERT INTO @HelpDoc (ModuleFileName, HelpTitle, HelpContent)
VALUES
    (
        N'dashboard',
        N'工作台帮助',
        N'工作台顶部展示当前角色身份与关键业务指标，帮助快速掌握运营状态。下方按模块分组列出可访问页面入口，点击卡片即可进入对应功能；也可通过顶部导航栏在各模块间切换。'
    ),
    (
        N'staff.list',
        N'员工管理列表帮助',
        N'员工管理列表用于管理员查看员工账号、角色、在职状态和联系方式。可按状态筛选员工，并从列表进入新增或编辑页面；权限调整和离职处理会写入系统日志。'
    ),
    (
        N'staff.form',
        N'员工表单帮助',
        N'员工表单用于新增账号或维护姓名、电话、角色、密码和在职状态。员工编号由系统生成，不能修改自己的角色或在职状态；保存前请确认角色与岗位一致。'
    ),
    (
        N'suppliers.list',
        N'供应商列表帮助',
        N'供应商列表展示公司名称、联系人、联系方式和经营状态。管理员可新增、编辑或停用供应商；仓库员和财务可用于入库前核对和报表对账。'
    ),
    (
        N'suppliers.form',
        N'供应商表单帮助',
        N'供应商表单用于维护供应商编号、公司名称、联系人、电话、地址和经营状态。已发生业务记录的供应商应停用而非物理删除，停用后不能参与新的入库。'
    ),
    (
        N'products.list',
        N'商品与批次列表帮助',
        N'商品与批次列表用于查看商品基础资料、状态、供应商和批次库存。可按商品编号、名称、分类等条件搜索，进入商品表单维护商品主信息；商品列表不是库存动作入口，库存增减、货位变更和报废必须进入入库、货架作业或报废页面完成。'
    ),
    (
        N'products.form',
        N'商品表单帮助',
        N'商品表单用于新增或编辑商品主信息，包括供应商、商品名称、规范化单位、零售价、分类和商品状态。新增批次和编辑批次请使用商品与批次列表页中的独立批次入口。'
    ),
    (
        N'products.batch.form',
        N'批次表单帮助',
        N'批次表单用于为已有商品新增批次主数据或编辑已有批次。新增批次默认仓库库存与货架库存为 0，真实到货数量请通过入库登记增加。编辑批次时批次号只读不可修改，库存和当前货位只读展示，库存与货位变更请通过入库、上架、转移、下架或报废等库存作业完成。'
    ),
    (
        N'members.list',
        N'会员列表帮助',
        N'会员列表用于管理员和收银员查看会员资料、手机号、积分和等级。列表支持按会员编号、姓名、手机号搜索，并支持按会员等级筛选；可从列表进入新增或编辑，已有消费记录的会员不可删除。收银绑定会员时请按正常频率查询，系统会对短时间重复手机号检索进行保护并记录审计。'
    ),
    (
        N'members.form',
        N'会员表单帮助',
        N'会员表单用于创建或维护会员姓名、手机号、生日、积分和等级。手机号是结账绑定会员的关键检索条件，积分变化后会员等级会按集中规则重新计算。'
    ),
    (
        N'pos.index',
        N'收银台帮助',
        N'收银台支持按商品编号或批次号添加商品、合并同批次购物车行、绑定会员、查看优惠并提交结账。按商品编号查询时可快速添加默认 FEFO 批次，也可人工选择候选批次。系统只销售货架库存，数量变更和提交前会刷新批次库存；清空购物车只清空商品行和预览，不会自动取消当前页面已绑定会员。'
    ),
    (
        N'pos.checkout_result',
        N'小票摘要帮助',
        N'小票摘要展示订单号、交易时间、收银员、会员、实收金额、商品明细、行小计、本单获得积分和命中促销。请核对订单明细中的批次号，确认销售记录落到真实 BatchID。'
    ),
    (
        N'sales.list',
        N'销售订单列表帮助',
        N'销售订单列表用于按员工、会员、状态等条件查询销售流水，也可配合时间范围缩小结果，并按当前角色权限处理作废入口。收银员只能处理有权限范围内的订单作废申请，财务可对账，管理员可进入详情审批。'
    ),
    (
        N'sales.detail',
        N'销售订单详情帮助',
        N'订单详情展示订单状态、商品批次、促销和作废动作。仅已完成订单可发起作废申请，管理员只能在待作废审批状态执行批准或驳回；审批驳回订单为终态，不能再次提交作废申请。'
    ),
    (
        N'inventory.inbound',
        N'入库登记帮助',
        N'入库登记用于按商品和活跃批次增加仓库库存，并保留供应商来源、数量和备注。已归档批次不会出现在入库选择或批次预览中。入库只影响 WarehouseStock；发现误操作时应使用入库回退保留审计痕迹。'
    ),
    (
        N'inventory.scrap',
        N'库存报废帮助',
        N'库存报废用于处理损耗、过期或确认不可再售的批次库存。请选择批次、库存位置、数量和原因；报废会扣减库存并写入结构化系统日志。'
    ),
    (
        N'inventory.shelf',
        N'货架管理帮助',
        N'货架管理用于按批次、商品、货位和可售状态筛选库存批次，并通过分页控制每次展示数量。请先在列表中核对仓库库存、货架库存、当前货位和到期日期，再通过“选择批次”进入专用批次货架作业页。'
    ),
    (
        N'inventory.shelf.edit',
        N'批次货架作业帮助',
        N'批次货架作业页用于处理单个批次的上架、货架转移、下架和暂存不可售。页面先展示仓库库存、货架库存、当前货位和到期日；当前库存会决定动作是否可用，仓库库存为 0 时不能上架，货架库存为 0 时不能转移或下架。上架会把库存从 WarehouseStock 转到 ShelfStock；货架转移会移动当前完整货架库存位置，不输入数量。需要部分移出可售范围时，请使用下架或暂存不可售。暂存不可售会把数量从 ShelfStock 移回 WarehouseStock，并在日志中记录原因、来源货位和不可售状态。提交成功或校验失败都会留在当前页显示反馈。'
    ),
    (
        N'reports.alerts',
        N'库存预警帮助',
        N'库存预警页面为紧凑摘要，按商品汇总展示仓库库存、货架库存、总库存、阈值、预警类型和处理建议。普通低库存预警只作为商品级处理提醒；临期或过期批次会提供批次级追溯、去下架和去报废入口，库存变更仍需进入对应批次作业页或报废页完成。临期和过期数量按仓库/货架拆分展示；管理员和仓库员可通过独立 alerts/export 导出 Excel，包含商品预警汇总、到期批次明细和完整风险数量字段。'
    ),
    (
        N'reports.traceability_lookup',
        N'批次追溯查询帮助',
        N'批次追溯查询用于输入 BatchID 并打开该批次生命周期。适合在预警处理、对账异常或库存争议时快速定位目标批次。'
    ),
    (
        N'reports.traceability',
        N'批次追溯详情帮助',
        N'批次追溯详情串联入库、上架、销售、下架、报废和作废回滚等生命周期活动，并在批次摘要中显示活跃或已归档状态。请核对数量、来源、目标状态、操作人和结构化元数据。'
    ),
    (
        N'reports.sales',
        N'销售报表帮助',
        N'销售报表用于管理员和财务按订单状态、员工、商品、供应商、批次和日期分析有效销售口径。员工号和批次号支持输入部分编号模糊匹配；结束日期按小于次日零点的半开区间筛选，导出 Excel 时会沿用当前筛选条件。'
    ),
    (
        N'reports.inventory',
        N'库存报表帮助',
        N'库存报表用于查看商品、供应商、批次、到期日前等筛选后的库存余额。仓库员可浏览和翻页，管理员与财务可按当前筛选条件导出 Excel。'
    ),
    (
        N'promotions.list',
        N'促销策略列表帮助',
        N'促销策略列表展示已配置策略、优惠类型、适用范围、生效时间和状态。管理员和财务可核对策略是否符合商品促销、会员折扣和整单满减的执行顺序；页面和 JSON 时间均显示到秒，不展示小数秒。'
    ),
    (
        N'promotions.detail',
        N'促销策略详情帮助',
        N'促销策略详情展示单条策略的编号、名称、优惠类型、优惠值、适用商品、会员等级、整单门槛、生效时间、状态和备注。编辑前请先核对策略边界，避免误改当前生效促销。'
    ),
    (
        N'promotions.form',
        N'促销策略表单帮助',
        N'促销策略表单用于创建或编辑折扣、满减和买赠规则。请使用有效优惠类型、会员等级、商品范围和时间区间；非法输入不得写入促销策略。'
    ),
    (
        N'system.logs',
        N'系统日志帮助',
        N'系统日志用于管理员和财务按日期、部分操作员编号和操作类型筛选审计记录，并按当前筛选条件导出日志。请通过日志核对库存、销售和审批等关键业务动作的操作人、时间和留痕内容。'
    ),
    (
        N'system.database_maintenance',
        N'数据库维护帮助',
        N'数据库维护页用于管理员生成 SQL Server .bak 备份、查看备份结果，并在受控维护模式下执行恢复演练。连续触发备份时文件名会保持唯一，避免覆盖同秒旧备份。恢复前应自动生成安全备份，恢复过程需拒绝新业务写入，成功或失败结果都应写入系统日志。'
    );

BEGIN TRANSACTION;

MERGE dbo.HelpDoc WITH (HOLDLOCK) AS target
USING @HelpDoc AS source
    ON target.ModuleFileName = source.ModuleFileName
WHEN MATCHED THEN
    UPDATE SET
        HelpTitle = source.HelpTitle,
        HelpContent = source.HelpContent
WHEN NOT MATCHED BY TARGET THEN
    INSERT (ModuleFileName, HelpTitle, HelpContent)
    VALUES (source.ModuleFileName, source.HelpTitle, source.HelpContent);

COMMIT TRANSACTION;

DECLARE @SeedCount INT;
SELECT @SeedCount = COUNT(1) FROM @HelpDoc;

PRINT N'HelpDoc seed completed: ' + CAST(@SeedCount AS NVARCHAR(10)) + N' modules upserted.';
