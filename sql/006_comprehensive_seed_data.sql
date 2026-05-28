SET NOCOUNT ON;
SET XACT_ABORT ON;

/*
    sql/006_comprehensive_seed_data.sql
    =====================================
    全覆盖种子数据脚本 - 中等量级（158行INSERT），覆盖10张核心业务表
    的全部数据库约束维度，每种约束情况2-3例。

    使用前提与注意事项:
    1. 推荐清空整个 SupermarketDB 数据库后重新执行 001→002→004→006
    2. 默认 001 和 002 已执行（表和约束已存在）
    3. 不要忘记 004！HelpDoc 不在本脚本覆盖范围内
    4. 所有日期值使用 DATEADD 相对于 GETDATE()
    5. 所有账号密码明文均为 password123

    数据量级: Staff(8) Suppliers(6) Products(17) ProductBatches(31)
              Members(12) PromotionStrategies(15) Orders(12)
              OrderDetails(27) PromotionRelations(12) SystemLogs(18)
    合计: 158 行 INSERT
    设计依据: tmp/coverage-analysis.md, tmp/design-spec.md
*/


IF DB_ID(N'SupermarketDB') IS NULL
BEGIN
    RAISERROR(N'SupermarketDB 不存在。请先执行 sql/001_core_schema.sql。', 16, 1);
    RETURN;
END;

USE SupermarketDB;

IF OBJECT_ID(N'dbo.Staff', N'U') IS NULL
   OR OBJECT_ID(N'dbo.Suppliers', N'U') IS NULL
   OR OBJECT_ID(N'dbo.Products', N'U') IS NULL
   OR OBJECT_ID(N'dbo.ProductBatches', N'U') IS NULL
   OR OBJECT_ID(N'dbo.Members', N'U') IS NULL
   OR OBJECT_ID(N'dbo.Orders', N'U') IS NULL
   OR OBJECT_ID(N'dbo.OrderDetails', N'U') IS NULL
   OR OBJECT_ID(N'dbo.PromotionStrategies', N'U') IS NULL
   OR OBJECT_ID(N'dbo.PromotionRelations', N'U') IS NULL
   OR OBJECT_ID(N'dbo.SystemLogs', N'U') IS NULL
BEGIN
    RAISERROR(N'核心表缺失。请先执行 sql/001_core_schema.sql。', 16, 1);
    RETURN;
END;


-- ============================================================
-- 日期变量声明（相对于 GETDATE() 的偏移量）
-- ============================================================
DECLARE @d0   DATE = CAST(GETDATE() AS DATE);
DECLARE @d1   DATE = DATEADD(DAY, -1,  @d0);
DECLARE @d3   DATE = DATEADD(DAY, -3,  @d0);
DECLARE @d5   DATE = DATEADD(DAY, -5,  @d0);
DECLARE @d7   DATE = DATEADD(DAY, -7,  @d0);
DECLARE @d10  DATE = DATEADD(DAY, -10, @d0);
DECLARE @d15  DATE = DATEADD(DAY, -15, @d0);
DECLARE @d20  DATE = DATEADD(DAY, -20, @d0);
DECLARE @d30  DATE = DATEADD(DAY, -30, @d0);
DECLARE @d60  DATE = DATEADD(DAY, -60, @d0);
DECLARE @d90  DATE = DATEADD(DAY, -90, @d0);
DECLARE @d180 DATE = DATEADD(DAY, -180, @d0);
DECLARE @d365 DATE = DATEADD(DAY, -365, @d0);

DECLARE @f7   DATE = DATEADD(DAY, 7,  @d0);
DECLARE @f15  DATE = DATEADD(DAY, 15, @d0);
DECLARE @f30  DATE = DATEADD(DAY, 30, @d0);
DECLARE @f60  DATE = DATEADD(DAY, 60, @d0);
DECLARE @f90  DATE = DATEADD(DAY, 90, @d0);
DECLARE @f180 DATE = DATEADD(DAY, 180, @d0);
DECLARE @f365 DATE = DATEADD(DAY, 365, @d0);


-- ============================================================
-- 密码哈希（明文 password123，Werkzeug scrypt）
-- ============================================================
DECLARE @pwd NVARCHAR(255) = N'scrypt:32768:8:1$18hZH920NgA2hOsT$39972678cd3ef9ab2d29067bf592f9d2c56d5692404ba6f8fc627d979e9028eab1f6cb858c88ae79a5902859b54862371bec0a28bf67846dca561f936b35a118';


BEGIN TRANSACTION;


-- ============================================================
-- 1. Staff（8人）— 4角色各2人, EmploymentStatus 0/1, 电话NULL
-- ============================================================

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'M1001')
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'M1001', N'张建国', 0, N'admin01',     @pwd, 1, N'13800001001');

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'M1002')
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'M1002', N'陈秀兰', 0, N'admin02',     @pwd, 0, N'13800001002');

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'M1003')
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'M1003', N'王伟强', 1, N'cashier01',   @pwd, 1, N'13800002001');

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'M1004')
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'M1004', N'李晓芳', 1, N'cashier02',   @pwd, 1, N'13800002002');

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'M1005')
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'M1005', N'赵志明', 2, N'warehouse01', @pwd, 1, N'13800003001');

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'M1006')
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'M1006', N'刘丽华', 2, N'warehouse02', @pwd, 0, NULL);

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'M1007')
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'M1007', N'孙海龙', 3, N'finance01',   @pwd, 1, N'13800005001');

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'M1008')
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'M1008', N'周雪梅', 3, N'finance02',   @pwd, 1, N'13800005002');


-- ============================================================
-- 2. Suppliers（6家）— 4 Active + 2 Disabled, 1个地址NULL
-- ============================================================

