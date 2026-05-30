from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

MIGRATION_SQL = Path(__file__).resolve().parents[2] / "sql" / "001_core_schema.sql"
CONSTRAINTS_SQL = (
    Path(__file__).resolve().parents[2] / "sql" / "002_constraints_and_reference_data.sql"
)

EXPECTED_BUSINESS_TABLES = [
    "HelpDoc",
    "Members",
    "OrderDetails",
    "Orders",
    "ProductBatches",
    "Products",
    "PromotionRelations",
    "PromotionStrategies",
    "Staff",
    "Suppliers",
    "SystemLogs",
]


def _mssql_url() -> str:
    url = os.getenv("PHASE22_MSSQL_URL") or os.getenv("DATABASE_URL") or ""
    if not url.startswith("mssql+"):
        pytest.skip(
            "Phase 22 SQL Server migration smoke tests require PHASE22_MSSQL_URL "
            "or a mssql+ DATABASE_URL."
        )
    return url


@pytest.fixture()
def admin_connection() -> Iterator[object]:
    engine = create_engine(_mssql_url(), isolation_level="AUTOCOMMIT", future=True)
    with engine.connect() as connection:
        yield connection
    engine.dispose()


@pytest.fixture()
def scratch_db(admin_connection) -> Iterator[str]:
    name = f"Phase22Smoke_{uuid.uuid4().hex[:10]}"
    admin_connection.exec_driver_sql(f"CREATE DATABASE [{name}]")
    try:
        yield name
    finally:
        admin_connection.exec_driver_sql("USE [master];")
        admin_connection.exec_driver_sql(
            f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE"
        )
        admin_connection.exec_driver_sql(f"DROP DATABASE [{name}]")


def _execute_migration(connection, database_name: str) -> None:
    script = MIGRATION_SQL.read_text(encoding="utf-8").replace("SupermarketDB", database_name)
    try:
        _exec_batch(connection, script)
    finally:
        connection.exec_driver_sql("USE [master];")


def _execute_constraints(connection, database_name: str) -> None:
    script = CONSTRAINTS_SQL.read_text(encoding="utf-8").replace(
        "SupermarketDB", database_name
    )
    try:
        _exec_batch(connection, script)
    finally:
        connection.exec_driver_sql("USE [master];")


def _execute_in_db(connection, database_name: str, sql: str) -> None:
    try:
        connection.exec_driver_sql(f"USE [{database_name}];")
        _exec_batch(connection, sql)
    finally:
        connection.exec_driver_sql("USE [master];")


def _exec_batch(connection, sql: str) -> None:
    cursor = connection.connection.driver_connection.cursor()
    try:
        cursor.execute(sql)
        while cursor.nextset():
            pass
    except Exception as exc:
        raise SQLAlchemyError(str(exc)) from exc
    finally:
        cursor.close()


def _scalar(connection, database_name: str, sql: str):
    try:
        connection.exec_driver_sql(f"USE [{database_name}];")
        return connection.exec_driver_sql(sql).scalar()
    finally:
        connection.exec_driver_sql("USE [master];")


def _rows(connection, database_name: str, sql: str) -> list[tuple]:
    try:
        connection.exec_driver_sql(f"USE [{database_name}];")
        return list(connection.exec_driver_sql(sql).all())
    finally:
        connection.exec_driver_sql("USE [master];")


