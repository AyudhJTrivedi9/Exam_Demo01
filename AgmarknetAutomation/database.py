"""
database.py
-----------
All SQL Server LocalDB interaction lives here:

  * create_database_if_not_exists()  -> creates AgmarknetDB the first time
  * create_tables()                  -> creates MarketPrices table (idempotent)
  * insert_dataframe(df)             -> bulk-inserts rows, skipping duplicates
  * fetch_all_records() / fetch_records_between_dates()  -> used by reports

Duplicate prevention strategy
------------------------------
A record is considered a duplicate if the combination of
(market, commodity, variety, grade, arrival_date) already exists.
This mirrors how Agmarknet itself publishes one row per market/commodity/
variety/grade/day. A UNIQUE CONSTRAINT enforces this at the database level
as a safety net, and insert_dataframe() also pre-filters in Python so we
don't rely on catching constraint-violation exceptions for normal operation.
"""

from datetime import date
from typing import Optional

import pandas as pd
import pyodbc
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, Date, DateTime,
    UniqueConstraint, func, select
)
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.exc import SQLAlchemyError

import config
from logger import get_logger

log = get_logger(__name__)

Base = declarative_base()


class MarketPrice(Base):
    """One row = one day's price record for a market/commodity/variety/grade."""

    __tablename__ = "MarketPrices"

    id = Column(Integer, primary_key=True, autoincrement=True)

    state = Column(String(100), nullable=False)
    district = Column(String(100), nullable=False)
    market = Column(String(150), nullable=False)
    commodity = Column(String(100), nullable=False)
    variety = Column(String(100), nullable=False)
    grade = Column(String(50), nullable=False)

    arrival_date = Column(Date, nullable=False)
    min_price = Column(Float, nullable=True)
    max_price = Column(Float, nullable=True)
    modal_price = Column(Float, nullable=True)

    created_at = Column(DateTime, server_default=func.getdate())

    __table_args__ = (
        UniqueConstraint(
            "market", "commodity", "variety", "grade", "arrival_date",
            name="UQ_MarketPrices_NaturalKey",
        ),
    )

    def natural_key(self):
        return (self.market, self.commodity, self.variety, self.grade, self.arrival_date)


# ----------------------------------------------------------------------
# Engine / Session
# ----------------------------------------------------------------------
_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(config.get_connection_string(), fast_executemany=True)
    return _engine


def get_session():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _SessionLocal()


# ----------------------------------------------------------------------
# Database / table creation
# ----------------------------------------------------------------------
def create_database_if_not_exists() -> None:
    """Connect to LocalDB WITHOUT selecting a database and CREATE DATABASE
    if it does not already exist. Uses raw pyodbc because SQLAlchemy engines
    are bound to a single database."""
    server = config.DB_CONFIG["server(localdb)\MSSQLLocalDB"]
    database = config.DB_CONFIG["AgmarknetDB"]
    driver = config.DB_CONFIG["ODBC Driver 17 for SQL Server"]

    conn_str = (
        f"DRIVER={{{driver}}};SERVER={server};DATABASE=master;"
        f"Trusted_Connection=yes;TrustServerCertificate=yes;"
    )

    try:
        conn = pyodbc.connect(conn_str, autocommit=True)
        cursor = conn.cursor()
        cursor.execute(
            "IF DB_ID(?) IS NULL EXEC('CREATE DATABASE [' + ? + ']')",
            database, database,
        )
        conn.close()
        log.info("Database '%s' verified/created on %s", database, server)
    except pyodbc.Error as exc:
        log.error("Could not create/verify database '%s': %s", database, exc)
        raise


def create_tables() -> None:
    """Create all tables (idempotent - safe to call every run)."""
    create_database_if_not_exists()
    Base.metadata.create_all(get_engine())
    log.info("Tables verified/created successfully.")


# ----------------------------------------------------------------------
# Insert / duplicate handling
# ----------------------------------------------------------------------
def _existing_keys(session, market_names) -> set:
    """Fetch the natural keys already present in the DB for the given markets,
    so we only compare against a relevant, small slice of the table."""
    if not market_names:
        return set()

    rows = session.execute(
        select(
            MarketPrice.market, MarketPrice.commodity, MarketPrice.variety,
            MarketPrice.grade, MarketPrice.arrival_date,
        ).where(MarketPrice.market.in_(market_names))
    ).all()
    return {tuple(row) for row in rows}


def insert_dataframe(df: pd.DataFrame) -> dict:
    """Insert scraped rows into MarketPrices, skipping anything that already
    exists. Expects df columns: state, district, market, commodity, variety,
    grade, arrival_date (date), min_price, max_price, modal_price.

    Returns a summary dict: {"inserted": n, "skipped_duplicates": n, "total": n}
    """
    if df.empty:
        log.warning("insert_dataframe called with an empty DataFrame - nothing to insert.")
        return {"inserted": 0, "skipped_duplicates": 0, "total": 0}

    session = get_session()
    inserted, skipped = 0, 0
    try:
        existing = _existing_keys(session, df["market"].unique().tolist())

        new_objects = []
        for _, row in df.iterrows():
            key = (row["market"], row["commodity"], row["variety"], row["grade"], row["arrival_date"])
            if key in existing:
                skipped += 1
                continue
            existing.add(key)  # guard against duplicates within the same scrape batch too
            new_objects.append(MarketPrice(
                state=row["state"],
                district=row["district"],
                market=row["market"],
                commodity=row["commodity"],
                variety=row["variety"],
                grade=row["grade"],
                arrival_date=row["arrival_date"],
                min_price=row.get("min_price"),
                max_price=row.get("max_price"),
                modal_price=row.get("modal_price"),
            ))

        if new_objects:
            session.bulk_save_objects(new_objects)
            session.commit()
            inserted = len(new_objects)

        log.info("Insert complete: %d inserted, %d duplicates skipped (of %d total).",
                  inserted, skipped, len(df))
        return {"inserted": inserted, "skipped_duplicates": skipped, "total": len(df)}

    except SQLAlchemyError as exc:
        session.rollback()
        log.exception("Database insert failed: %s", exc)
        raise
    finally:
        session.close()


# ----------------------------------------------------------------------
# Read helpers (used by report generators)
# ----------------------------------------------------------------------
def fetch_records_for_date(target_date: Optional[date] = None) -> pd.DataFrame:
    """Fetch all records for a given date (defaults to today) as a DataFrame,
    ready to hand to the Excel/PDF report generators."""
    target_date = target_date or date.today()
    engine = get_engine()
    query = select(MarketPrice).where(MarketPrice.arrival_date == target_date)
    df = pd.read_sql(query, engine)
    return df


def fetch_all_records() -> pd.DataFrame:
    engine = get_engine()
    return pd.read_sql(select(MarketPrice), engine)
