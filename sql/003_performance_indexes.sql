SET NOCOUNT ON;
USE SupermarketDB;

/*
Performance indexes for Phase 7 polish.

Targets:
1. Sales list/report filtering by status, staff and transaction time.
2. Traceability and export joins from orders to order details and promotions.
3. FEFO batch lookup, alert scans and inventory reporting by product/batch/expiry.
4. System log filtering by operator, operation type and time window.
*/

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_Orders_Status_Staff_Time'
      AND object_id = OBJECT_ID(N'dbo.Orders')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_Orders_Status_Staff_Time
        ON dbo.Orders (OrderStatus, StaffID, TransactionTime DESC, OrderID DESC)
        INCLUDE (MemberID, TotalAmount, ActualAmount);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_Orders_Time'
      AND object_id = OBJECT_ID(N'dbo.Orders')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_Orders_Time
        ON dbo.Orders (TransactionTime DESC, OrderID DESC)
        INCLUDE (OrderStatus, StaffID, MemberID, TotalAmount, ActualAmount);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_OrderDetails_OrderID'
      AND object_id = OBJECT_ID(N'dbo.OrderDetails')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_OrderDetails_OrderID
        ON dbo.OrderDetails (OrderID, OrderDetailID)
        INCLUDE (BatchID, Quantity, SalesPrice);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_OrderDetails_BatchID'
      AND object_id = OBJECT_ID(N'dbo.OrderDetails')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_OrderDetails_BatchID
        ON dbo.OrderDetails (BatchID, OrderDetailID)
        INCLUDE (OrderID, Quantity, SalesPrice);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_ProductBatches_Product_Expiry'
      AND object_id = OBJECT_ID(N'dbo.ProductBatches')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_ProductBatches_Product_Expiry
        ON dbo.ProductBatches (ProductID, ExpiryDate, BatchID)
        INCLUDE (ShelfStock, WarehouseStock, ShelfLocation, ManufactureDate, PurchasePrice);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_ProductBatches_Expiry_Shelf'
      AND object_id = OBJECT_ID(N'dbo.ProductBatches')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_ProductBatches_Expiry_Shelf
        ON dbo.ProductBatches (ExpiryDate, ShelfStock, BatchID)
        INCLUDE (ProductID, WarehouseStock, ShelfLocation);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_Products_Supplier_Status'
      AND object_id = OBJECT_ID(N'dbo.Products')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_Products_Supplier_Status
        ON dbo.Products (SupplierID, ProductStatus, ProductID)
        INCLUDE (ProductName, Category, RetailPrice, Unit);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_PromotionStrategies_ActiveWindow'
      AND object_id = OBJECT_ID(N'dbo.PromotionStrategies')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_PromotionStrategies_ActiveWindow
        ON dbo.PromotionStrategies (Status, StartTime, EndTime, ProductID, MemberLevelReq)
        INCLUDE (ThresholdAmount, DiscountType, DiscountValue, StrategyName);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_PromotionRelations_OrderID'
      AND object_id = OBJECT_ID(N'dbo.PromotionRelations')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_PromotionRelations_OrderID
        ON dbo.PromotionRelations (OrderID, StrategyID)
        INCLUDE (DiscountAmount);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_SystemLogs_Type_Staff_Time'
      AND object_id = OBJECT_ID(N'dbo.SystemLogs')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_SystemLogs_Type_Staff_Time
        ON dbo.SystemLogs (OperationType, StaffID, OperationTime DESC)
        INCLUDE (OperationDescription);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_SystemLogs_Staff_Time'
      AND object_id = OBJECT_ID(N'dbo.SystemLogs')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_SystemLogs_Staff_Time
        ON dbo.SystemLogs (StaffID, OperationTime DESC)
        INCLUDE (OperationType, OperationDescription);
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = N'IX_SystemLogs_Time'
      AND object_id = OBJECT_ID(N'dbo.SystemLogs')
)
BEGIN
    CREATE NONCLUSTERED INDEX IX_SystemLogs_Time
        ON dbo.SystemLogs (OperationTime DESC, LogID DESC)
        INCLUDE (StaffID, OperationType);
END;

UPDATE STATISTICS dbo.Orders WITH FULLSCAN;
UPDATE STATISTICS dbo.OrderDetails WITH FULLSCAN;
UPDATE STATISTICS dbo.ProductBatches WITH FULLSCAN;
UPDATE STATISTICS dbo.Products WITH FULLSCAN;
UPDATE STATISTICS dbo.PromotionStrategies WITH FULLSCAN;
UPDATE STATISTICS dbo.PromotionRelations WITH FULLSCAN;
UPDATE STATISTICS dbo.SystemLogs WITH FULLSCAN;
