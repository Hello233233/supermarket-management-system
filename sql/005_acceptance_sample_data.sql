SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_ID(N'SupermarketDB') IS NULL
BEGIN
    RAISERROR(N'SupermarketDB does not exist. Run sql/001_core_schema.sql before sql/005_acceptance_sample_data.sql.', 16, 1);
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
    RAISERROR(N'Core tables are missing. Run sql/001_core_schema.sql before sql/005_acceptance_sample_data.sql.', 16, 1);
    RETURN;
END;

BEGIN TRANSACTION;

/*
    Acceptance sample data for manual SQL Server verification.

    - Hand-written and intentionally moderate in size.
    - Idempotent: all business-key rows use IF NOT EXISTS; identity tables use
      stable natural predicates and never specify identity values.
    - No destructive clearing statements are used, so existing business data is preserved.
    - Sample IDs use ACC prefixes to avoid the sql/003 minimal seed IDs.
    - Staff accounts acc_admin / acc_cashier / acc_warehouse / acc_finance use
      password123 for manual login verification.
*/

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'ACC-STF-ADMIN')
BEGIN
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'ACC-STF-ADMIN', N'验收管理员', 0, N'acc_admin', N'scrypt:32768:8:1$18hZH920NgA2hOsT$39972678cd3ef9ab2d29067bf592f9d2c56d5692404ba6f8fc627d979e9028eab1f6cb858c88ae79a5902859b54862371bec0a28bf67846dca561f936b35a118', 1, N'13600001001');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'ACC-STF-CASHIER')
BEGIN
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'ACC-STF-CASHIER', N'验收收银员', 1, N'acc_cashier', N'scrypt:32768:8:1$18hZH920NgA2hOsT$39972678cd3ef9ab2d29067bf592f9d2c56d5692404ba6f8fc627d979e9028eab1f6cb858c88ae79a5902859b54862371bec0a28bf67846dca561f936b35a118', 1, N'13600001002');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'ACC-STF-WAREHOUSE')
BEGIN
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'ACC-STF-WAREHOUSE', N'验收仓储员', 2, N'acc_warehouse', N'scrypt:32768:8:1$18hZH920NgA2hOsT$39972678cd3ef9ab2d29067bf592f9d2c56d5692404ba6f8fc627d979e9028eab1f6cb858c88ae79a5902859b54862371bec0a28bf67846dca561f936b35a118', 1, N'13600001003');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Staff WHERE StaffID = N'ACC-STF-FINANCE')
BEGIN
    INSERT INTO dbo.Staff (StaffID, StaffName, StaffAuth, Account, Password, EmploymentStatus, StaffPhone)
    VALUES (N'ACC-STF-FINANCE', N'验收财务', 3, N'acc_finance', N'scrypt:32768:8:1$18hZH920NgA2hOsT$39972678cd3ef9ab2d29067bf592f9d2c56d5692404ba6f8fc627d979e9028eab1f6cb858c88ae79a5902859b54862371bec0a28bf67846dca561f936b35a118', 1, N'13600001004');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Suppliers WHERE SupplierID = N'ACC-SUP-FRESH')
BEGIN
    INSERT INTO dbo.Suppliers (SupplierID, CompanyName, ContactPerson, ContactPhone, BusinessStatus, Address)
    VALUES (N'ACC-SUP-FRESH', N'验收鲜食供应链有限公司', N'赵明', N'13700002001', 0, N'上海市浦东新区验收路18号');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Suppliers WHERE SupplierID = N'ACC-SUP-DAILY')
BEGIN
    INSERT INTO dbo.Suppliers (SupplierID, CompanyName, ContactPerson, ContactPhone, BusinessStatus, Address)
    VALUES (N'ACC-SUP-DAILY', N'验收日化食品贸易有限公司', N'钱芳', N'13700002002', 0, N'苏州市工业园区样例街66号');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Suppliers WHERE SupplierID = N'ACC-SUP-DISABLED')