IF NOT EXISTS (SELECT 1 FROM dbo.Suppliers WHERE SupplierID = N'SUP0001')
    INSERT INTO dbo.Suppliers (SupplierID, CompanyName, ContactPerson, ContactPhone, BusinessStatus, Address)
    VALUES (N'SUP0001', N'内蒙古伊利乳业商贸有限公司', N'刘建国', N'0471-3355888',  0, N'内蒙古呼和浩特市金川开发区乳业路18号');

IF NOT EXISTS (SELECT 1 FROM dbo.Suppliers WHERE SupplierID = N'SUP0002')
    INSERT INTO dbo.Suppliers (SupplierID, CompanyName, ContactPerson, ContactPhone, BusinessStatus, Address)
    VALUES (N'SUP0002', N'上海桃李面包食品有限公司',   N'陈明辉', N'021-57891234',  0, N'上海市松江区新桥镇新格路668号');

IF NOT EXISTS (SELECT 1 FROM dbo.Suppliers WHERE SupplierID = N'SUP0003')
    INSERT INTO dbo.Suppliers (SupplierID, CompanyName, ContactPerson, ContactPhone, BusinessStatus, Address)
    VALUES (N'SUP0003', N'广东景田饮料股份有限公司',   N'黄志强', N'0752-6822888',  0, N'广东省惠州市博罗县罗阳镇景田大道1号');

IF NOT EXISTS (SELECT 1 FROM dbo.Suppliers WHERE SupplierID = N'SUP0004')
    INSERT INTO dbo.Suppliers (SupplierID, CompanyName, ContactPerson, ContactPhone, BusinessStatus, Address)
    VALUES (N'SUP0004', N'江苏恒安日化用品有限公司',   N'杨丽萍', N'0512-86665555', 0, N'江苏省苏州市昆山市玉山镇恒安路99号');

IF NOT EXISTS (SELECT 1 FROM dbo.Suppliers WHERE SupplierID = N'SUP0005')
    INSERT INTO dbo.Suppliers (SupplierID, CompanyName, ContactPerson, ContactPhone, BusinessStatus, Address)
    VALUES (N'SUP0005', N'中粮福临门粮油食品有限公司', N'吴德胜', N'010-85003888',  1, NULL);

IF NOT EXISTS (SELECT 1 FROM dbo.Suppliers WHERE SupplierID = N'SUP0006')
    INSERT INTO dbo.Suppliers (SupplierID, CompanyName, ContactPerson, ContactPhone, BusinessStatus, Address)
    VALUES (N'SUP0006', N'福建达利食品有限公司',       N'许志远', N'0595-22998888', 1, N'福建省泉州市惠安县达利工业园');


-- ============================================================
-- 3. Products（17个: 14 Active + 3 Inactive）— 8+品类, 多种Unit
-- ============================================================

DECLARE @prd_d5  NVARCHAR(8) = FORMAT(@d5,  N'yyyyMMdd');
DECLARE @prd_d3  NVARCHAR(8) = FORMAT(@d3,  N'yyyyMMdd');
DECLARE @prd_d1  NVARCHAR(8) = FORMAT(@d1,  N'yyyyMMdd');
DECLARE @prd_d15 NVARCHAR(8) = FORMAT(@d15, N'yyyyMMdd');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d5 + N'0001')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d5 + N'0001', N'SUP0001', N'伊利纯牛奶',       N'250ml/盒', 4.50,  0, N'乳制品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d5 + N'0002')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d5 + N'0002', N'SUP0001', N'伊利原味酸奶',     N'200ml/盒', 5.80,  0, N'乳制品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d5 + N'0003')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d5 + N'0003', N'SUP0002', N'桃李全麦吐司面包', N'袋',       8.80,  0, N'烘焙食品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d5 + N'0004')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d5 + N'0004', N'SUP0002', N'桃李红豆面包',     N'100g/袋',  5.50,  0, N'烘焙食品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d5 + N'0005')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d5 + N'0005', N'SUP0003', N'景田百岁山矿泉水', N'500ml/瓶', 2.00,  0, N'饮料');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d5 + N'0006')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d5 + N'0006', N'SUP0003', N'景田柠檬茶饮料',   N'1.5L/瓶',  6.50,  0, N'饮料');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d5 + N'0007')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d5 + N'0007', N'SUP0004', N'心相印抽纸',       N'30个/箱',  36.00, 0, N'日用品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d5 + N'0008')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d5 + N'0008', N'SUP0004', N'立白洗洁精',       N'瓶',       9.90,  0, N'日用品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d3 + N'0001')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d3 + N'0001', N'SUP0002', N'桃李奶香小馒头',   N'盒',       12.80, 0, N'烘焙食品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d3 + N'0002')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d3 + N'0002', N'SUP0003', N'景田纯净水',       N'瓶',       1.50,  0, N'饮料');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d3 + N'0003')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d3 + N'0003', N'SUP0001', N'伊利奶酪棒',       N'100g/盒',  19.90, 0, N'乳制品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d1 + N'0001')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d1 + N'0001', N'SUP0004', N'心相印厨房纸巾',   N'盒',       15.90, 0, N'日用品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d1 + N'0002')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d1 + N'0002', N'SUP0001', N'伊利高钙牛奶',     N'250ml/盒', 6.80,  0, N'乳制品');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d1 + N'0003')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d1 + N'0003', N'SUP0003', N'景田冰红茶',       N'500ml/瓶', 4.00,  0, N'饮料');

-- Disabled 供应商下的历史遗留商品（3个，均已下架）
IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d15 + N'0001')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d15 + N'0001', N'SUP0005', N'福临门大豆油',     N'5L/桶',    68.00, 1, N'粮油调味');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d15 + N'0002')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d15 + N'0002', N'SUP0005', N'福临门东北大米',   N'5kg/袋',   42.00, 1, N'粮油调味');

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'PRD' + @prd_d15 + N'0003')
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'PRD' + @prd_d15 + N'0003', N'SUP0006', N'达利园蛋黄派',     N'盒',       16.80, 1, N'休闲零食');



