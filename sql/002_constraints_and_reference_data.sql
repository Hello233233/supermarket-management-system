SET NOCOUNT ON;

USE SupermarketDB;

DECLARE @dropRefForeignKeysSql NVARCHAR(MAX) = N'';

SELECT @dropRefForeignKeysSql = @dropRefForeignKeysSql
    + N'ALTER TABLE '
    + QUOTENAME(OBJECT_SCHEMA_NAME(fk.parent_object_id))
    + N'.'
    + QUOTENAME(OBJECT_NAME(fk.parent_object_id))
    + N' DROP CONSTRAINT '
    + QUOTENAME(fk.name)
    + N';'
    + CHAR(13)
    + CHAR(10)
FROM sys.foreign_keys AS fk
WHERE fk.referenced_object_id IN (
        OBJECT_ID(N'dbo.RefEmploymentStatus', N'U'),
        OBJECT_ID(N'dbo.RefBusinessStatus', N'U'),
        OBJECT_ID(N'dbo.RefProductStatus', N'U'),
        OBJECT_ID(N'dbo.RefOrderStatus', N'U'),
        OBJECT_ID(N'dbo.RefPromotionType', N'U')
    )
   OR fk.parent_object_id IN (
        OBJECT_ID(N'dbo.RefEmploymentStatus', N'U'),
        OBJECT_ID(N'dbo.RefBusinessStatus', N'U'),
        OBJECT_ID(N'dbo.RefProductStatus', N'U'),
        OBJECT_ID(N'dbo.RefOrderStatus', N'U'),
        OBJECT_ID(N'dbo.RefPromotionType', N'U')
    );

IF @dropRefForeignKeysSql <> N''
BEGIN
    EXEC sys.sp_executesql @dropRefForeignKeysSql;
END;

DROP TABLE IF EXISTS dbo.RefPromotionType;
DROP TABLE IF EXISTS dbo.RefOrderStatus;
DROP TABLE IF EXISTS dbo.RefProductStatus;
DROP TABLE IF EXISTS dbo.RefBusinessStatus;
DROP TABLE IF EXISTS dbo.RefEmploymentStatus;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Staff_StaffAuth')
BEGIN
    ALTER TABLE Staff
        ADD CONSTRAINT CK_Staff_StaffAuth CHECK (StaffAuth IN (0, 1, 2, 3));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Staff_EmploymentStatus')
BEGIN
    ALTER TABLE Staff
        ADD CONSTRAINT CK_Staff_EmploymentStatus CHECK (EmploymentStatus IN (0, 1));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Suppliers_BusinessStatus')
BEGIN
    ALTER TABLE Suppliers
        ADD CONSTRAINT CK_Suppliers_BusinessStatus CHECK (BusinessStatus IN (0, 1));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Products_ProductStatus')
BEGIN
    ALTER TABLE Products
        ADD CONSTRAINT CK_Products_ProductStatus CHECK (ProductStatus IN (0, 1));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Orders_OrderStatus')
BEGIN
    ALTER TABLE Orders
        ADD CONSTRAINT CK_Orders_OrderStatus CHECK (OrderStatus IN (0, 1, 2, 3));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_PromotionStrategies_Status')
BEGIN
    ALTER TABLE PromotionStrategies
        ADD CONSTRAINT CK_PromotionStrategies_Status CHECK (Status IN (0, 1));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_PromotionStrategies_DiscountType')
BEGIN
    ALTER TABLE PromotionStrategies
        ADD CONSTRAINT CK_PromotionStrategies_DiscountType CHECK (DiscountType IN (N'discount', N'reduction', N'bogo'));
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_ProductBatches_DateOrder')
BEGIN
    ALTER TABLE ProductBatches
        ADD CONSTRAINT CK_ProductBatches_DateOrder CHECK (ManufactureDate <= ExpiryDate);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_ProductBatches_Stocks')
BEGIN
    ALTER TABLE ProductBatches
        ADD CONSTRAINT CK_ProductBatches_Stocks CHECK (WarehouseStock >= 0 AND ShelfStock >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Products_RetailPrice')
BEGIN
    ALTER TABLE Products
        ADD CONSTRAINT CK_Products_RetailPrice CHECK (RetailPrice >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_ProductBatches_PurchasePrice')
BEGIN
    ALTER TABLE ProductBatches
        ADD CONSTRAINT CK_ProductBatches_PurchasePrice CHECK (PurchasePrice >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Members_Points')
BEGIN
    ALTER TABLE Members
        ADD CONSTRAINT CK_Members_Points CHECK (Points >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_Orders_Amounts')
BEGIN
    ALTER TABLE Orders
        ADD CONSTRAINT CK_Orders_Amounts CHECK (TotalAmount >= 0 AND ActualAmount >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_OrderDetails_QuantityAndPrice')
BEGIN
    ALTER TABLE OrderDetails
        ADD CONSTRAINT CK_OrderDetails_QuantityAndPrice CHECK (Quantity > 0 AND SalesPrice >= 0);
END;

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = N'CK_PromotionRelations_DiscountAmount')
BEGIN
    ALTER TABLE PromotionRelations
        ADD CONSTRAINT CK_PromotionRelations_DiscountAmount CHECK (DiscountAmount >= 0);
END;