BEGIN
    INSERT INTO dbo.Suppliers (SupplierID, CompanyName, ContactPerson, ContactPhone, BusinessStatus, Address)
    VALUES (N'ACC-SUP-DISABLED', N'验收停用供应商有限公司', N'孙海', N'13700002003', 1, N'杭州市西湖区历史合作仓');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'ACC-PRD-MILK')
BEGIN
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'ACC-PRD-MILK', N'ACC-SUP-FRESH', N'验收纯牛奶', N'250ml/盒', 4.50, 0, N'乳制品');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'ACC-PRD-BREAD')
BEGIN
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'ACC-PRD-BREAD', N'ACC-SUP-FRESH', N'验收全麦面包', N'袋', 8.80, 0, N'烘焙食品');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'ACC-PRD-WATER')
BEGIN
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'ACC-PRD-WATER', N'ACC-SUP-DAILY', N'验收矿泉水', N'500ml/瓶', 2.00, 0, N'饮料');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'ACC-PRD-TISSUE')
BEGIN
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'ACC-PRD-TISSUE', N'ACC-SUP-DAILY', N'验收抽纸', N'30个/箱', 36.00, 0, N'日用品');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'ACC-PRD-RICE')
BEGIN
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'ACC-PRD-RICE', N'ACC-SUP-DAILY', N'验收东北大米', N'5kg/袋', 58.00, 0, N'粮油调味');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'ACC-PRD-CHOC')
BEGIN
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'ACC-PRD-CHOC', N'ACC-SUP-FRESH', N'验收黑巧克力', N'100g/盒', 19.90, 0, N'休闲零食');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Products WHERE ProductID = N'ACC-PRD-OLD')
BEGIN
    INSERT INTO dbo.Products (ProductID, SupplierID, ProductName, Unit, RetailPrice, ProductStatus, Category)
    VALUES (N'ACC-PRD-OLD', N'ACC-SUP-DISABLED', N'验收已下架糖果', N'盒', 12.50, 1, N'休闲零食');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'ACC-BAT-MILK-20260401')
BEGIN
    INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
    VALUES (N'ACC-BAT-MILK-20260401', N'ACC-PRD-MILK', '2026-04-01', '2026-05-12', 3.20, 96, 24, N'A-01-01');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'ACC-BAT-MILK-20260201')
BEGIN
    INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
    VALUES (N'ACC-BAT-MILK-20260201', N'ACC-PRD-MILK', '2026-02-01', '2026-04-20', 3.00, 12, 6, N'A-01-02');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'ACC-BAT-BREAD-20260425')
BEGIN
    INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
    VALUES (N'ACC-BAT-BREAD-20260425', N'ACC-PRD-BREAD', '2026-04-25', '2026-05-03', 5.60, 30, 18, N'A-02-01');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'ACC-BAT-WATER-20260315')
BEGIN
    INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
    VALUES (N'ACC-BAT-WATER-20260315', N'ACC-PRD-WATER', '2026-03-15', '2027-03-15', 0.90, 480, 120, N'B-01-01');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'ACC-BAT-TISSUE-20260120')
BEGIN
    INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
    VALUES (N'ACC-BAT-TISSUE-20260120', N'ACC-PRD-TISSUE', '2026-01-20', '2028-01-20', 24.00, 40, 8, N'C-03-02');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'ACC-BAT-RICE-20260210')
BEGIN
    INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
    VALUES (N'ACC-BAT-RICE-20260210', N'ACC-PRD-RICE', '2026-02-10', '2027-02-10', 39.00, 60, 15, N'C-01-03');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'ACC-BAT-CHOC-20260301')
BEGIN
    INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
    VALUES (N'ACC-BAT-CHOC-20260301', N'ACC-PRD-CHOC', '2026-03-01', '2026-09-01', 12.00, 80, 20, N'B-02-02');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.ProductBatches WHERE BatchID = N'ACC-BAT-OLD-20250101')