def _create_legacy_schema(connection, database_name: str) -> None:
    _execute_in_db(
        connection,
        database_name,
        """
        CREATE TABLE Staff (
            StaffID NVARCHAR(32) NOT NULL PRIMARY KEY,
            StaffName NVARCHAR(100) NOT NULL,
            StaffAuth SMALLINT NOT NULL,
            Account NVARCHAR(50) NOT NULL UNIQUE,
            Password NVARCHAR(255) NOT NULL,
            EmploymentStatus SMALLINT NOT NULL,
            StaffPhone NVARCHAR(20) NULL
        );
        CREATE TABLE Suppliers (
            SupplierID NVARCHAR(32) NOT NULL PRIMARY KEY,
            CompanyName NVARCHAR(120) NOT NULL,
            ContactPerson NVARCHAR(80) NOT NULL,
            ContactPhone NVARCHAR(20) NOT NULL,
            BusinessStatus SMALLINT NOT NULL,
            Address NVARCHAR(255) NULL
        );
        CREATE TABLE Products (
            ProductID NVARCHAR(32) NOT NULL PRIMARY KEY,
            SupplierID NVARCHAR(32) NOT NULL,
            ProductName NVARCHAR(120) NOT NULL,
            Unit NVARCHAR(20) NOT NULL,
            RetailPrice DECIMAL(18, 2) NOT NULL,
            ProductStatus SMALLINT NOT NULL,
            Category NVARCHAR(80) NOT NULL
        );
        CREATE TABLE ProductBatches (
            BatchID NVARCHAR(40) NOT NULL PRIMARY KEY,
            ProductID NVARCHAR(32) NOT NULL,
            ManufactureDate DATE NOT NULL,
            ExpiryDate DATE NOT NULL,
            PurchasePrice DECIMAL(18, 2) NOT NULL,
            WarehouseStock DECIMAL(18, 3) NOT NULL,
            ShelfStock DECIMAL(18, 3) NOT NULL,
            ShelfLocation NVARCHAR(60) NULL
        );
        CREATE TABLE Orders (
            OrderID NVARCHAR(40) NOT NULL PRIMARY KEY,
            StaffID NVARCHAR(32) NOT NULL,
            MemberID NVARCHAR(32) NULL,
            TotalAmount DECIMAL(18, 2) NOT NULL,
            ActualAmount DECIMAL(18, 2) NOT NULL,
            TransactionTime DATETIME2 NOT NULL,
            OrderStatus SMALLINT NOT NULL
        );
        CREATE TABLE OrderDetails (
            OrderDetailID BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
            OrderID NVARCHAR(40) NOT NULL,
            BatchID NVARCHAR(40) NOT NULL,
            Quantity DECIMAL(18, 3) NOT NULL,
            SalesPrice DECIMAL(18, 2) NOT NULL
        );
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
            ProductID NVARCHAR(32) NULL
        );
        """,
    )


def _seed_legacy_valid_data(connection, database_name: str) -> None:
    _execute_in_db(
        connection,
        database_name,
        """
        INSERT INTO Staff VALUES (N'A001', N'Admin', 0, N'admin', N'x', 1, NULL);
        INSERT INTO Suppliers VALUES (N'SUP1', N'Supplier', N'Li', N'021', 0, NULL);
        INSERT INTO Products VALUES (N'PRD1', N'SUP1', N'Milk', N'盒', 12.50, 0, N'Dairy');
        INSERT INTO ProductBatches
            (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice,
             WarehouseStock, ShelfStock, ShelfLocation)
        VALUES
            (N'B-OLD', N'PRD1', '2026-01-01', '2026-12-31', 8.00, 2.000, 3.000, NULL);
        INSERT INTO Orders VALUES (N'ORD1', N'A001', NULL, 12.50, 12.50, '2026-05-01', 0);
        INSERT INTO OrderDetails (OrderID, BatchID, Quantity, SalesPrice)
            VALUES (N'ORD1', N'B-OLD', 1.000, 12.50);
        INSERT INTO PromotionStrategies
            (StrategyID, StrategyName, DiscountType, DiscountValue, ThresholdAmount,
             MemberLevelReq, StartTime, EndTime, Status, Remarks, ProductID)
        VALUES
            (N'PROMO-PERM', N'Permanent', N'discount', 0.10, 100.00,
             NULL, '2026-01-01', '9999-12-31', 1, NULL, NULL),
            (N'PROMO-NORMAL', N'Normal', N'discount', 0.10, 100.00,
             NULL, '2026-01-01', '2026-06-01', 1, NULL, NULL);
        """,
    )


def _create_legacy_performance_indexes(connection, database_name: str) -> None:
    _execute_in_db(
        connection,
        database_name,
        """
        CREATE NONCLUSTERED INDEX IX_OrderDetails_OrderID
            ON OrderDetails (OrderID, OrderDetailID)
            INCLUDE (BatchID, Quantity, SalesPrice);
        CREATE NONCLUSTERED INDEX IX_OrderDetails_BatchID
            ON OrderDetails (BatchID, OrderDetailID)
            INCLUDE (OrderID, Quantity, SalesPrice);
        CREATE NONCLUSTERED INDEX IX_ProductBatches_Product_Expiry
            ON ProductBatches (ProductID, ExpiryDate, BatchID)
            INCLUDE (ShelfStock, WarehouseStock, ShelfLocation, ManufactureDate, PurchasePrice);
        CREATE NONCLUSTERED INDEX IX_ProductBatches_Expiry_Shelf
            ON ProductBatches (ExpiryDate, ShelfStock, BatchID)
            INCLUDE (ProductID, WarehouseStock, ShelfLocation);
        """,
    )


