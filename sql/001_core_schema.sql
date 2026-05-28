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
        WarehouseStock INT NOT NULL,
        ShelfStock INT NOT NULL,
        ShelfLocation NVARCHAR(60) NULL,
        BatchStatus SMALLINT NOT NULL
            CONSTRAINT DF_ProductBatches_BatchStatus DEFAULT 1,
        CONSTRAINT FK_ProductBatches_Products
            FOREIGN KEY (ProductID) REFERENCES Products (ProductID),
        CONSTRAINT CK_ProductBatches_BatchStatus
            CHECK (BatchStatus IN (0, 1))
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
        Quantity INT NOT NULL,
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
        EndTime DATETIME2 NULL,
        IsPermanent BIT NOT NULL
            CONSTRAINT DF_PromotionStrategies_IsPermanent DEFAULT 0,
        Status SMALLINT NOT NULL,
        Remarks NVARCHAR(255) NULL,
        ProductID NVARCHAR(32) NULL,
        CONSTRAINT FK_PromotionStrategies_Products
            FOREIGN KEY (ProductID) REFERENCES Products (ProductID),
        CONSTRAINT CK_PromotionStrategies_IsPermanent_EndTime
            CHECK (
                (IsPermanent = 1 AND EndTime IS NULL)
                OR
                (IsPermanent = 0 AND EndTime IS NOT NULL AND EndTime >= StartTime)
            )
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

/* Phase 22 schema convergence migrations for existing databases. */