-- ============================================================
-- 4. ProductBatches（31个: 27 Active + 4 Archived）
-- ============================================================

DECLARE @bat_d20 NVARCHAR(8) = FORMAT(@d20, N'yyyyMMdd');
DECLARE @bat_d15 NVARCHAR(8) = FORMAT(@d15, N'yyyyMMdd');
DECLARE @bat_d10 NVARCHAR(8) = FORMAT(@d10, N'yyyyMMdd');
DECLARE @bat_d7  NVARCHAR(8) = FORMAT(@d7,  N'yyyyMMdd');
DECLARE @bat_d5  NVARCHAR(8) = FORMAT(@d5,  N'yyyyMMdd');
DECLARE @bat_d3  NVARCHAR(8) = FORMAT(@d3,  N'yyyyMMdd');

DECLARE @p_1  NVARCHAR(32) = N'PRD' + @prd_d5  + N'0001';
DECLARE @p_2  NVARCHAR(32) = N'PRD' + @prd_d5  + N'0002';
DECLARE @p_3  NVARCHAR(32) = N'PRD' + @prd_d5  + N'0003';
DECLARE @p_4  NVARCHAR(32) = N'PRD' + @prd_d5  + N'0004';
DECLARE @p_5  NVARCHAR(32) = N'PRD' + @prd_d5  + N'0005';
DECLARE @p_6  NVARCHAR(32) = N'PRD' + @prd_d5  + N'0006';
DECLARE @p_7  NVARCHAR(32) = N'PRD' + @prd_d5  + N'0007';
DECLARE @p_8  NVARCHAR(32) = N'PRD' + @prd_d5  + N'0008';
DECLARE @p_9  NVARCHAR(32) = N'PRD' + @prd_d3  + N'0001';
DECLARE @p_10 NVARCHAR(32) = N'PRD' + @prd_d3  + N'0002';
DECLARE @p_11 NVARCHAR(32) = N'PRD' + @prd_d3  + N'0003';
DECLARE @p_12 NVARCHAR(32) = N'PRD' + @prd_d1  + N'0001';
DECLARE @p_13 NVARCHAR(32) = N'PRD' + @prd_d1  + N'0002';
DECLARE @p_14 NVARCHAR(32) = N'PRD' + @prd_d1  + N'0003';
DECLARE @p_15 NVARCHAR(32) = N'PRD' + @prd_d15 + N'0001';
DECLARE @p_16 NVARCHAR(32) = N'PRD' + @prd_d15 + N'0002';
DECLARE @p_17 NVARCHAR(32) = N'PRD' + @prd_d15 + N'0003';

-- d20 date batches (18)
INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0001', @p_1,  @d180, @f180, 3.20, 0,   48, N'A-01-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0001');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0002', @p_1,  @d90,  @f90,  3.10, 96,  24, N'A-01-02'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0002');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0003', @p_2,  @d60,  @f30,  4.10, 40,  20, N'B-01-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0003');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0004', @p_3,  @d30,  @f15,  5.60, 15,  12, N'B-02-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0004');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0005', @p_3,  @d60,  @f60,  5.40, 30,  18, N'B-02-02'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0005');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0006', @p_4,  @d30,  @f7,   3.80, 10,  5,  N'B-03-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0006');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0007', @p_5,  @d90,  @f365, 0.90, 480, 120, N'C-01-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0007');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0008', @p_5,  @d60,  @f365, 0.88, 200, 80,  N'C-01-02'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0008');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0009', @p_6,  @d60,  @f180, 4.20, 60,  30,  N'C-02-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0009');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0010', @p_7,  @d90,  @f365, 24.00, 40, 8,   N'D-01-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0010');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0011', @p_8,  @d60,  @f365, 6.50, 80,  30,  N'D-02-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0011');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0012', @p_9,  @d20,  @f30,  8.50, 20,  10,  N'B-04-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0012');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0013', @p_10, @d30,  @f180, 0.75, 300, 60,  N'C-03-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0013');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0014', @p_11, @d60,  @f60,  12.00, 50, 15,  N'E-01-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0014');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0015', @p_12, @d30,  @f180, 10.50, 25, 8,   N'D-03-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0015');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0016', @p_13, @d90,  @f90,  4.80, 60, 0,   NULL        WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0016');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d20 + N'0017', @p_14, @d60,  @f180, 2.50, 0, 36,   N'C-04-01'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0017');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation, BatchStatus)
SELECT N'BAT' + @bat_d20 + N'0018', @p_1,  @d10,  @d0,   3.15, 0,  0,  N'A-01-03', 0 WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d20 + N'0018');

-- d15 archived batches (3)
INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation, BatchStatus)
SELECT N'BAT' + @bat_d15 + N'0001', @p_15, @d365, @d60,  45.00, 0, 0, NULL,      0 WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d15 + N'0001');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation, BatchStatus)
SELECT N'BAT' + @bat_d15 + N'0002', @p_16, @d365, @d30,  28.00, 0, 0, NULL,      0 WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d15 + N'0002');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation, BatchStatus)
SELECT N'BAT' + @bat_d15 + N'0003', @p_17, @d180, @d10,  10.50, 0, 0, N'E-05-01', 0 WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d15 + N'0003');

-- d10 date batches (3)
INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d10 + N'0001', @p_2,  @d5,   @f365, 4.20, 0,  25, N'B-01-02'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d10 + N'0001');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d10 + N'0002', @p_4,  @d7,   @f60,  3.90, 50, 0,  NULL        WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d10 + N'0002');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d10 + N'0003', @p_6,  @d7,   @d1,   4.00, 5,  3,  NULL        WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d10 + N'0003');