def test_batch_status_backfills_legacy_rows(admin_connection, scratch_db) -> None:
    _create_legacy_schema(admin_connection, scratch_db)
    _seed_legacy_valid_data(admin_connection, scratch_db)

    _execute_migration(admin_connection, scratch_db)

    assert _scalar(admin_connection, scratch_db, "SELECT BatchStatus FROM ProductBatches") == 1


def test_batch_status_default_and_check(admin_connection, scratch_db) -> None:
    _execute_migration(admin_connection, scratch_db)
    _execute_in_db(
        admin_connection,
        scratch_db,
        """
        INSERT INTO Suppliers VALUES (N'SUP1', N'Supplier', N'Li', N'021', 0, NULL);
        INSERT INTO Products VALUES (N'PRD1', N'SUP1', N'Milk', N'盒', 12.50, 0, N'Dairy');
        INSERT INTO ProductBatches
            (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice,
             WarehouseStock, ShelfStock)
        VALUES (N'B-DEFAULT', N'PRD1', '2026-01-01', '2026-12-31', 8.00, 0, 0);
        """,
    )

    assert (
        _scalar(
            admin_connection,
            scratch_db,
            "SELECT BatchStatus FROM ProductBatches WHERE BatchID = N'B-DEFAULT'",
        )
        == 1
    )
    with pytest.raises(SQLAlchemyError):
        _execute_in_db(
            admin_connection,
            scratch_db,
            """
            INSERT INTO ProductBatches
                (BatchID, ProductID, ManufactureDate, ExpiryDate, PurchasePrice,
                 WarehouseStock, ShelfStock, BatchStatus)
            VALUES (N'B-BAD', N'PRD1', '2026-01-01', '2026-12-31', 8.00, 0, 0, 2);
            """,
        )


def test_is_permanent_migrates_legacy_sentinel(admin_connection, scratch_db) -> None:
    _create_legacy_schema(admin_connection, scratch_db)
    _seed_legacy_valid_data(admin_connection, scratch_db)

    _execute_migration(admin_connection, scratch_db)

    rows = _rows(
        admin_connection,
        scratch_db,
        """
        SELECT StrategyID, IsPermanent, EndTime
        FROM PromotionStrategies
        ORDER BY StrategyID
        """,
    )
    assert rows[0][0] == "PROMO-NORMAL"
    assert rows[0][1] is False
    assert rows[0][2] is not None
    assert rows[1] == ("PROMO-PERM", True, None)


def test_is_permanent_check_rejects_invalid_shapes(admin_connection, scratch_db) -> None:
    _execute_migration(admin_connection, scratch_db)
    invalid_values = (
        "(N'PROMO-NO-END', N'No End', N'discount', 0.10, 100.00, NULL, "
        "'2026-01-01', NULL, 0, 1, NULL, NULL)",
        "(N'PROMO-BAD-RANGE', N'Bad Range', N'discount', 0.10, 100.00, NULL, "
        "'2026-02-01', '2026-01-01', 0, 1, NULL, NULL)",
        "(N'PROMO-MIXED', N'Mixed', N'discount', 0.10, 100.00, NULL, "
        "'2026-01-01', '2026-06-01', 1, 1, NULL, NULL)",
    )
    for values in invalid_values:
        with pytest.raises(SQLAlchemyError):
            _execute_in_db(
                admin_connection,
                scratch_db,
                f"""
                INSERT INTO PromotionStrategies
                    (StrategyID, StrategyName, DiscountType, DiscountValue,
                     ThresholdAmount, MemberLevelReq, StartTime, EndTime,
                     IsPermanent, Status, Remarks, ProductID)
                VALUES {values};
                """,
            )


def test_quantity_fractional_data_blocks_migration(admin_connection, scratch_db) -> None:
    _create_legacy_schema(admin_connection, scratch_db)
    _seed_legacy_valid_data(admin_connection, scratch_db)
    _execute_in_db(admin_connection, scratch_db, "UPDATE OrderDetails SET Quantity = 1.500;")

    with pytest.raises(SQLAlchemyError, match="OrderDetails"):
        _execute_migration(admin_connection, scratch_db)