/* T192: ProductBatches.BatchStatus. */
IF OBJECT_ID(N'ProductBatches', N'U') IS NOT NULL
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = OBJECT_ID(N'ProductBatches')
          AND name = N'BatchStatus'
    )
    BEGIN
        ALTER TABLE ProductBatches ADD BatchStatus SMALLINT NULL;
    END;

    IF EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = OBJECT_ID(N'ProductBatches')
          AND name = N'BatchStatus'
          AND is_nullable = 1
    )
    BEGIN
        EXEC(N'UPDATE ProductBatches SET BatchStatus = 1 WHERE BatchStatus IS NULL;');
    END;

    IF EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = OBJECT_ID(N'ProductBatches')
          AND name = N'BatchStatus'
          AND is_nullable = 1
    )
    BEGIN
        EXEC(N'ALTER TABLE ProductBatches ALTER COLUMN BatchStatus SMALLINT NOT NULL;');
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.default_constraints
        WHERE parent_object_id = OBJECT_ID(N'ProductBatches')
          AND col_name(parent_object_id, parent_column_id) = N'BatchStatus'
    )
    BEGIN
        EXEC(N'ALTER TABLE ProductBatches
            ADD CONSTRAINT DF_ProductBatches_BatchStatus DEFAULT 1 FOR BatchStatus;');
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.check_constraints
        WHERE parent_object_id = OBJECT_ID(N'ProductBatches')
          AND name = N'CK_ProductBatches_BatchStatus'
    )
    BEGIN
        EXEC(N'ALTER TABLE ProductBatches
            ADD CONSTRAINT CK_ProductBatches_BatchStatus CHECK (BatchStatus IN (0, 1));');
    END;
END;

/* T206: PromotionStrategies.IsPermanent and nullable EndTime. */
IF OBJECT_ID(N'PromotionStrategies', N'U') IS NOT NULL
BEGIN
    IF EXISTS (
        SELECT 1
        FROM sys.check_constraints
        WHERE parent_object_id = OBJECT_ID(N'PromotionStrategies')
          AND name = N'CK_PromotionStrategies_IsPermanent_EndTime'
    )
    BEGIN
        ALTER TABLE PromotionStrategies DROP CONSTRAINT CK_PromotionStrategies_IsPermanent_EndTime;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = OBJECT_ID(N'PromotionStrategies')
          AND name = N'IsPermanent'
    )
    BEGIN
        ALTER TABLE PromotionStrategies ADD IsPermanent BIT NULL;
    END;

    EXEC(N'UPDATE PromotionStrategies
        SET IsPermanent = 1
        WHERE IsPermanent IS NULL
          AND EndTime >= ''9999-01-01'';');

    EXEC(N'UPDATE PromotionStrategies
        SET IsPermanent = 0
        WHERE IsPermanent IS NULL;');

    IF EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = OBJECT_ID(N'PromotionStrategies')
          AND name = N'EndTime'
          AND is_nullable = 0
    )
    BEGIN
        ALTER TABLE PromotionStrategies ALTER COLUMN EndTime DATETIME2 NULL;
    END;

    EXEC(N'UPDATE PromotionStrategies
        SET EndTime = NULL
        WHERE IsPermanent = 1
          AND EndTime IS NOT NULL;');

    IF EXISTS (
        SELECT 1
        FROM sys.columns
        WHERE object_id = OBJECT_ID(N'PromotionStrategies')
          AND name = N'IsPermanent'
          AND is_nullable = 1
    )
    BEGIN
        EXEC(N'ALTER TABLE PromotionStrategies ALTER COLUMN IsPermanent BIT NOT NULL;');
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.default_constraints
        WHERE parent_object_id = OBJECT_ID(N'PromotionStrategies')
          AND col_name(parent_object_id, parent_column_id) = N'IsPermanent'
    )
    BEGIN
        EXEC(N'ALTER TABLE PromotionStrategies
            ADD CONSTRAINT DF_PromotionStrategies_IsPermanent DEFAULT 0 FOR IsPermanent;');
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.check_constraints
        WHERE parent_object_id = OBJECT_ID(N'PromotionStrategies')
          AND name = N'CK_PromotionStrategies_IsPermanent_EndTime'
    )
    BEGIN
        EXEC(N'ALTER TABLE PromotionStrategies
            ADD CONSTRAINT CK_PromotionStrategies_IsPermanent_EndTime
                CHECK (
                    (IsPermanent = 1 AND EndTime IS NULL)
                    OR
                    (IsPermanent = 0 AND EndTime IS NOT NULL AND EndTime >= StartTime)
                );');
    END;
END;

/* T214: integer quantity columns. */
IF OBJECT_ID(N'ProductBatches', N'U') IS NOT NULL
   AND OBJECT_ID(N'OrderDetails', N'U') IS NOT NULL
BEGIN
    IF EXISTS (
        SELECT 1
        FROM ProductBatches
        WHERE WarehouseStock > 2147483647
           OR ShelfStock > 2147483647
           OR WarehouseStock < -2147483648
           OR ShelfStock < -2147483648
    )
    BEGIN
        ;THROW 50001, 'ProductBatches 库存值超出 INT 范围（-2,147,483,648 ~ 2,147,483,647），无法迁移。', 1;
    END;

    IF EXISTS (
        SELECT 1
        FROM ProductBatches
        WHERE WarehouseStock != CAST(WarehouseStock AS INT)
           OR ShelfStock != CAST(ShelfStock AS INT)
    )
    BEGIN
        ;THROW 50002, 'ProductBatches 存在非整数库存数据，无法迁移为 INT。请先清理数据。', 1;
    END;

    IF EXISTS (
        SELECT 1
        FROM OrderDetails
        WHERE Quantity > 2147483647
           OR Quantity < -2147483648
    )
    BEGIN
        ;THROW 50003, 'OrderDetails 数量值超出 INT 范围。', 1;
    END;

    IF EXISTS (
        SELECT 1
        FROM OrderDetails
        WHERE Quantity != CAST(Quantity AS INT)
    )
    BEGIN
        ;THROW 50004, 'OrderDetails 存在非整数数量数据，无法迁移为 INT。请先清理数据。', 1;
    END;

    BEGIN TRY
        BEGIN TRANSACTION;

        IF EXISTS (
            SELECT 1
            FROM sys.indexes
            WHERE object_id = OBJECT_ID(N'ProductBatches')
              AND name = N'IX_ProductBatches_Product_Expiry'
        )
        AND EXISTS (
            SELECT 1
            FROM sys.columns
            WHERE object_id = OBJECT_ID(N'ProductBatches')
              AND name IN (N'WarehouseStock', N'ShelfStock')
              AND system_type_id IN (106, 108)
        )
        BEGIN
            DROP INDEX IX_ProductBatches_Product_Expiry ON ProductBatches;
        END;

        IF EXISTS (
            SELECT 1
            FROM sys.indexes
            WHERE object_id = OBJECT_ID(N'ProductBatches')
              AND name = N'IX_ProductBatches_Expiry_Shelf'
        )
        AND EXISTS (
            SELECT 1
            FROM sys.columns
            WHERE object_id = OBJECT_ID(N'ProductBatches')
              AND name IN (N'WarehouseStock', N'ShelfStock')
              AND system_type_id IN (106, 108)
        )
        BEGIN
            DROP INDEX IX_ProductBatches_Expiry_Shelf ON ProductBatches;
        END;

        IF EXISTS (
            SELECT 1
            FROM sys.indexes
            WHERE object_id = OBJECT_ID(N'OrderDetails')
              AND name = N'IX_OrderDetails_OrderID'
        )
        AND EXISTS (
            SELECT 1
            FROM sys.columns
            WHERE object_id = OBJECT_ID(N'OrderDetails')
              AND name = N'Quantity'
              AND system_type_id IN (106, 108)
        )
        BEGIN
            DROP INDEX IX_OrderDetails_OrderID ON OrderDetails;
        END;

        IF EXISTS (
            SELECT 1
            FROM sys.indexes
            WHERE object_id = OBJECT_ID(N'OrderDetails')
              AND name = N'IX_OrderDetails_BatchID'
        )
        AND EXISTS (
            SELECT 1
            FROM sys.columns
            WHERE object_id = OBJECT_ID(N'OrderDetails')
              AND name = N'Quantity'
              AND system_type_id IN (106, 108)
        )
        BEGIN
            DROP INDEX IX_OrderDetails_BatchID ON OrderDetails;
        END;

        IF EXISTS (
            SELECT 1
            FROM sys.check_constraints
            WHERE parent_object_id = OBJECT_ID(N'ProductBatches')
              AND name = N'CK_ProductBatches_Stocks'
        )
        AND EXISTS (
            SELECT 1
            FROM sys.columns
            WHERE object_id = OBJECT_ID(N'ProductBatches')
              AND name IN (N'WarehouseStock', N'ShelfStock')
              AND system_type_id IN (106, 108)
        )
        BEGIN
            ALTER TABLE ProductBatches DROP CONSTRAINT CK_ProductBatches_Stocks;
        END;

        IF EXISTS (
            SELECT 1
            FROM sys.check_constraints
            WHERE parent_object_id = OBJECT_ID(N'OrderDetails')
              AND name = N'CK_OrderDetails_QuantityAndPrice'
        )
        AND EXISTS (
            SELECT 1
            FROM sys.columns
            WHERE object_id = OBJECT_ID(N'OrderDetails')
              AND name = N'Quantity'
              AND system_type_id IN (106, 108)
        )
        BEGIN
            ALTER TABLE OrderDetails DROP CONSTRAINT CK_OrderDetails_QuantityAndPrice;
        END;

        IF EXISTS (
            SELECT 1
            FROM sys.columns
            WHERE object_id = OBJECT_ID(N'ProductBatches')
              AND name = N'WarehouseStock'
              AND system_type_id IN (106, 108)
        )
        BEGIN
            ALTER TABLE ProductBatches ALTER COLUMN WarehouseStock INT NOT NULL;
        END;

        IF EXISTS (
            SELECT 1
            FROM sys.columns
            WHERE object_id = OBJECT_ID(N'ProductBatches')
              AND name = N'ShelfStock'
              AND system_type_id IN (106, 108)
        )
        BEGIN
            ALTER TABLE ProductBatches ALTER COLUMN ShelfStock INT NOT NULL;
        END;

        IF EXISTS (
            SELECT 1
            FROM sys.columns
            WHERE object_id = OBJECT_ID(N'OrderDetails')
              AND name = N'Quantity'
              AND system_type_id IN (106, 108)
        )
        BEGIN
            ALTER TABLE OrderDetails ALTER COLUMN Quantity INT NOT NULL;
        END;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.check_constraints
            WHERE parent_object_id = OBJECT_ID(N'ProductBatches')
              AND name = N'CK_ProductBatches_Stocks'
        )
        BEGIN
            ALTER TABLE ProductBatches
                ADD CONSTRAINT CK_ProductBatches_Stocks CHECK (WarehouseStock >= 0 AND ShelfStock >= 0);
        END;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.check_constraints
            WHERE parent_object_id = OBJECT_ID(N'OrderDetails')
              AND name = N'CK_OrderDetails_QuantityAndPrice'
        )
        BEGIN
            ALTER TABLE OrderDetails
                ADD CONSTRAINT CK_OrderDetails_QuantityAndPrice CHECK (Quantity > 0 AND SalesPrice >= 0);
        END;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0
            ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
END;
