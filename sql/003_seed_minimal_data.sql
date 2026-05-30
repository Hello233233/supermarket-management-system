SET NOCOUNT ON;

USE SupermarketDB;

BEGIN TRANSACTION;

/*
    Minimal legal seed data for the current Flask/SQLAlchemy implementation.

    Notes on adjustments from the initial conceptual design:
    - StaffAuth uses the project's enum values: 0=Admin, 1=Cashier, 2=Warehouse, 3=Finance.
    - EmploymentStatus / BusinessStatus / ProductStatus use Python enum values
      constrained by SQL CHECK constraints.
    - MemberLevel is stored as text, not a numeric code.
    - OrderStatus uses 0=Completed.
    - Promotion type uses text codes: discount / reduction / bogo.
    - OrderDetails.OrderDetailID and PromotionRelations.RelationID are IDENTITY columns,
      so they are not inserted as custom business IDs.
    - Staff passwords are stored as Werkzeug hashes, not plaintext.
    - The seeded order is made numerically consistent with its detail rows and promotion:
      2 x 10.99 = 21.98 total, discount 10.99, actual paid 10.99.
    - Current shelf stock is seeded as 48 to remain consistent with the completed
      order that already consumed 2 units from the shelf batch.
*/

IF NOT EXISTS (SELECT 1 FROM Staff WHERE StaffID = N'M1001')
BEGIN
    INSERT INTO Staff (
        StaffID,
        StaffName,
        StaffAuth,
        Account,
        Password,
        EmploymentStatus,
        StaffPhone
    )
    VALUES (
        N'M1001',
        N'张三',
        0,
        N'Zhang',
        N'scrypt:32768:8:1$OksBVrZ1OJ4JWruY$3b93f2eb7ebe1c9b491a9cccd87ad0bb64d71d29249bb788d634a8e2c9f2be461435283dcfb4047e5166dc851d9b5de035f831fbc0d6ab374fef8ae678b6282f',
        1,
        N'13501234567'
    );
END;

IF NOT EXISTS (SELECT 1 FROM Staff WHERE StaffID = N'M1002')
BEGIN
    INSERT INTO Staff (
        StaffID,
        StaffName,
        StaffAuth,
        Account,
        Password,
        EmploymentStatus,
        StaffPhone
    )
    VALUES (
        N'M1002',
        N'王五',
        1,
        N'cashier01',
        N'scrypt:32768:8:1$IHDR2TKVEWdfHiCt$4ace025cd7a4b043d8d9c5271c18856f2aeecb1b8aeea6b40ba1f8dda1285f6224a371f8d9702f334e181ede32f1beca7dde7d1fef4d9ffc21d642b2a307254d',
        1,
        N'13500000002'
    );
END;

IF NOT EXISTS (SELECT 1 FROM Suppliers WHERE SupplierID = N'G0001')
BEGIN
    INSERT INTO Suppliers (
        SupplierID,
        CompanyName,
        ContactPerson,
        ContactPhone,
        BusinessStatus,
        Address
    )
    VALUES (
        N'G0001',
        N'上海康师傅方便面有限公司',
        N'李四',
        N'13976543210',
        0,
        N'上海市某区某路某号楼'
    );
END;

IF NOT EXISTS (SELECT 1 FROM Products WHERE ProductID = N'S00001')
BEGIN
    INSERT INTO Products (
        ProductID,
        SupplierID,
        ProductName,
        Unit,
        RetailPrice,
        ProductStatus,
        Category
    )
    VALUES (
        N'S00001',
        N'G0001',
        N'康师傅红烧牛肉面',
        N'500g/桶',
        10.99,
        0,
        N'方便食品'
    );
END;

IF NOT EXISTS (SELECT 1 FROM ProductBatches WHERE BatchID = N'BAT202603120012')
BEGIN
    INSERT INTO ProductBatches (
        BatchID,
        ProductID,
        ManufactureDate,
        ExpiryDate,
        PurchasePrice,
        WarehouseStock,
        ShelfStock,
        ShelfLocation
    )
    VALUES (
        N'BAT202603120012',
        N'S00001',
        '2026-01-01',
        '2027-01-01',
        6.50,
        400,
        48,
        N'A-01-01'
    );
END;

IF NOT EXISTS (SELECT 1 FROM Members WHERE MemberID = N'VIP202212310001')
BEGIN
    INSERT INTO Members (
        MemberID,
        MemberName,
        Birthday,
        MemberPhone,
        Points,
        MemberLevel
    )
    VALUES (
        N'VIP202212310001',
        N'李二',
        '1999-03-14',
        N'16824681357',
        2345.00,
        N'gold'
    );
END;

IF NOT EXISTS (SELECT 1 FROM PromotionStrategies WHERE StrategyID = N'DIS2026-01')
BEGIN
    INSERT INTO PromotionStrategies (
        StrategyID,
        StrategyName,
        DiscountType,
        DiscountValue,
        ThresholdAmount,
        MemberLevelReq,
        StartTime,
        EndTime,
        Status,
        Remarks,
        ProductID
    )
    VALUES (
        N'DIS2026-01',
        N'康师傅红烧牛肉面买一送一活动',
        N'bogo',
        NULL,
        0.00,
        NULL,
        '2026-04-01T00:00:00',
        '2026-04-30T23:59:59',
        1,
        N'示例促销：单品买一送一，供正式项目联调使用。',
        N'S00001'
    );
END;

IF NOT EXISTS (SELECT 1 FROM Orders WHERE OrderID = N'ORD202604010001')
BEGIN
    INSERT INTO Orders (
        OrderID,
        StaffID,
        MemberID,
        TotalAmount,
        ActualAmount,
        TransactionTime,
        OrderStatus
    )
    VALUES (
        N'ORD202604010001',
        N'M1002',
        N'VIP202212310001',
        21.98,
        10.99,
        '2026-04-01T15:11:12',
        0
    );
END;

IF NOT EXISTS (
    SELECT 1
    FROM OrderDetails
    WHERE OrderID = N'ORD202604010001'
      AND BatchID = N'BAT202603120012'
      AND Quantity = 2
      AND SalesPrice = 10.99
)
BEGIN
    INSERT INTO OrderDetails (
        OrderID,
        BatchID,
        Quantity,
        SalesPrice
    )
    VALUES (
        N'ORD202604010001',
        N'BAT202603120012',
        2,
        10.99
    );
END;

IF NOT EXISTS (
    SELECT 1
    FROM PromotionRelations
    WHERE OrderID = N'ORD202604010001'
      AND StrategyID = N'DIS2026-01'
      AND DiscountAmount = 10.99
)
BEGIN
    INSERT INTO PromotionRelations (
        OrderID,
        StrategyID,
        DiscountAmount
    )
    VALUES (
        N'ORD202604010001',
        N'DIS2026-01',
        10.99
    );
END;

IF NOT EXISTS (
    SELECT 1
    FROM SystemLogs
    WHERE StaffID = N'M1001'
      AND OperationType = N'system.seed'
      AND OperationDescription LIKE N'%003_seed_minimal_data%'
)
BEGIN
    INSERT INTO SystemLogs (
        StaffID,
        OperationType,
        OperationDescription,
        OperationTime
    )
    VALUES (
        N'M1001',
        N'system.seed',
        N'Inserted minimal seed data via sql/003_seed_minimal_data.sql',
        SYSDATETIME()
    );
END;

COMMIT TRANSACTION;