def test_quantity_int_range_blocks_before_fractional_check(admin_connection, scratch_db) -> None:
    _create_legacy_schema(admin_connection, scratch_db)
    _seed_legacy_valid_data(admin_connection, scratch_db)
    _execute_in_db(admin_connection, scratch_db, "UPDATE OrderDetails SET Quantity = 3000000000;")

    with pytest.raises(SQLAlchemyError, match="超出 INT 范围"):
        _execute_migration(admin_connection, scratch_db)


def test_quantity_integer_data_migrates_to_int(admin_connection, scratch_db) -> None:
    _create_legacy_schema(admin_connection, scratch_db)
    _seed_legacy_valid_data(admin_connection, scratch_db)

    _execute_migration(admin_connection, scratch_db)

    assert (
        _scalar(
            admin_connection,
            scratch_db,
            "SELECT system_type_id FROM sys.columns "
            "WHERE object_id = OBJECT_ID(N'OrderDetails') AND name = N'Quantity'",
        )
        == 56
    )


def test_quantity_migration_handles_existing_performance_indexes(
    admin_connection,
    scratch_db,
) -> None:
    _create_legacy_schema(admin_connection, scratch_db)
    _seed_legacy_valid_data(admin_connection, scratch_db)
    _create_legacy_performance_indexes(admin_connection, scratch_db)

    _execute_migration(admin_connection, scratch_db)

    rows = _rows(
        admin_connection,
        scratch_db,
        """
        SELECT OBJECT_NAME(object_id), name, system_type_id
        FROM sys.columns
        WHERE (
                object_id = OBJECT_ID(N'ProductBatches')
                AND name IN (N'WarehouseStock', N'ShelfStock')
              )
           OR (
                object_id = OBJECT_ID(N'OrderDetails')
                AND name = N'Quantity'
              )
        ORDER BY OBJECT_NAME(object_id), name;
        """,
    )
    assert rows == [
        ("OrderDetails", "Quantity", 56),
        ("ProductBatches", "ShelfStock", 56),
        ("ProductBatches", "WarehouseStock", 56),
    ]


def test_full_migration_is_idempotent(admin_connection, scratch_db) -> None:
    _create_legacy_schema(admin_connection, scratch_db)
    _seed_legacy_valid_data(admin_connection, scratch_db)

    _execute_migration(admin_connection, scratch_db)
    first_snapshot = _rows(
        admin_connection,
        scratch_db,
        "SELECT BatchID, WarehouseStock, ShelfStock, BatchStatus FROM ProductBatches",
    )
    _execute_migration(admin_connection, scratch_db)

    assert _rows(
        admin_connection,
        scratch_db,
        "SELECT BatchID, WarehouseStock, ShelfStock, BatchStatus FROM ProductBatches",
    ) == first_snapshot


def test_fresh_create_uses_int_quantity_schema(
    admin_connection,
    scratch_db,
) -> None:
    _execute_migration(admin_connection, scratch_db)
    rows = _rows(
        admin_connection,
        scratch_db,
        """
        SELECT OBJECT_NAME(object_id), name, system_type_id
        FROM sys.columns
        WHERE (
                object_id = OBJECT_ID(N'ProductBatches')
                AND name IN (N'WarehouseStock', N'ShelfStock')
              )
           OR (
                object_id = OBJECT_ID(N'OrderDetails')
                AND name = N'Quantity'
              )
        ORDER BY OBJECT_NAME(object_id), name;
        """,
    )

    assert rows == [
        ("OrderDetails", "Quantity", 56),
        ("ProductBatches", "ShelfStock", 56),
        ("ProductBatches", "WarehouseStock", 56),
    ]


def test_constraints_script_creates_only_required_business_tables(
    admin_connection,
    scratch_db,
) -> None:
    _execute_migration(admin_connection, scratch_db)
    _execute_constraints(admin_connection, scratch_db)

    tables = _rows(
        admin_connection,
        scratch_db,
        """
        SELECT TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_SCHEMA = N'dbo'
          AND TABLE_TYPE = N'BASE TABLE'
        ORDER BY TABLE_NAME;
        """,
    )
    ref_objects = _rows(
        admin_connection,
        scratch_db,
        """
        SELECT type_desc, name
        FROM sys.objects
        WHERE schema_id = SCHEMA_ID(N'dbo')
          AND name LIKE N'Ref%'
        ORDER BY type_desc, name;
        """,
    )

    assert [row[0] for row in tables] == EXPECTED_BUSINESS_TABLES
    assert ref_objects == []


