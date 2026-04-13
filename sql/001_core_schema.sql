SET NOCOUNT ON;

IF DB_ID(N'SupermarketDB') IS NULL
BEGIN
    EXEC(N'CREATE DATABASE SupermarketDB');
END;

USE SupermarketDB;

IF OBJECT_ID(N'Staff', N'U') IS NULL
BEGIN
    CREATE TABLE Staff (
        StaffID NVARCHAR(32) NOT NULL PRIMARY KEY,
        StaffName NVARCHAR(100) NOT NULL,
        StaffAuth SMALLINT NOT NULL,
        Account NVARCHAR(50) NOT NULL UNIQUE,
        Password NVARCHAR(255) NOT NULL,
        EmploymentStatus SMALLINT NOT NULL,
        StaffPhone NVARCHAR(20) NULL
    );
END;

IF OBJECT_ID(N'Suppliers', N'U') IS NULL
BEGIN
    CREATE TABLE Suppliers (
        SupplierID NVARCHAR(32) NOT NULL PRIMARY KEY,
        CompanyName NVARCHAR(120) NOT NULL,
        ContactPerson NVARCHAR(80) NOT NULL,
        ContactPhone NVARCHAR(20) NOT NULL,
        BusinessStatus SMALLINT NOT NULL,
        Address NVARCHAR(255) NULL
    );
END;

IF OBJECT_ID(N'Products', N'U') IS NULL
BEGIN
    CREATE TABLE Products (
        ProductID NVARCHAR(32) NOT NULL PRIMARY KEY,
        SupplierID NVARCHAR(32) NOT NULL,
        ProductName NVARCHAR(120) NOT NULL,
        Unit NVARCHAR(20) NOT NULL,
        RetailPrice DECIMAL(18, 2) NOT NULL,
        ProductStatus SMALLINT NOT NULL,
        Category NVARCHAR(80) NOT NULL,
        CONSTRAINT FK_Products_Suppliers
            FOREIGN KEY (SupplierID) REFERENCES Suppliers (SupplierID)
    );
END;

IF OBJECT_ID(N'ProductBatches', N'U') IS NULL
BEGIN
    CREATE TABLE ProductBatches (
        BatchID NVARCHAR(40) NOT NULL PRIMARY KEY,
        ProductID NVARCHAR(32) NOT NULL,
        ManufactureDate DATE NOT NULL,
        ExpiryDate DATE NOT NULL,
        PurchasePrice DECIMAL(18, 2) NOT NULL,
        WarehouseStock DECIMAL(18, 3) NOT NULL,
        ShelfStock DECIMAL(18, 3) NOT NULL,
        ShelfLocation NVARCHAR(60) NULL,
        CONSTRAINT FK_ProductBatches_Products
            FOREIGN KEY (ProductID) REFERENCES Products (ProductID)
    );
END;

IF OBJECT_ID(N'Members', N'U') IS NULL
BEGIN
    CREATE TABLE Members (
        MemberID NVARCHAR(32) NOT NULL PRIMARY KEY,
        MemberName NVARCHAR(100) NOT NULL,
        Birthday DATE NULL,
        MemberPhone NVARCHAR(20) NOT NULL UNIQUE,
        Points DECIMAL(18, 2) NOT NULL,
        MemberLevel NVARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'Orders', N'U') IS NULL
BEGIN
    CREATE TABLE Orders (
        OrderID NVARCHAR(40) NOT NULL PRIMARY KEY,
        StaffID NVARCHAR(32) NOT NULL,
        MemberID NVARCHAR(32) NULL,
        TotalAmount DECIMAL(18, 2) NOT NULL,
        ActualAmount DECIMAL(18, 2) NOT NULL,
        TransactionTime DATETIME2 NOT NULL,
        OrderStatus SMALLINT NOT NULL,
        CONSTRAINT FK_Orders_Staff
            FOREIGN KEY (StaffID) REFERENCES Staff (StaffID),
        CONSTRAINT FK_Orders_Members
            FOREIGN KEY (MemberID) REFERENCES Members (MemberID)
    );
END;

IF OBJECT_ID(N'OrderDetails', N'U') IS NULL
BEGIN
    CREATE TABLE OrderDetails (
        OrderDetailID BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        OrderID NVARCHAR(40) NOT NULL,
        BatchID NVARCHAR(40) NOT NULL,
        Quantity DECIMAL(18, 3) NOT NULL,
        SalesPrice DECIMAL(18, 2) NOT NULL,
        CONSTRAINT FK_OrderDetails_Orders
            FOREIGN KEY (OrderID) REFERENCES Orders (OrderID),
        CONSTRAINT FK_OrderDetails_ProductBatches
            FOREIGN KEY (BatchID) REFERENCES ProductBatches (BatchID)
    );
END;

IF OBJECT_ID(N'PromotionStrategies', N'U') IS NULL
BEGIN
    CREATE TABLE PromotionStrategies (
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
            FOREIGN KEY (ProductID) REFERENCES Products (ProductID)
    );
END;

IF OBJECT_ID(N'PromotionRelations', N'U') IS NULL
BEGIN
    CREATE TABLE PromotionRelations (
        RelationID BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        OrderID NVARCHAR(40) NOT NULL,
        StrategyID NVARCHAR(32) NOT NULL,
        DiscountAmount DECIMAL(18, 2) NOT NULL,
        CONSTRAINT FK_PromotionRelations_Orders
            FOREIGN KEY (OrderID) REFERENCES Orders (OrderID),
        CONSTRAINT FK_PromotionRelations_PromotionStrategies
            FOREIGN KEY (StrategyID) REFERENCES PromotionStrategies (StrategyID)
    );
END;

IF OBJECT_ID(N'SystemLogs', N'U') IS NULL
BEGIN
    CREATE TABLE SystemLogs (
        LogID BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        StaffID NVARCHAR(32) NOT NULL,
        OperationType NVARCHAR(50) NOT NULL,
        OperationDescription NVARCHAR(MAX) NOT NULL,
        OperationTime DATETIME2 NOT NULL,
        CONSTRAINT FK_SystemLogs_Staff
            FOREIGN KEY (StaffID) REFERENCES Staff (StaffID)
    );
END;

IF OBJECT_ID(N'HelpDoc', N'U') IS NULL
BEGIN
    CREATE TABLE HelpDoc (
        ModuleFileName NVARCHAR(255) NOT NULL PRIMARY KEY,
        HelpTitle NVARCHAR(120) NOT NULL,
        HelpContent NVARCHAR(MAX) NOT NULL
    );
END;