BEGIN
    INSERT INTO dbo.ProductBatches (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice, WarehouseStock, ShelfStock, ShelfLocation)
    VALUES (N'ACC-BAT-OLD-20250101', N'ACC-PRD-OLD', '2025-01-01', '2025-12-31', 6.00, 10, 0, N'D-01-01');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'ACC-MEM-BASIC')
BEGIN
    INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
    VALUES (N'ACC-MEM-BASIC', N'验收普通会员', '1995-05-06', N'13800003001', 120.00, N'standard');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'ACC-MEM-BRONZE')
BEGIN
    INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
    VALUES (N'ACC-MEM-BRONZE', N'验收铜卡会员', '1992-07-15', N'13800003005', 350.00, N'bronze');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'ACC-MEM-SILVER')
BEGIN
    INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
    VALUES (N'ACC-MEM-SILVER', N'验收银卡会员', '1990-10-12', N'13800003002', 860.00, N'silver');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'ACC-MEM-GOLD')
BEGIN
    INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
    VALUES (N'ACC-MEM-GOLD', N'验收金卡会员', '1988-03-22', N'13800003003', 2680.00, N'gold');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'ACC-MEM-PLATINUM')
BEGIN
    INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
    VALUES (N'ACC-MEM-PLATINUM', N'验收白金会员', '1985-01-08', N'13800003006', 4500.00, N'platinum');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Members WHERE MemberID = N'ACC-MEM-REPORT')
BEGIN
    INSERT INTO dbo.Members (MemberID, MemberName, Birthday, MemberPhone, Points, MemberLevel)
    VALUES (N'ACC-MEM-REPORT', N'验收钻石会员', '2001-08-19', N'13800003004', 8500.00, N'diamond');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-MILK-90')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-MILK-90', N'验收牛奶九折', N'discount', 0.10, NULL, NULL, '2026-04-01T00:00:00', '2026-12-31T23:59:59', 1, N'单品折扣促销，覆盖当前有效促销。', N'ACC-PRD-MILK');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-ORDER-10')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-ORDER-10', N'验收满100减10', N'reduction', 10.00, 100.00, NULL, '2026-04-01T00:00:00', '2026-12-31T23:59:59', 1, N'整单满减促销，覆盖销售报表和促销效果。', NULL);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-BREAD-BOGO')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-BREAD-BOGO', N'验收面包买赠', N'bogo', NULL, 0.00, NULL, '2026-04-01T00:00:00', '2026-05-31T23:59:59', 1, N'买赠促销样例。', N'ACC-PRD-BREAD');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-GOLD-95-OFF')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-GOLD-95-OFF', N'验收金卡会员九五折', N'discount', 0.05, NULL, N'gold', '2026-04-01T00:00:00', '2026-12-31T23:59:59', 1, N'金卡会员等级促销样例。', NULL);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-BRONZE-97-OFF')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-BRONZE-97-OFF', N'验收铜卡会员九七折', N'discount', 0.03, NULL, N'bronze', '2026-04-01T00:00:00', '2026-12-31T23:59:59', 1, N'铜卡会员等级促销样例。', NULL);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-SILVER-95-OFF')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-SILVER-95-OFF', N'验收银卡会员九五折', N'discount', 0.05, NULL, N'silver', '2026-04-01T00:00:00', '2026-12-31T23:59:59', 1, N'银卡会员等级促销样例。', NULL);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-PLATINUM-90-OFF')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-PLATINUM-90-OFF', N'验收白金会员九折', N'discount', 0.10, NULL, N'platinum', '2026-04-01T00:00:00', '2026-12-31T23:59:59', 1, N'白金会员等级促销样例。', NULL);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-DIAMOND-85-OFF')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-DIAMOND-85-OFF', N'验收钻石会员八五折', N'discount', 0.15, NULL, N'diamond', '2026-04-01T00:00:00', '2026-12-31T23:59:59', 1, N'钻石会员等级促销样例。', NULL);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-EXPIRED')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-EXPIRED', N'验收已过期满减', N'reduction', 5.00, 50.00, NULL, '2026-01-01T00:00:00', '2026-01-31T23:59:59', 1, N'过期但状态启用，用于有效期筛选。', NULL);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionStrategies WHERE StrategyID = N'ACC-PROMO-DISABLED')
