SET NOCOUNT ON;

IF OBJECT_ID(N'dbo.RefEmploymentStatus', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.RefEmploymentStatus (
        StatusCode SMALLINT NOT NULL PRIMARY KEY,
        StatusName NVARCHAR(30) NOT NULL UNIQUE
    );
END;

IF OBJECT_ID(N'dbo.RefBusinessStatus', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.RefBusinessStatus (
        StatusCode SMALLINT NOT NULL PRIMARY KEY,
        StatusName NVARCHAR(30) NOT NULL UNIQUE
    );
END;

IF OBJECT_ID(N'dbo.RefProductStatus', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.RefProductStatus (
        StatusCode SMALLINT NOT NULL PRIMARY KEY,
        StatusName NVARCHAR(30) NOT NULL UNIQUE
    );
END;

IF OBJECT_ID(N'dbo.RefOrderStatus', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.RefOrderStatus (
        StatusCode SMALLINT NOT NULL PRIMARY KEY,
        StatusName NVARCHAR(30) NOT NULL UNIQUE
    );
END;

IF OBJECT_ID(N'dbo.RefPromotionType', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.RefPromotionType (
        TypeCode NVARCHAR(32) NOT NULL PRIMARY KEY,
        TypeName NVARCHAR(60) NOT NULL UNIQUE
    );
END;

IF NOT EXISTS (SELECT 1 FROM dbo.RefEmploymentStatus WHERE StatusCode = 0)
    INSERT INTO dbo.RefEmploymentStatus (StatusCode, StatusName) VALUES (0, N'Inactive');
IF NOT EXISTS (SELECT 1 FROM dbo.RefEmploymentStatus WHERE StatusCode = 1)
    INSERT INTO dbo.RefEmploymentStatus (StatusCode, StatusName) VALUES (1, N'Active');

IF NOT EXISTS (SELECT 1 FROM dbo.RefBusinessStatus WHERE StatusCode = 0)
    INSERT INTO dbo.RefBusinessStatus (StatusCode, StatusName) VALUES (0, N'Active');
IF NOT EXISTS (SELECT 1 FROM dbo.RefBusinessStatus WHERE StatusCode = 1)
    INSERT INTO dbo.RefBusinessStatus (StatusCode, StatusName) VALUES (1, N'Disabled');

IF NOT EXISTS (SELECT 1 FROM dbo.RefProductStatus WHERE StatusCode = 0)
    INSERT INTO dbo.RefProductStatus (StatusCode, StatusName) VALUES (0, N'Active');
IF NOT EXISTS (SELECT 1 FROM dbo.RefProductStatus WHERE StatusCode = 1)
    INSERT INTO dbo.RefProductStatus (StatusCode, StatusName) VALUES (1, N'Inactive');

IF NOT EXISTS (SELECT 1 FROM dbo.RefOrderStatus WHERE StatusCode = 0)
    INSERT INTO dbo.RefOrderStatus (StatusCode, StatusName) VALUES (0, N'Completed');
IF NOT EXISTS (SELECT 1 FROM dbo.RefOrderStatus WHERE StatusCode = 1)
    INSERT INTO dbo.RefOrderStatus (StatusCode, StatusName) VALUES (1, N'PendingVoid');
IF NOT EXISTS (SELECT 1 FROM dbo.RefOrderStatus WHERE StatusCode = 2)
    INSERT INTO dbo.RefOrderStatus (StatusCode, StatusName) VALUES (2, N'Voided');
IF NOT EXISTS (SELECT 1 FROM dbo.RefOrderStatus WHERE StatusCode = 3)
    INSERT INTO dbo.RefOrderStatus (StatusCode, StatusName) VALUES (3, N'VoidRejected');

IF NOT EXISTS (SELECT 1 FROM dbo.RefPromotionType WHERE TypeCode = N'discount')
    INSERT INTO dbo.RefPromotionType (TypeCode, TypeName) VALUES (N'discount', N'Percentage Discount');
IF NOT EXISTS (SELECT 1 FROM dbo.RefPromotionType WHERE TypeCode = N'reduction')
    INSERT INTO dbo.RefPromotionType (TypeCode, TypeName) VALUES (N'reduction', N'Amount Reduction');
IF NOT EXISTS (SELECT 1 FROM dbo.RefPromotionType WHERE TypeCode = N'bogo')
    INSERT INTO dbo.RefPromotionType (TypeCode, TypeName) VALUES (N'bogo', N'Buy One Get One');

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Staff_StaffAuth')
BEGIN
    ALTER TABLE dbo.Staff
        ADD CONSTRAINT CK_Staff_StaffAuth CHECK (StaffAuth IN (0, 1, 2, 3));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Staff_EmploymentStatus')
BEGIN
    ALTER TABLE dbo.Staff
        ADD CONSTRAINT CK_Staff_EmploymentStatus CHECK (EmploymentStatus IN (0, 1));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Suppliers_BusinessStatus')
BEGIN
    ALTER TABLE dbo.Suppliers
        ADD CONSTRAINT CK_Suppliers_BusinessStatus CHECK (BusinessStatus IN (0, 1));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Products_ProductStatus')
BEGIN
    ALTER TABLE dbo.Products
        ADD CONSTRAINT CK_Products_ProductStatus CHECK (ProductStatus IN (0, 1));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Orders_OrderStatus')
BEGIN
    ALTER TABLE dbo.Orders
        ADD CONSTRAINT CK_Orders_OrderStatus CHECK (OrderStatus IN (0, 1, 2, 3));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_PromotionStrategies_Status')
BEGIN
    ALTER TABLE dbo.PromotionStrategies
        ADD CONSTRAINT CK_PromotionStrategies_Status CHECK (Status IN (0, 1));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_PromotionStrategies_DiscountType')
BEGIN
    ALTER TABLE dbo.PromotionStrategies
        ADD CONSTRAINT CK_PromotionStrategies_DiscountType CHECK (DiscountType IN (N'discount', N'reduction', N'bogo'));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_ProductBatches_DateOrder')
BEGIN
    ALTER TABLE dbo.ProductBatches
        ADD CONSTRAINT CK_ProductBatches_DateOrder CHECK (ManufactureDate <= ExpiryDate);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_ProductBatches_Stocks')
BEGIN
    ALTER TABLE dbo.ProductBatches
        ADD CONSTRAINT CK_ProductBatches_Stocks CHECK (WarehouseStock >= 0 AND ShelfStock >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Products_RetailPrice')
BEGIN
    ALTER TABLE dbo.Products
        ADD CONSTRAINT CK_Products_RetailPrice CHECK (RetailPrice >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_ProductBatches_PurchasePrice')
BEGIN
    ALTER TABLE dbo.ProductBatches
        ADD CONSTRAINT CK_ProductBatches_PurchasePrice CHECK (PurchasePrice >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Members_Points')
BEGIN
    ALTER TABLE dbo.Members
        ADD CONSTRAINT CK_Members_Points CHECK (Points >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Orders_Amounts')
BEGIN
    ALTER TABLE dbo.Orders
        ADD CONSTRAINT CK_Orders_Amounts CHECK (TotalAmount >= 0 AND ActualAmount >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_OrderDetails_QuantityAndPrice')
BEGIN
    ALTER TABLE dbo.OrderDetails
        ADD CONSTRAINT CK_OrderDetails_QuantityAndPrice CHECK (Quantity > 0 AND SalesPrice >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_PromotionRelations_DiscountAmount')
BEGIN
    ALTER TABLE dbo.PromotionRelations
        ADD CONSTRAINT CK_PromotionRelations_DiscountAmount CHECK (DiscountAmount >= 0);
END;