-- d7 date batches (3)
INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d7 + N'0001', @p_9,  @d5,   @f60,  8.60, 40, 20, N'B-04-02'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d7 + N'0001');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d7 + N'0002', @p_7,  @d7,   @d1,   23.50, 0, 2,  N'D-01-02'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d7 + N'0002');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d7 + N'0003', @p_8,  @d5,   @f90,  6.60, 100, 0, NULL        WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d7 + N'0003');

-- d5 date batches (2)
INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d5 + N'0001', @p_13, @d3,   @f180, 4.90, 30, 15, N'A-02-02'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d5 + N'0001');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d5 + N'0002', @p_14, @d3,   @d0,   2.55, 0,  0,  NULL        WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d5 + N'0002');

-- d3 date batches (2)
INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d3 + N'0001', @p_10, @d1,   @f365, 0.80, 120, 40, N'C-03-02'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d3 + N'0001');

INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
SELECT N'BAT' + @bat_d3 + N'0002', @p_12, @d1,   @f180, 10.80, 20, 7,  N'D-03-02'  WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'BAT' + @bat_d3 + N'0002');



-- ============================================================
-- 5. Members（12人）— 6等级各2人, 积分边界, 生日NULL
-- ============================================================

DECLARE @mem_d30 NVARCHAR(8) = FORMAT(@d30, N'yyyyMMdd');
DECLARE @mem_d20 NVARCHAR(8) = FORMAT(@d20, N'yyyyMMdd');
DECLARE @mem_d15 NVARCHAR(8) = FORMAT(@d15, N'yyyyMMdd');
DECLARE @mem_d10 NVARCHAR(8) = FORMAT(@d10, N'yyyyMMdd');
DECLARE @mem_d5  NVARCHAR(8) = FORMAT(@d5,  N'yyyyMMdd');
DECLARE @mem_d1  NVARCHAR(8) = FORMAT(@d1,  N'yyyyMMdd');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d30 + N'0001', N'林小明', '1998-05-15', N'13900001001', 0.00,    N'standard'  WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d30 + N'0001');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d30 + N'0002', N'黄丽华', NULL,         N'13900001002', 199.00,  N'standard'  WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d30 + N'0002');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d20 + N'0001', N'吴国栋', '1992-03-22', N'13900002001', 200.00,  N'bronze'    WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d20 + N'0001');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d20 + N'0002', N'郑美玲', '1985-11-08', N'13900002002', 350.00,  N'bronze'    WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d20 + N'0002');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d15 + N'0001', N'何志伟', NULL,         N'13900003001', 500.00,  N'silver'    WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d15 + N'0001');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d15 + N'0002', N'冯秀娟', '1990-07-30', N'13900003002', 860.50,  N'silver'    WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d15 + N'0002');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d10 + N'0001', N'陈大伟', '1988-01-12', N'13900004001', 1000.00, N'gold'      WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d10 + N'0001');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d10 + N'0002', N'马春梅', '1982-09-25', N'13900004002', 2680.00, N'gold'      WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d10 + N'0002');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d5  + N'0001', N'胡志强', '1986-06-18', N'13900005001', 3000.00, N'platinum'  WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d5  + N'0001');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d5  + N'0002', N'谢雅芬', '1979-04-03', N'13900005002', 4500.00, N'platinum'  WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d5  + N'0002');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d1  + N'0001', N'许文龙', '1975-12-28', N'13900006001', 6000.00, N'diamond'   WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d1  + N'0001');

INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
SELECT N'VIP' + @mem_d1  + N'0002', N'沈丽娟', '1980-08-14', N'13900006002', 8888.88, N'diamond'   WHERE NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'VIP' + @mem_d1  + N'0002');


-- ============================================================
-- 6. PromotionStrategies（15个）— 3类型, 永久/临时, 各时间状态
-- ============================================================

DECLARE @dis_yr NVARCHAR(4) = FORMAT(@d0, N'yyyy');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-01', N'伊利纯牛奶9折',      N'discount',  0.10, NULL,    NULL,      @d7,  @f60,  0, 1, N'discount+单品+临时+进行中',     @p_1  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-01');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-02', N'桃李面包会员95折',    N'discount',  0.05, NULL,    N'silver',  @d10, @f30,  0, 1, N'discount+等级限定+整单+临时',   NULL  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-02');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-03', N'景田饮料8折大促',     N'discount',  0.20, NULL,    NULL,      @d7,  @d1,   0, 1, N'discount+单品+已过期仍Active',    @p_5  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-03');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-04', N'钻石会员专享85折',     N'discount',  0.15, NULL,    N'diamond', @d15, @f90,  0, 1, N'discount+等级限定+进行中',        NULL  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-04');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-05', N'全场满100减10',       N'reduction', 10.00, 100.00,  NULL,      @d10, @f60,  0, 1, N'reduction+整单满减+进行中',      NULL  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-05');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-06', N'金卡会员满50减5',     N'reduction', 5.00,  50.00,   N'gold',    @d10, @f90,  0, 1, N'reduction+等级限定+进行中',       NULL  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-06');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-07', N'全场满200减30',       N'reduction', 30.00, 200.00,  NULL,      @d7,  @f30,  0, 1, N'reduction+高门槛+大折扣',         NULL  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-07');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-08', N'满30减3（已过期）',   N'reduction', 3.00,  30.00,   NULL,      @d60, @d7,   0, 1, N'reduction+低门槛+已过期',          NULL  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-08');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-09', N'伊利酸奶买赠',        N'bogo',      NULL,  0,       NULL,      @d5,  @f30,  0, 1, N'bogo+单品+临时+进行中',          @p_2  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-09');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-10', N'心相印抽纸买一送一',  N'bogo',      NULL,  0,       NULL,      @d1,  @f15,  0, 1, N'bogo+高价单品+短期',              @p_7  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-10');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-11', N'柠檬茶买二送一',      N'bogo',      NULL,  0,       NULL,      @d1,  @f60,  0, 1, N'bogo+进行中',                     @p_6  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-11');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-12', N'伊利品牌永久95折',     N'discount',  0.05, NULL,    NULL,      @d30, NULL,  1, 1, N'discount+永久+单品',              @p_1  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-12');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-13', N'白金会员永久9折',      N'discount',  0.10, NULL,    N'platinum', @d20, NULL, 1, 1, N'discount+永久+等级限定',           NULL  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-13');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-14', N'停用的满减',          N'reduction', 15.00, 150.00,  NULL,      @d10, @f60,  0, 0, N'reduction+Status=Inactive',        NULL  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-14');

INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, IsPermanent, Status, Remarks, ProductID)
SELECT N'DIS' + @dis_yr + N'-15', N'预约型国庆促销',       N'discount',  0.15, NULL,    NULL,      @f90, @f180, 0, 1, N'discount+未开始+未来促销',         NULL  WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'DIS' + @dis_yr + N'-15');



-- ============================================================
-- 7. Orders（12单）— 4状态, 散客, 促销叠加
--    金额与明细和折扣逐单验证一致
-- ============================================================

DECLARE @ord_d30 NVARCHAR(8) = FORMAT(@d30, N'yyyyMMdd');
DECLARE @ord_d20 NVARCHAR(8) = FORMAT(@d20, N'yyyyMMdd');
DECLARE @ord_d15 NVARCHAR(8) = FORMAT(@d15, N'yyyyMMdd');
DECLARE @ord_d10 NVARCHAR(8) = FORMAT(@d10, N'yyyyMMdd');
DECLARE @ord_d7  NVARCHAR(8) = FORMAT(@d7,  N'yyyyMMdd');
DECLARE @ord_d5  NVARCHAR(8) = FORMAT(@d5,  N'yyyyMMdd');
DECLARE @ord_d3  NVARCHAR(8) = FORMAT(@d3,  N'yyyyMMdd');
DECLARE @ord_d1  NVARCHAR(8) = FORMAT(@d1,  N'yyyyMMdd');

DECLARE @mem_std1 NVARCHAR(32) = N'VIP' + @mem_d30 + N'0001';
DECLARE @mem_brz1 NVARCHAR(32) = N'VIP' + @mem_d20 + N'0001';
DECLARE @mem_slv1 NVARCHAR(32) = N'VIP' + @mem_d15 + N'0001';
DECLARE @mem_gld1 NVARCHAR(32) = N'VIP' + @mem_d10 + N'0001';
DECLARE @mem_gld2 NVARCHAR(32) = N'VIP' + @mem_d10 + N'0002';
DECLARE @mem_plt1 NVARCHAR(32) = N'VIP' + @mem_d5  + N'0001';
DECLARE @mem_plt2 NVARCHAR(32) = N'VIP' + @mem_d5  + N'0002';
DECLARE @mem_dia1 NVARCHAR(32) = N'VIP' + @mem_d1  + N'0001';
DECLARE @mem_dia2 NVARCHAR(32) = N'VIP' + @mem_d1  + N'0002';

DECLARE @b_1  NVARCHAR(40) = N'BAT' + @bat_d20 + N'0001';
DECLARE @b_2  NVARCHAR(40) = N'BAT' + @bat_d20 + N'0002';
DECLARE @b_3  NVARCHAR(40) = N'BAT' + @bat_d20 + N'0003';
DECLARE @b_4  NVARCHAR(40) = N'BAT' + @bat_d20 + N'0004';
DECLARE @b_5  NVARCHAR(40) = N'BAT' + @bat_d20 + N'0005';
DECLARE @b_6  NVARCHAR(40) = N'BAT' + @bat_d20 + N'0006';
DECLARE @b_7  NVARCHAR(40) = N'BAT' + @bat_d20 + N'0007';
DECLARE @b_8  NVARCHAR(40) = N'BAT' + @bat_d20 + N'0008';
DECLARE @b_9  NVARCHAR(40) = N'BAT' + @bat_d20 + N'0009';
DECLARE @b_10 NVARCHAR(40) = N'BAT' + @bat_d20 + N'0010';
DECLARE @b_11 NVARCHAR(40) = N'BAT' + @bat_d20 + N'0011';
DECLARE @b_12 NVARCHAR(40) = N'BAT' + @bat_d20 + N'0012';
DECLARE @b_13 NVARCHAR(40) = N'BAT' + @bat_d20 + N'0013';
DECLARE @b_14 NVARCHAR(40) = N'BAT' + @bat_d20 + N'0014';
DECLARE @b_15 NVARCHAR(40) = N'BAT' + @bat_d20 + N'0015';
DECLARE @b_17 NVARCHAR(40) = N'BAT' + @bat_d20 + N'0017';

DECLARE @promo_01 NVARCHAR(32) = N'DIS' + @dis_yr + N'-01';
DECLARE @promo_02 NVARCHAR(32) = N'DIS' + @dis_yr + N'-02';
DECLARE @promo_04 NVARCHAR(32) = N'DIS' + @dis_yr + N'-04';
DECLARE @promo_05 NVARCHAR(32) = N'DIS' + @dis_yr + N'-05';
DECLARE @promo_06 NVARCHAR(32) = N'DIS' + @dis_yr + N'-06';
DECLARE @promo_08 NVARCHAR(32) = N'DIS' + @dis_yr + N'-08';
DECLARE @promo_09 NVARCHAR(32) = N'DIS' + @dis_yr + N'-09';
DECLARE @promo_12 NVARCHAR(32) = N'DIS' + @dis_yr + N'-12';
DECLARE @promo_13 NVARCHAR(32) = N'DIS' + @dis_yr + N'-13';