BEGIN
    INSERT INTO dbo.PromotionStrategies (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount, MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
    VALUES (N'ACC-PROMO-DISABLED', N'验收停用折扣', N'discount', 0.80, NULL, NULL, '2026-04-01T00:00:00', '2026-12-31T23:59:59', 0, N'当前时间有效但状态停用，用于状态筛选。', N'ACC-PRD-CHOC');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ACC-ORD-20260428-001')
BEGIN
    INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
    VALUES (N'ACC-ORD-20260428-001', N'ACC-STF-CASHIER', N'ACC-MEM-GOLD', 124.00, 107.80, '2026-04-28T09:15:30', 0);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ACC-ORD-20260428-002')
BEGIN
    INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
    VALUES (N'ACC-ORD-20260428-002', N'ACC-STF-CASHIER', N'ACC-MEM-BASIC', 17.60, 8.80, '2026-04-28T18:42:10', 0);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ACC-ORD-20260429-001')
BEGIN
    INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
    VALUES (N'ACC-ORD-20260429-001', N'ACC-STF-CASHIER', NULL, 120.00, 110.00, '2026-04-29T11:05:00', 0);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ACC-ORD-20260429-VOIDREQ')
BEGIN
    INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
    VALUES (N'ACC-ORD-20260429-VOIDREQ', N'ACC-STF-CASHIER', N'ACC-MEM-SILVER', 58.00, 58.00, '2026-04-29T16:20:00', 1);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ACC-ORD-20260427-VOIDED')
BEGIN
    INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
    VALUES (N'ACC-ORD-20260427-VOIDED', N'ACC-STF-CASHIER', N'ACC-MEM-REPORT', 39.80, 37.81, '2026-04-27T14:10:00', 2);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.Orders WHERE OrderID = N'ACC-ORD-20260426-REJECTED')
BEGIN
    INSERT INTO dbo.Orders (OrderID, StaffID, MemberID, TotalAmount, ActualAmount, TransactionTime, OrderStatus)
    VALUES (N'ACC-ORD-20260426-REJECTED', N'ACC-STF-CASHIER', N'ACC-MEM-GOLD', 72.00, 72.00, '2026-04-26T20:05:00', 3);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260428-001' AND BatchID = N'ACC-BAT-WATER-20260315' AND Quantity = 6 AND SalesPrice = 2.00)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260428-001', N'ACC-BAT-WATER-20260315', 6, 2.00);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260428-001' AND BatchID = N'ACC-BAT-TISSUE-20260120' AND Quantity = 1 AND SalesPrice = 36.00)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260428-001', N'ACC-BAT-TISSUE-20260120', 1, 36.00);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260428-001' AND BatchID = N'ACC-BAT-RICE-20260210' AND Quantity = 1 AND SalesPrice = 58.00)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260428-001', N'ACC-BAT-RICE-20260210', 1, 58.00);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260428-001' AND BatchID = N'ACC-BAT-MILK-20260401' AND Quantity = 4 AND SalesPrice = 4.50)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260428-001', N'ACC-BAT-MILK-20260401', 4, 4.50);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260428-002' AND BatchID = N'ACC-BAT-BREAD-20260425' AND Quantity = 2 AND SalesPrice = 8.80)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260428-002', N'ACC-BAT-BREAD-20260425', 2, 8.80);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260429-001' AND BatchID = N'ACC-BAT-TISSUE-20260120' AND Quantity = 3 AND SalesPrice = 36.00)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260429-001', N'ACC-BAT-TISSUE-20260120', 3, 36.00);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260429-001' AND BatchID = N'ACC-BAT-WATER-20260315' AND Quantity = 6 AND SalesPrice = 2.00)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260429-001', N'ACC-BAT-WATER-20260315', 6, 2.00);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260429-VOIDREQ' AND BatchID = N'ACC-BAT-RICE-20260210' AND Quantity = 1 AND SalesPrice = 58.00)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260429-VOIDREQ', N'ACC-BAT-RICE-20260210', 1, 58.00);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260427-VOIDED' AND BatchID = N'ACC-BAT-CHOC-20260301' AND Quantity = 2 AND SalesPrice = 19.90)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260427-VOIDED', N'ACC-BAT-CHOC-20260301', 2, 19.90);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.OrderDetails WHERE OrderID = N'ACC-ORD-20260426-REJECTED' AND BatchID = N'ACC-BAT-TISSUE-20260120' AND Quantity = 2 AND SalesPrice = 36.00)
