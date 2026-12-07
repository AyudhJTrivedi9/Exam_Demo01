-- ============================================================
-- Agmarknet Automation - Manual database setup script
-- ============================================================
-- You normally do NOT need to run this by hand: database.py's
-- create_tables() does this automatically on every run. This script is
-- provided so you can also create everything manually in SSMS / Azure
-- Data Studio, connecting exactly like your screenshot:
--   Server name    : (localdb)\MSSQLLocalDB
--   Authentication : Windows Authentication
-- ============================================================

IF DB_ID('AgmarknetDB') IS NULL
BEGIN
    CREATE DATABASE AgmarknetDB;
END
GO

USE AgmarknetDB;
GO

IF OBJECT_ID('dbo.MarketPrices', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.MarketPrices (
        id            INT IDENTITY(1,1) PRIMARY KEY,
        state         NVARCHAR(100) NOT NULL,
        district      NVARCHAR(100) NOT NULL,
        market        NVARCHAR(150) NOT NULL,
        commodity     NVARCHAR(100) NOT NULL,
        variety       NVARCHAR(100) NOT NULL,
        grade         NVARCHAR(50)  NOT NULL,
        arrival_date  DATE          NOT NULL,
        min_price     FLOAT         NULL,
        max_price     FLOAT         NULL,
        modal_price   FLOAT         NULL,
        created_at    DATETIME      NOT NULL DEFAULT (GETDATE()),

        CONSTRAINT UQ_MarketPrices_NaturalKey
            UNIQUE (market, commodity, variety, grade, arrival_date)
    );
END
GO

-- Helpful index for report queries filtered by date
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes WHERE name = 'IX_MarketPrices_ArrivalDate'
)
BEGIN
    CREATE INDEX IX_MarketPrices_ArrivalDate ON dbo.MarketPrices (arrival_date);
END
GO
