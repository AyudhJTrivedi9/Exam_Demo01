# Agmarknet Market Price Automation System

Automates daily collection of Bajra (Pearl Millet) market prices for
Gujarat from [agmarknet.gov.in](https://agmarknet.gov.in/home), stores
them in SQL Server LocalDB, and generates Excel + PDF reports.

---

## 1. What this project does

1. Opens Agmarknet and selects: State=**Gujarat**, District=**All**,
   Market=**All**, Commodity Group=**Cereals**, Commodity=**Bajra**,
   Variety=**Individual**, Grade=**FAQ**
2. Clicks **Go** and waits for the results table
3. Reads every page of results (handles pagination automatically)
4. Cleans the data and stores it in **SQL Server LocalDB**, skipping any
   record already saved (no duplicates)
5. Generates a styled **Excel** report and a **PDF** report
6. Logs everything to `Logs/agmarknet_automation.log`
7. Saves a screenshot to `Screenshots/` automatically if anything fails
8. Can run automatically every day (via Windows Task Scheduler or the
   built-in Python scheduler)

---

## 2. Project structure

```
AgmarknetAutomation/
│
├── main.py            # entry point / orchestrates the whole pipeline
├── config.py           # all settings: paths, DB connection, dropdown values, selectors
├── database.py         # SQL Server LocalDB models, table creation, duplicate-safe insert
├── scraper.py           # Selenium automation + BeautifulSoup parsing
├── excel_report.py      # openpyxl Excel report generator
├── pdf_report.py         # ReportLab PDF report generator
├── scheduler.py          # daily scheduling loop (schedule library)
├── logger.py             # rotating file + console logging setup
├── requirements.txt
├── sql/create_database.sql   # optional manual DB setup script
│
├── Reports/
│   ├── Excel/           # generated .xlsx reports land here
│   └── PDF/              # generated .pdf reports land here
├── Logs/                 # rotating log files
├── Screenshots/          # auto screenshots on error
└── chromedriver.exe       # OPTIONAL fallback driver (see step 5)
```

---

## 3. Prerequisites

| Requirement | Notes |
|---|---|
| Windows 10/11 | LocalDB is a Windows/SQL Server feature |
| Python 3.10+ | https://www.python.org/downloads/ - tick "Add to PATH" |
| SQL Server Express / LocalDB | Usually installed with Visual Studio or SSMS. Verify with `sqllocaldb info`. |
| **ODBC Driver 17 for SQL Server** | https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server |
| Google Chrome | Any recent version - the automatic driver manager matches it |

---

## 4. Database setup (matches your screenshot)

Your screenshot shows connecting to **`(localdb)\MSSQLLocalDB`** with
**Windows Authentication** - that is exactly what this project uses by
default, so normally **you don't have to do anything**: running the
project for the first time (`python main.py --once`) calls
`database.create_database_if_not_exists()` and creates `AgmarknetDB` and
the `MarketPrices` table for you automatically.

If you'd rather set it up by hand first in SSMS / Azure Data Studio
(connecting exactly like the screenshot):

1. Open SSMS → **Connect** → Server name: `(localdb)\MSSQLLocalDB`,
   Authentication: **Windows Authentication** → **Connect**
2. Open `sql/create_database.sql` and execute it

Either way you end up with the same database and table.

> Using a different SQL Server instance instead of LocalDB? Just edit
> `DB_SERVER` / `DB_DATABASE` in `config.py` (or set the `DB_SERVER`
> / `DB_DATABASE` environment variables) - nothing else needs to change.

---

## 5. Installation

```powershell
# 1. Open PowerShell in the project folder
cd AgmarknetAutomation

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

**About ChromeDriver:** `scraper.py` uses `webdriver-manager`, which
automatically downloads the correct ChromeDriver version for your
installed Chrome the first time it runs - you don't need to do anything.
`chromedriver.exe` in the project root is only used as a manual fallback
if `webdriver-manager` can't reach the internet on the machine that runs
the scheduled job; if you need that fallback, download the matching
driver from https://googlechromelabs.github.io/chrome-for-testing/ and
place it at the project root.

---

## 6. Running it

```powershell
# Run the full pipeline one time (scrape -> store -> reports):
python main.py --once
```

Check the results:
- **Database**: open SSMS, connect like your screenshot, `SELECT * FROM AgmarknetDB.dbo.MarketPrices`
- **Excel report**: `Reports\Excel\Agmarknet_Report_<timestamp>.xlsx`
- **PDF report**: `Reports\PDF\Agmarknet_Report_<timestamp>.pdf`
- **Logs**: `Logs\agmarknet_automation.log`

While testing, you may want to watch the browser instead of running
headless - set `"headless": False` in `config.py` under `SELENIUM_CONFIG`.

---

## 7. Running automatically every day

### Option A (recommended): Windows Task Scheduler

1. Open **Task Scheduler** → **Create Task**
2. **General** tab: name it "Agmarknet Automation", check "Run whether
   user is logged on or not"
3. **Triggers** tab → New → Daily → set your preferred time
4. **Actions** tab → New → Action: "Start a program"
   - Program/script: `C:\path\to\AgmarknetAutomation\venv\Scripts\python.exe`
   - Add arguments: `main.py --once`
   - Start in: `C:\path\to\AgmarknetAutomation`
5. Save. Task Scheduler will now run the full pipeline every day, even if
   nobody is logged in.

### Option B: built-in Python scheduler

Run this once and leave the window/process open (e.g. on an always-on
server or inside a Docker container):

```powershell
python main.py
```

It reads `SCHEDULE_TIME` from `config.py` (default `09:00`, 24-hour
format) and runs the pipeline every day at that time until you stop it
with Ctrl+C.

---

## 8. If the site's dropdown IDs change

Agmarknet is a government ASP.NET site and its internal element IDs can
change when the site is redesigned. If a run suddenly fails at the
"select dropdown" step:

1. Check `Screenshots/dropdown_<field>_failed_*.png` to see what the page
   looked like at the moment of failure
2. Open the site in Chrome, right-click the dropdown that failed →
   **Inspect** → copy its `id`
3. Update only that entry in `config.SELECTORS` - no other file needs
   to change

---

## 9. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `pyodbc.InterfaceError` | ODBC Driver 17 not installed - see step 3 |
| `Login failed` / can't connect to LocalDB | Run `sqllocaldb start MSSQLLocalDB` in PowerShell, or open SSMS and connect once manually |
| Chrome opens then immediately closes | Chrome/ChromeDriver version mismatch - delete the webdriver-manager cache at `%USERPROFILE%\.wdm` and re-run |
| "Results table did not load" | The selected filters may genuinely have no data for that day, or the site is slow — check the screenshot saved in `Screenshots/` |
| No new rows inserted | Likely all of today's rows were already inserted on a previous run (duplicate prevention working as intended) |

---

## 10. Architecture notes

- **Duplicate prevention** happens at two levels: a Python-side check
  before insert (fast, avoids unnecessary DB round-trips) and a SQL
  `UNIQUE CONSTRAINT` on `(market, commodity, variety, grade, arrival_date)`
  as a safety net.
- **Config-driven selectors**: every Selenium locator lives in
  `config.SELECTORS` rather than being hard-coded in `scraper.py`, so the
  site's markup can change without touching automation logic.
- **Every module logs through `logger.get_logger(__name__)`**, writing to
  both the console and a rotating log file (7 days retained, 5 MB each).
- **Screenshots on failure** are automatic at every Selenium step that can
  fail (site load, dropdown selection, Go click, table wait, unexpected
  exceptions).