-- Completed: ORD{d30}0001 (3x2.00=6.00, no promo)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d30 + N'0001', N'M1003', @mem_std1, 6.00,  6.00,  CAST(@d30 AS DATETIME2), 0 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d30 + N'0001');

-- Completed: ORD{d30}0002 (2x5.80+1x8.80+1x5.50=25.90, guest)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d30 + N'0002', N'M1004', NULL,       25.90, 25.90, CAST(@d30 AS DATETIME2), 0 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d30 + N'0002');

-- Completed: ORD{d20}0001 (2x4.50+1x36.00=45.00, DIS-01 0.90 off)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d20 + N'0001', N'M1003', @mem_brz1, 45.00, 44.10, CAST(@d20 AS DATETIME2), 0 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d20 + N'0001');

-- Completed: ORD{d15}0001 (6x2+1x36+2x19.9+1x15.9=103.70, DIS-05 10.00+DIS-02 5.19 off)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d15 + N'0001', N'M1004', @mem_slv1, 103.70, 88.51, CAST(@d15 AS DATETIME2), 0 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d15 + N'0001');

-- Completed: ORD{d10}0001 (12x2+1x36+10x1.5+2x19.9=114.80, DIS-05 10.00+DIS-02 5.74 off)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d10 + N'0001', N'M1003', @mem_gld1, 114.80, 99.06, CAST(@d10 AS DATETIME2), 0 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d10 + N'0001');

-- Completed: ORD{d7}0001 (3x6.5+2x9.9=39.30, DIS-08 3.00 off, guest)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d7 + N'0001', N'M1004', NULL,       39.30, 36.30, CAST(@d7 AS DATETIME2),  0 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d7 + N'0001');

-- PendingVoid: ORD{d5}0001 (2x5.80=11.60, DIS-09 bogo 5.80 off)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d5 + N'0001', N'M1003', @mem_plt1, 11.60, 5.80,  CAST(@d5 AS DATETIME2),  1 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d5 + N'0001');

-- PendingVoid: ORD{d5}0002 (3x8.80+5x4.00=46.40, DIS-13 4.64 off)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d5 + N'0002', N'M1004', @mem_plt2, 46.40, 41.76, CAST(@d5 AS DATETIME2),  1 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d5 + N'0002');

-- Voided: ORD{d3}0001 (4x4.50+1x36.00=54.00, DIS-06 5.00 off)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d3 + N'0001', N'M1003', @mem_dia1, 54.00, 49.00, CAST(@d3 AS DATETIME2),  2 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d3 + N'0001');

-- Voided: ORD{d3}0002 (2x6.50+2x15.90+1x8.80=53.60, DIS-04 8.04 off)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d3 + N'0002', N'M1004', @mem_dia2, 53.60, 45.56, CAST(@d3 AS DATETIME2),  2 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d3 + N'0002');

-- VoidRejected: ORD{d1}0001 (5x4.50=22.50, DIS-12 1.13 off)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d1 + N'0001', N'M1003', @mem_gld2, 22.50, 21.37, CAST(@d1 AS DATETIME2),  3 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d1 + N'0001');

-- VoidRejected: ORD{d1}0002 (3x19.90+2x5.50=70.70, DIS-13 7.07 off)
INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
SELECT N'ORD' + @ord_d1 + N'0002', N'M1004', @mem_plt2, 70.70, 63.63, CAST(@d1 AS DATETIME2),  3 WHERE NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ORD' + @ord_d1 + N'0002');


-- ============================================================
-- 8. OrderDetails（27行）— OrderDetailID is IDENTITY
-- ============================================================

-- ORD{d30}0001: 矿泉水x3
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d30 + N'0001', @b_7,  3, 2.00  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d30 + N'0001' AND BatchID = @b_7 AND Quantity = 3);

-- ORD{d30}0002: 酸奶x2, 全麦吐司x1, 红豆面包x1
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d30 + N'0002', @b_3,  2, 5.80  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d30 + N'0002' AND BatchID = @b_3 AND Quantity = 2);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d30 + N'0002', @b_5,  1, 8.80  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d30 + N'0002' AND BatchID = @b_5 AND Quantity = 1);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d30 + N'0002', @b_6,  1, 5.50  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d30 + N'0002' AND BatchID = @b_6 AND Quantity = 1);

-- ORD{d20}0001: 纯牛奶x2, 抽纸x1
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d20 + N'0001', @b_1,  2, 4.50  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d20 + N'0001' AND BatchID = @b_1 AND Quantity = 2);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d20 + N'0001', @b_10, 1, 36.00 WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d20 + N'0001' AND BatchID = @b_10 AND Quantity = 1);

-- ORD{d15}0001: 矿泉水x6, 抽纸x1, 奶酪棒x2, 厨房纸x1
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d15 + N'0001', @b_8,  6, 2.00  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d15 + N'0001' AND BatchID = @b_8 AND Quantity = 6);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d15 + N'0001', @b_10, 1, 36.00 WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d15 + N'0001' AND BatchID = @b_10 AND Quantity = 1);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d15 + N'0001', @b_14, 2, 19.90 WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d15 + N'0001' AND BatchID = @b_14 AND Quantity = 2);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d15 + N'0001', @b_15, 1, 15.90 WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d15 + N'0001' AND BatchID = @b_15 AND Quantity = 1);

