SET NOCOUNT ON;

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'dbo')
BEGIN
    EXEC('CREATE SCHEMA dbo');
END;
GO

IF OBJECT_ID(N'dbo.Staff', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Staff (
        StaffID NVARCHAR(32) NOT NULL PRIMARY KEY,
        StaffName NVARCHAR(100) NOT NULL,
        StaffAuth SMALLINT NOT NULL,
        Account NVARCHAR(50) NOT NULL UNIQUE,
        Password NVARCHAR(255) NOT NULL,
        EmploymentStatus SMALLINT NOT NULL,
        StaffPhone NVARCHAR(20) NULL
    );
END;
GO

IF OBJECT_ID(N'dbo.Suppliers', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Suppliers (
        SupplierID NVARCHAR(32) NOT NULL PRIMARY KEY,
        CompanyName NVARCHAR(120) NOT NULL,
        ContactPerson NVARCHAR(80) NOT NULL,
        ContactPhone NVARCHAR(20) NOT NULL,
        BusinessStatus SMALLINT NOT NULL,
        Address NVARCHAR(255) NULL
    );
END;
GO

IF OBJECT_ID(N'dbo.Products', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Products (
        ProductID NVARCHAR(32) NOT NULL PRIMARY KEY,
        SupplierID NVARCHAR(32) NOT NULL,
        ProductName NVARCHAR(120) NOT NULL,
        Unit NVARCHAR(20) NOT NULL,
        RetailPrice DECIMAL(18, 2) NOT NULL,
        ProductStatus SMALLINT NOT NULL,
        Category NVARCHAR(80) NOT NULL,
        CONSTRAINT FK_Products_Suppliers
            FOREIGN KEY (SupplierID) REFERENCES dbo.Suppliers (SupplierID)
    );
END;
GO

IF OBJECT_ID(N'dbo.ProductBatches', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.ProductBatches (
        BatchID NVARCHAR(40) NOT NULL PRIMARY KEY,
        ProductID NVARCHAR(32) NOT NULL,
        ManufactureDate DATE NOT NULL,
        ExpiryDate DATE NOT NULL,
        PurchasePrice DECIMAL(18, 2) NOT NULL,
        WarehouseStock DECIMAL(18, 3) NOT NULL,
        ShelfStock DECIMAL(18, 3) NOT NULL,
        ShelfLocation NVARCHAR(60) NULL,
        CONSTRAINT FK_ProductBatches_Products
            FOREIGN KEY (ProductID) REFERENCES dbo.Products (ProductID)
    );
END;
GO

IF OBJECT_ID(N'dbo.Members', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Members (
        MemberID NVARCHAR(32) NOT NULL PRIMARY KEY,
        MemberName NVARCHAR(100) NOT NULL,
        Birthday DATE NULL,
        MemberPhone NVARCHAR(20) NOT NULL UNIQUE,
        Points DECIMAL(18, 2) NOT NULL,
        MemberLevel NVARCHAR(30) NOT NULL
    );
END;
GO

IF OBJECT_ID(N'dbo.Orders', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Orders (
        OrderID NVARCHAR(40) NOT NULL PRIMARY KEY,
        StaffID NVARCHAR(32) NOT NULL,
        MemberID NVARCHAR(32) NULL,
        TotalAmount DECIMAL(18, 2) NOT NULL,
        ActualAmount DECIMAL(18, 2) NOT NULL,
        TransactionTime DATETIME2 NOT NULL,
        OrderStatus SMALLINT NOT NULL,
        CONSTRAINT FK_Orders_Staff
            FOREIGN KEY (StaffID) REFERENCES dbo.Staff (StaffID),
        CONSTRAINT FK_Orders_Members
            FOREIGN KEY (MemberID) REFERENCES dbo.Members (MemberID)
    );
END;
GO

IF OBJECT_ID(N'dbo.OrderDetails', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.OrderDetails (
        OrderDetailID BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        OrderID NVARCHAR(40) NOT NULL,
        BatchID NVARCHAR(40) NOT NULL,
        Quantity DECIMAL(18, 3) NOT NULL,
        SalesPrice DECIMAL(18, 2) NOT NULL,
        CONSTRAINT FK_OrderDetails_Orders
            FOREIGN KEY (OrderID) REFERENCES dbo.Orders (OrderID),
        CONSTRAINT FK_OrderDetails_ProductBatches
            FOREIGN KEY (BatchID) REFERENCES dbo.ProductBatches (BatchID)
    );
END;
GO

IF OBJECT_ID(N'dbo.PromotionStrategies', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.PromotionStrategies (
        StrategyID NVARCHAR(32) NOT NULL PRIMARY KEY,
        StrategyName NVARCHAR(120) NOT NULL,
        DiscountType NVARCHAR(32) NOT NULL,
        DiscountValue DECIMAL(18, 2) NULL,
        ThresholdAmount DECIMAL(18, 2) NULL,
        MemberLevelReq NVARCHAR(30) NULL,
        StartTime DATETIME2 NOT NULL,
        EndTime DATETIME2 NOT NULL,
        Status SMALLINT NOT NULL,
        Remarks NVARCHAR(255) NULL,
        ProductID NVARCHAR(32) NULL,
        CONSTRAINT FK_PromotionStrategies_Products
            FOREIGN KEY (ProductID) REFERENCES dbo.Products (ProductID)
    );
END;
GO

IF OBJECT_ID(N'dbo.PromotionRelations', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.PromotionRelations (
        RelationID BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        OrderID NVARCHAR(40) NOT NULL,
        StrategyID NVARCHAR(32) NOT NULL,
        DiscountAmount DECIMAL(18, 2) NOT NULL,
        CONSTRAINT FK_PromotionRelations_Orders
            FOREIGN KEY (OrderID) REFERENCES dbo.Orders (OrderID),
        CONSTRAINT FK_PromotionRelations_PromotionStrategies
            FOREIGN KEY (StrategyID) REFERENCES dbo.PromotionStrategies (StrategyID)
    );
END;
GO

IF OBJECT_ID(N'dbo.SystemLogs', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.SystemLogs (
        LogID BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        StaffID NVARCHAR(32) NOT NULL,
        OperationType NVARCHAR(50) NOT NULL,
        OperationDescription NVARCHAR(MAX) NOT NULL,
        OperationTime DATETIME2 NOT NULL,
        CONSTRAINT FK_SystemLogs_Staff
            FOREIGN KEY (StaffID) REFERENCES dbo.Staff (StaffID)
    );
END;
GO

IF OBJECT_ID(N'dbo.HelpDoc', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.HelpDoc (
        ModuleFileName NVARCHAR(255) NOT NULL PRIMARY KEY,
        HelpTitle NVARCHAR(120) NOT NULL,
        HelpContent NVARCHAR(MAX) NOT NULL
    );
END;
GO

