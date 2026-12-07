"""
config.py
---------
Central configuration file for the Agmarknet Automation project.

Everything that might need to change (paths, DB connection, dropdown
values, Selenium element locators, schedule time) lives here so the
rest of the codebase never hard-codes these values.
"""

import os

# --------------------------------------------------------------------------
# BASE PATHS
# --------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

REPORTS_DIR = os.path.join(BASE_DIR, "Reports")
EXCEL_REPORTS_DIR = os.path.join(REPORTS_DIR, "Excel")
PDF_REPORTS_DIR = os.path.join(REPORTS_DIR, "PDF")
LOGS_DIR = os.path.join(BASE_DIR, "Logs")
SCREENSHOTS_DIR = os.path.join(BASE_DIR, "Screenshots")

# Local chromedriver.exe (only used if webdriver-manager auto-download is
# disabled / unavailable, e.g. on a machine without internet access).
CHROMEDRIVER_PATH = os.path.join(BASE_DIR, "chromedriver.exe")

for _dir in (REPORTS_DIR, EXCEL_REPORTS_DIR, PDF_REPORTS_DIR, LOGS_DIR, SCREENSHOTS_DIR):
    os.makedirs(_dir, exist_ok=True)


# --------------------------------------------------------------------------
# DATABASE CONFIGURATION  (SQL Server LocalDB)
# --------------------------------------------------------------------------
# This matches the "Connect" dialog you showed:
#   Server Name    : (localdb)\MSSQLLocalDB
#   Authentication  : Windows Authentication
#   Database Name   : AgmarknetDB (created automatically by sql/create_database.sql)
#   Encrypt         : Optional (LocalDB doesn't need mandatory TLS)
#
# If you use a different SQL Server instance instead of LocalDB, just edit
# DB_SERVER / DB_DATABASE below (or set environment variables of the same
# name) — nothing else in the project needs to change.

DB_CONFIG = {
    "driver": os.environ.get("DB_DRIVER", "ODBC Driver 17 for SQL Server"),
    "server": os.environ.get("DB_SERVER", r"(localdb)\MSSQLLocalDB"),
    "database": os.environ.get("DB_DATABASE", "AgmarknetDB"),
    "trusted_connection": True,   # Windows Authentication, exactly like the screenshot
    "trust_server_certificate": True,
}


def get_connection_string() -> str:
    """Build a SQLAlchemy/pyodbc connection string for SQL Server LocalDB."""
    driver = DB_CONFIG["driver"].replace(" ", "+")
    server = DB_CONFIG["server"]
    database = DB_CONFIG["database"]

    conn_str = (
        f"mssql+pyodbc://@{server}/{database}"
        f"?driver={driver}"
        f"&trusted_connection=yes"
        f"&TrustServerCertificate={'yes' if DB_CONFIG['trust_server_certificate'] else 'no'}"
    )
    return conn_str


def get_pyodbc_connection_string() -> str:
    """Raw ODBC connection string (used by database.py to CREATE DATABASE,
    since you cannot create a database while connected inside it via SQLAlchemy easily)."""
    return (
        f"DRIVER={{{DB_CONFIG['driver']}}};"
        f"SERVER={DB_CONFIG['server']};"
        f"Trusted_Connection=yes;"
        f"TrustServerCertificate={'yes' if DB_CONFIG['trust_server_certificate'] else 'no'};"
    )


# --------------------------------------------------------------------------
# AGMARKNET WEBSITE SETTINGS
# --------------------------------------------------------------------------
AGMARKNET_URL = "https://agmarknet.gov.in/home"

# The exact values to pick in each dropdown. These are matched against the
# VISIBLE TEXT of each <option>, not internal codes, so they read naturally.
SELECTION_CRITERIA = {
    "state": "Gujarat",
    "district": "All",
    "market": "All",
    "commodity_group": "Cereals",
    "commodity": "Bajra(Pearl Millet/Cumbu)",   # Agmarknet's usual spelling for Bajra
    "variety": "Individual",
    "grade": "FAQ",
}

# --------------------------------------------------------------------------
# SELENIUM ELEMENT LOCATORS
# --------------------------------------------------------------------------
# IMPORTANT: Agmarknet is a government ASP.NET site and its element IDs can
# change when the site is redeployed/redesigned. If dropdown selection stops
# working, right-click the field in Chrome -> Inspect -> copy the new
# id/name and update ONLY this dictionary; nothing else in scraper.py needs
# to change. Each entry lists the primary ID plus a text-based XPath
# fallback that scraper.py tries automatically if the ID lookup fails.
SELECTORS = {
    "state": {"id": "ddlState", "label_xpath": "//label[contains(text(),'State')]"},
    "district": {"id": "ddlDistrict", "label_xpath": "//label[contains(text(),'District')]"},
    "market": {"id": "ddlMarket", "label_xpath": "//label[contains(text(),'Market')]"},
    "commodity_group": {"id": "ddlCommodityHead", "label_xpath": "//label[contains(text(),'Commodity Group')]"},
    "commodity": {"id": "ddlCommodity", "label_xpath": "//label[contains(text(),'Commodity')]"},
    "variety": {"id": "ddlVariety", "label_xpath": "//label[contains(text(),'Variety')]"},
    "grade": {"id": "ddlGrade", "label_xpath": "//label[contains(text(),'Grade')]"},
    "go_button": {"id": "btnGo", "text_xpath": "//button[contains(text(),'Go')] | //input[@value='Go']"},
    "results_table": {"id": "cphBody_GridPriceData",
                       "css_fallback": "table.tableagmark_new, table#cphBody_GridPriceData"},
    "next_page": {"text_xpath": "//a[contains(text(),'Next')]"},
}

# --------------------------------------------------------------------------
# SELENIUM RUNTIME SETTINGS
# --------------------------------------------------------------------------
SELENIUM_CONFIG = {
    "headless": True,          # set False while debugging to watch the browser
    "page_load_timeout": 60,   # seconds
    "explicit_wait": 25,       # seconds, used for WebDriverWait
    "implicit_wait": 5,        # seconds
    "window_size": "1600,1000",
}

# --------------------------------------------------------------------------
# SCHEDULER SETTINGS
# --------------------------------------------------------------------------
SCHEDULE_TIME = os.environ.get("AGMARKNET_SCHEDULE_TIME", "09:00")  # 24-hour HH:MM

# --------------------------------------------------------------------------
# LOGGING SETTINGS
# --------------------------------------------------------------------------
LOG_FILE = os.path.join(LOGS_DIR, "agmarknet_automation.log")
LOG_LEVEL = "INFO"
LOG_MAX_BYTES = 5 * 1024 * 1024   # 5 MB per log file
LOG_BACKUP_COUNT = 7              # keep a week of rotated logs