-- ORD{d10}0001: 矿泉水x12, 抽纸x1, 纯净水x10, 奶酪棒x2
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d10 + N'0001', @b_7,  12, 2.00  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d10 + N'0001' AND BatchID = @b_7 AND Quantity = 12);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d10 + N'0001', @b_10, 1, 36.00  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d10 + N'0001' AND BatchID = @b_10 AND Quantity = 1);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d10 + N'0001', @b_13, 10, 1.50  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d10 + N'0001' AND BatchID = @b_13 AND Quantity = 10);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d10 + N'0001', @b_14, 2, 19.90  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d10 + N'0001' AND BatchID = @b_14 AND Quantity = 2);

-- ORD{d7}0001: 柠檬茶x3, 洗洁精x2
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d7 + N'0001', @b_9,  3, 6.50  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d7 + N'0001' AND BatchID = @b_9 AND Quantity = 3);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d7 + N'0001', @b_11, 2, 9.90  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d7 + N'0001' AND BatchID = @b_11 AND Quantity = 2);

-- ORD{d5}0001: 酸奶x2 (bogo)
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d5 + N'0001', @b_3,  2, 5.80  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d5 + N'0001' AND BatchID = @b_3 AND Quantity = 2);

-- ORD{d5}0002: 全麦吐司x3, 冰红茶x5
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d5 + N'0002', @b_5,  3, 8.80  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d5 + N'0002' AND BatchID = @b_5 AND Quantity = 3);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d5 + N'0002', @b_17, 5, 4.00  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d5 + N'0002' AND BatchID = @b_17 AND Quantity = 5);

-- ORD{d3}0001: 纯牛奶x4, 抽纸x1
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d3 + N'0001', @b_2,  4, 4.50  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d3 + N'0001' AND BatchID = @b_2 AND Quantity = 4);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d3 + N'0001', @b_10, 1, 36.00 WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d3 + N'0001' AND BatchID = @b_10 AND Quantity = 1);

-- ORD{d3}0002: 柠檬茶x2, 厨房纸x2, 全麦吐司x1
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d3 + N'0002', @b_9,  2, 6.50  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d3 + N'0002' AND BatchID = @b_9 AND Quantity = 2);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d3 + N'0002', @b_15, 2, 15.90 WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d3 + N'0002' AND BatchID = @b_15 AND Quantity = 2);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d3 + N'0002', @b_4,  1, 8.80  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d3 + N'0002' AND BatchID = @b_4 AND Quantity = 1);

-- ORD{d1}0001: 纯牛奶x5
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d1 + N'0001', @b_1,  5, 4.50  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d1 + N'0001' AND BatchID = @b_1 AND Quantity = 5);

-- ORD{d1}0002: 奶酪棒x3, 红豆面包x2
INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d1 + N'0002', @b_14, 3, 19.90 WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d1 + N'0002' AND BatchID = @b_14 AND Quantity = 3);

INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
SELECT N'ORD' + @ord_d1 + N'0002', @b_6,  2, 5.50  WHERE NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ORD' + @ord_d1 + N'0002' AND BatchID = @b_6 AND Quantity = 2);


-- ============================================================
-- 9. PromotionRelations（12条）— RelationID is IDENTITY
-- ============================================================

-- ORD{d20}0001 -> DIS-01: 9.00x0.10=0.90
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d20 + N'0001', @promo_01, 0.90 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d20 + N'0001' AND StrategyID = @promo_01 AND DiscountAmount = 0.90);

-- ORD{d15}0001 -> DIS-05: 10.00 (stack 1/2)
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d15 + N'0001', @promo_05, 10.00 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d15 + N'0001' AND StrategyID = @promo_05 AND DiscountAmount = 10.00);

-- ORD{d15}0001 -> DIS-02: 103.70x0.05=5.19 (stack 2/2)
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d15 + N'0001', @promo_02, 5.19 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d15 + N'0001' AND StrategyID = @promo_02 AND DiscountAmount = 5.19);

-- ORD{d10}0001 -> DIS-05: 10.00 (stack 1/2)
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d10 + N'0001', @promo_05, 10.00 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d10 + N'0001' AND StrategyID = @promo_05 AND DiscountAmount = 10.00);

-- ORD{d10}0001 -> DIS-02: 114.80x0.05=5.74 (stack 2/2)
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d10 + N'0001', @promo_02, 5.74 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d10 + N'0001' AND StrategyID = @promo_02 AND DiscountAmount = 5.74);

-- ORD{d7}0001 -> DIS-08: 3.00
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d7 + N'0001', @promo_08, 3.00 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d7 + N'0001' AND StrategyID = @promo_08 AND DiscountAmount = 3.00);

-- ORD{d5}0001 -> DIS-09: 5.80 (bogo)
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d5 + N'0001', @promo_09, 5.80 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d5 + N'0001' AND StrategyID = @promo_09 AND DiscountAmount = 5.80);

-- ORD{d5}0002 -> DIS-13: 46.40x0.10=4.64
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d5 + N'0002', @promo_13, 4.64 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d5 + N'0002' AND StrategyID = @promo_13 AND DiscountAmount = 4.64);

-- ORD{d3}0001 -> DIS-06: 5.00
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d3 + N'0001', @promo_06, 5.00 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d3 + N'0001' AND StrategyID = @promo_06 AND DiscountAmount = 5.00);

-- ORD{d3}0002 -> DIS-04: 53.60x0.15=8.04
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d3 + N'0002', @promo_04, 8.04 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d3 + N'0002' AND StrategyID = @promo_04 AND DiscountAmount = 8.04);

-- ORD{d1}0001 -> DIS-12: 22.50x0.05=1.13
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d1 + N'0001', @promo_12, 1.13 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d1 + N'0001' AND StrategyID = @promo_12 AND DiscountAmount = 1.13);