def test_constraints_script_drops_legacy_ref_tables_and_foreign_keys(
    admin_connection,
    scratch_db,
) -> None:
    _execute_migration(admin_connection, scratch_db)
    _execute_in_db(
        admin_connection,
        scratch_db,
        """
        CREATE TABLE dbo.RefEmploymentStatus (
            StatusCode SMALLINT NOT NULL PRIMARY KEY,
            StatusName NVARCHAR(30) NOT NULL UNIQUE
        );
        INSERT INTO dbo.RefEmploymentStatus (StatusCode, StatusName)
        VALUES (0, N'Inactive'), (1, N'Active');
        ALTER TABLE dbo.Staff
            ADD CONSTRAINT FK_Staff_RefEmploymentStatus
            FOREIGN KEY (EmploymentStatus)
            REFERENCES dbo.RefEmploymentStatus (StatusCode);
        """,
    )

    _execute_constraints(admin_connection, scratch_db)

    assert (
        _scalar(
            admin_connection,
            scratch_db,
            "SELECT OBJECT_ID(N'dbo.RefEmploymentStatus', N'U')",
        )
        is None
    )
    assert (
        _scalar(
            admin_connection,
            scratch_db,
            """
            SELECT OBJECT_ID(N'dbo.FK_Staff_RefEmploymentStatus', N'F')
            """,
        )
        is None
    )


def test_constraints_script_keeps_status_check_constraints(
    admin_connection,
    scratch_db,
) -> None:
    _execute_migration(admin_connection, scratch_db)
    _execute_constraints(admin_connection, scratch_db)

    with pytest.raises(SQLAlchemyError):
        _execute_in_db(
            admin_connection,
            scratch_db,
            """
            INSERT INTO dbo.Staff
                (StaffID, StaffName, StaffAuth, Account, Password,
                 EmploymentStatus, StaffPhone)
            VALUES (N'BADSTATUS', N'Bad Status', 0, N'badstatus', N'x', 9, NULL);
            """,
        )


def test_create_and_alter_paths_have_matching_phase22_schema(admin_connection, scratch_db) -> None:
    legacy_db = scratch_db
    fresh_db = f"Phase22Fresh_{uuid.uuid4().hex[:10]}"
    admin_connection.exec_driver_sql(f"CREATE DATABASE [{fresh_db}]")
    try:
        _create_legacy_schema(admin_connection, legacy_db)
        _seed_legacy_valid_data(admin_connection, legacy_db)
        _execute_migration(admin_connection, legacy_db)
        _execute_migration(admin_connection, fresh_db)

        schema_query = """
        SELECT t.name, c.name, c.system_type_id, c.is_nullable,
               COALESCE(dc.definition, N'') AS default_definition
        FROM sys.tables AS t
        JOIN sys.columns AS c ON c.object_id = t.object_id
        LEFT JOIN sys.default_constraints AS dc
          ON dc.parent_object_id = c.object_id
         AND dc.parent_column_id = c.column_id
        WHERE t.name IN (N'ProductBatches', N'PromotionStrategies', N'OrderDetails')
          AND c.name IN (N'WarehouseStock', N'ShelfStock', N'BatchStatus',
                         N'EndTime', N'IsPermanent', N'Quantity')
        ORDER BY t.name, c.name;
        """
        checks_query = """
        SELECT OBJECT_NAME(parent_object_id), name, definition
        FROM sys.check_constraints
        WHERE parent_object_id IN (
            OBJECT_ID(N'ProductBatches'),
            OBJECT_ID(N'PromotionStrategies'),
            OBJECT_ID(N'OrderDetails')
        )
        ORDER BY OBJECT_NAME(parent_object_id), name;
        """
        assert _rows(admin_connection, legacy_db, schema_query) == _rows(
            admin_connection,
            fresh_db,
            schema_query,
        )
        assert _rows(admin_connection, legacy_db, checks_query) == _rows(
            admin_connection,
            fresh_db,
            checks_query,
        )
    finally:
        admin_connection.exec_driver_sql("USE [master];")
        admin_connection.exec_driver_sql(
            f"ALTER DATABASE [{fresh_db}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE"
        )
        admin_connection.exec_driver_sql(f"DROP DATABASE [{fresh_db}]")