BEGIN
    INSERT INTO dbo.OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
    VALUES (N'ACC-ORD-20260426-REJECTED', N'ACC-BAT-TISSUE-20260120', 2, 36.00);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ACC-ORD-20260428-001' AND StrategyID = N'ACC-PROMO-GOLD-95-OFF' AND DiscountAmount = 6.20)
BEGIN
    INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
    VALUES (N'ACC-ORD-20260428-001', N'ACC-PROMO-GOLD-95-OFF', 6.20);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ACC-ORD-20260428-001' AND StrategyID = N'ACC-PROMO-ORDER-10' AND DiscountAmount = 10.00)
BEGIN
    INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
    VALUES (N'ACC-ORD-20260428-001', N'ACC-PROMO-ORDER-10', 10.00);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ACC-ORD-20260428-002' AND StrategyID = N'ACC-PROMO-BREAD-BOGO' AND DiscountAmount = 8.80)
BEGIN
    INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
    VALUES (N'ACC-ORD-20260428-002', N'ACC-PROMO-BREAD-BOGO', 8.80);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.PromotionRelations WHERE OrderID = N'ACC-ORD-20260429-001' AND StrategyID = N'ACC-PROMO-ORDER-10' AND DiscountAmount = 10.00)
BEGIN
    INSERT INTO dbo.PromotionRelations (OrderID, StrategyID, DiscountAmount)
    VALUES (N'ACC-ORD-20260429-001', N'ACC-PROMO-ORDER-10', 10.00);
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-WAREHOUSE' AND OperationType = N'stock.inbound' AND OperationDescription LIKE N'%ACC-BAT-MILK-20260401%' AND OperationTime = '2026-04-25T08:30:00')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-WAREHOUSE', N'stock.inbound', N'{"message":"验收入库牛奶批次。","metadata":{"batchId":"ACC-BAT-MILK-20260401","quantity":120,"source":"acceptance-sample"}}', '2026-04-25T08:30:00');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-WAREHOUSE' AND OperationType = N'stock.putaway' AND OperationDescription LIKE N'%A-01-01%' AND OperationTime = '2026-04-25T09:10:00')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-WAREHOUSE', N'stock.putaway', N'{"message":"验收牛奶上架到 A-01-01。","metadata":{"batchId":"ACC-BAT-MILK-20260401","quantity":24,"shelfLocation":"A-01-01"}}', '2026-04-25T09:10:00');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-CASHIER' AND OperationType = N'checkout.complete' AND OperationDescription LIKE N'%ACC-ORD-20260428-001%' AND OperationTime = '2026-04-28T09:15:31')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-CASHIER', N'checkout.complete', N'{"message":"验收订单完成结账。","metadata":{"orderId":"ACC-ORD-20260428-001","actualAmount":107.80,"memberId":"ACC-MEM-GOLD"}}', '2026-04-28T09:15:31');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-CASHIER' AND OperationType = N'stock.sale' AND OperationDescription LIKE N'%ACC-BAT-WATER-20260315%' AND OperationTime = '2026-04-28T09:15:32')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-CASHIER', N'stock.sale', N'{"message":"验收订单扣减矿泉水货架库存。","metadata":{"orderId":"ACC-ORD-20260428-001","batchId":"ACC-BAT-WATER-20260315","quantity":6}}', '2026-04-28T09:15:32');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-CASHIER' AND OperationType = N'points.accrue' AND OperationDescription LIKE N'%ACC-MEM-GOLD%' AND OperationTime = '2026-04-28T09:15:33')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-CASHIER', N'points.accrue', N'{"message":"验收订单增加会员积分。","metadata":{"memberId":"ACC-MEM-GOLD","orderId":"ACC-ORD-20260428-001","points":107.80}}', '2026-04-28T09:15:33');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-FINANCE' AND OperationType = N'promotion.create' AND OperationDescription LIKE N'%ACC-PROMO-ORDER-10%' AND OperationTime = '2026-04-28T10:00:00')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-FINANCE', N'promotion.create', N'{"message":"验收创建满减促销。","metadata":{"strategyId":"ACC-PROMO-ORDER-10","type":"reduction","threshold":100.00}}', '2026-04-28T10:00:00');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-WAREHOUSE' AND OperationType = N'stock.scrap' AND OperationDescription LIKE N'%ACC-BAT-MILK-20260201%' AND OperationTime = '2026-04-29T08:45:00')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-WAREHOUSE', N'stock.scrap', N'{"message":"验收报废过期牛奶批次。","metadata":{"batchId":"ACC-BAT-MILK-20260201","quantity":2,"reason":"expired acceptance sample"}}', '2026-04-29T08:45:00');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-CASHIER' AND OperationType = N'void.request' AND OperationDescription LIKE N'%ACC-ORD-20260429-VOIDREQ%' AND OperationTime = '2026-04-29T16:30:00')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-CASHIER', N'void.request', N'{"message":"验收订单提交作废申请。","metadata":{"orderId":"ACC-ORD-20260429-VOIDREQ","reason":"customer return acceptance sample"}}', '2026-04-29T16:30:00');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-ADMIN' AND OperationType = N'void.approve' AND OperationDescription LIKE N'%ACC-ORD-20260427-VOIDED%' AND OperationTime = '2026-04-29T17:00:00')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-ADMIN', N'void.approve', N'{"message":"验收批准订单作废。","metadata":{"orderId":"ACC-ORD-20260427-VOIDED","approvedBy":"ACC-STF-ADMIN"}}', '2026-04-29T17:00:00');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-ADMIN' AND OperationType = N'stock.rollback_sale' AND OperationDescription LIKE N'%ACC-BAT-CHOC-20260301%' AND OperationTime = '2026-04-29T17:00:02')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-ADMIN', N'stock.rollback_sale', N'{"message":"验收作废订单回滚库存。","metadata":{"orderId":"ACC-ORD-20260427-VOIDED","batchId":"ACC-BAT-CHOC-20260301","quantity":2}}', '2026-04-29T17:00:02');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-ADMIN' AND OperationType = N'void.reject' AND OperationDescription LIKE N'%ACC-ORD-20260426-REJECTED%' AND OperationTime = '2026-04-30T09:20:00')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-ADMIN', N'void.reject', N'{"message":"验收驳回订单作废申请。","metadata":{"orderId":"ACC-ORD-20260426-REJECTED","reason":"receipt verified"}}', '2026-04-30T09:20:00');
END;

IF NOT EXISTS (SELECT 1 FROM dbo.SystemLogs WHERE StaffID = N'ACC-STF-FINANCE' AND OperationType = N'system.backup' AND OperationDescription LIKE N'%acceptance sample backup%' AND OperationTime = '2026-04-30T10:05:00')
BEGIN
    INSERT INTO dbo.SystemLogs (StaffID, OperationType, OperationDescription, OperationTime)
    VALUES (N'ACC-STF-FINANCE', N'system.backup', N'{"message":"验收记录数据库备份日志。","metadata":{"database":"SupermarketDB","note":"acceptance sample backup filter row"}}', '2026-04-30T10:05:00');
END;

COMMIT TRANSACTION;

PRINT N'Acceptance sample data completed: sql/005_acceptance_sample_data.sql';