-- ORD{d1}0002 -> DIS-13: 70.70x0.10=7.07
INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
SELECT N'ORD' + @ord_d1 + N'0002', @promo_13, 7.07 WHERE NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ORD' + @ord_d1 + N'0002' AND StrategyID = @promo_13 AND DiscountAmount = 7.07);



-- ============================================================
-- 10. SystemLogs（18条）— 13种OperationType, LogID is IDENTITY
-- ============================================================

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1005', N'stock.inbound', N'伊利纯牛奶入库。批次:' + @b_1 + N' 数量:120', CAST(@d20 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1005' AND OperationType = N'stock.inbound' AND OperationTime = CAST(@d20 AS DATETIME2));

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1005', N'stock.inbound', N'景田矿泉水入库。批次:' + @b_7 + N' 数量:600', DATEADD(MINUTE, 30, CAST(@d20 AS DATETIME2)) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1005' AND OperationType = N'stock.inbound' AND OperationDescription LIKE N'%矿泉水入库%');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1005', N'stock.putaway', N'伊利纯牛奶上架到A-01-01。批次:' + @b_1 + N' 数量:48', DATEADD(HOUR, 1, CAST(@d20 AS DATETIME2)) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1005' AND OperationType = N'stock.putaway' AND OperationTime = DATEADD(HOUR, 1, CAST(@d20 AS DATETIME2)));

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1006', N'stock.putaway', N'景田矿泉水上架到C-01-01。批次:' + @b_7 + N' 数量:120', DATEADD(HOUR, 1, CAST(@d20 AS DATETIME2)) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1006' AND OperationType = N'stock.putaway');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1003', N'stock.sale', N'订单' + N'ORD' + @ord_d30 + N'0001' + N' 销售出库。批次:' + @b_7 + N' 数量:3', CAST(@d30 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1003' AND OperationType = N'stock.sale' AND OperationDescription LIKE N'%ORD' + @ord_d30 + N'0001%');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1003', N'stock.sale', N'订单' + N'ORD' + @ord_d20 + N'0001' + N' 销售出库。批次:' + @b_1 + N' 数量:2', CAST(@d20 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1003' AND OperationType = N'stock.sale' AND OperationDescription LIKE N'%ORD' + @ord_d20 + N'0001%');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1005', N'stock.scrap', N'报废过期商品。批次:' + @b_4 + N' 数量:1 原因:过期报废', CAST(@d7 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1005' AND OperationType = N'stock.scrap');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1001', N'stock.rollback_sale', N'作废订单回滚库存。订单:ORD' + @ord_d3 + N'0001 批次:' + @b_2 + N' 数量:4', CAST(@d3 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1001' AND OperationType = N'stock.rollback_sale');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1003', N'checkout.complete', N'结账完成。订单:ORD' + @ord_d30 + N'0001 实付:6.00 会员:' + @mem_std1, CAST(@d30 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1003' AND OperationType = N'checkout.complete' AND OperationDescription LIKE N'%ORD' + @ord_d30 + N'0001%');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1004', N'checkout.complete', N'结账完成。订单:ORD' + @ord_d15 + N'0001 实付:88.51 会员:' + @mem_slv1, CAST(@d15 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1004' AND OperationType = N'checkout.complete' AND OperationDescription LIKE N'%ORD' + @ord_d15 + N'0001%');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1003', N'points.accrue', N'积分累计。会员:' + @mem_brz1 + N' 订单:ORD' + @ord_d20 + N'0001' + N' 积分:+44.10', CAST(@d20 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1003' AND OperationType = N'points.accrue' AND OperationTime = CAST(@d20 AS DATETIME2));

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1004', N'points.accrue', N'积分累计。会员:' + @mem_gld1 + N' 订单:ORD' + @ord_d10 + N'0001' + N' 积分:+99.06', CAST(@d10 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1004' AND OperationType = N'points.accrue' AND OperationTime = CAST(@d10 AS DATETIME2));

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1007', N'promotion.create', N'创建促销策略。策略:' + @promo_05 + N' 类型:reduction 门槛:100.00', CAST(@d10 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1007' AND OperationType = N'promotion.create');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1003', N'void.request', N'提交作废申请。订单:ORD' + @ord_d5 + N'0001 原因:顾客退货', CAST(@d5 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1003' AND OperationType = N'void.request');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1001', N'void.approve', N'批准作废申请。订单:ORD' + @ord_d3 + N'0001 批准人:M1001', CAST(@d3 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1001' AND OperationType = N'void.approve');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1001', N'void.reject', N'驳回作废申请。订单:ORD' + @ord_d1 + N'0001 原因:小票验证无误', CAST(@d1 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1001' AND OperationType = N'void.reject');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1007', N'system.backup', N'数据库备份。数据库:SupermarketDB 备注:006种子数据初始化', CAST(@d0 AS DATETIME2) WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1007' AND OperationType = N'system.backup');

INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
SELECT N'M1001', N'system.seed', N'Inserted comprehensive seed data via sql/006_comprehensive_seed_data.sql', SYSDATETIME() WHERE NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'M1001' AND OperationType = N'system.seed' AND OperationDescription LIKE N'%006_comprehensive_seed_data%');


COMMIT TRANSACTION;

PRINT N'============================================';
PRINT N'sql/006_comprehensive_seed_data.sql 执行完成';
PRINT N'';
PRINT N'数据量级: Staff(8) Suppliers(6) Products(17) ProductBatches(31) Members(12) PromotionStrategies(15) Orders(12) OrderDetails(27) PromotionRelations(12) SystemLogs(18)';
PRINT N'合计: 158 行 INSERT';
PRINT N'';
PRINT N'提醒: 请确认已执行 sql/004_helpdoc_seed.sql 补充帮助文档数据。';
PRINT N'============================================';
