"""
main.py
-------
Entry point for the Agmarknet Automation project.

Usage:
    python main.py            # start the built-in daily scheduler (blocks forever)
    python main.py --once     # run the full pipeline exactly one time and exit
                               # (this is what you point Windows Task Scheduler at)

Pipeline for a single run:
    1. Ensure the database + table exist (database.create_tables)
    2. Launch Chrome and scrape Agmarknet for the configured filters
    3. Insert new rows into SQL Server LocalDB, skipping duplicates
    4. Generate an Excel report of today's data
    5. Generate a PDF report of today's data
    6. Log a summary of what happened

Every step is wrapped in error handling so that one failure (e.g. the
website being briefly down) doesn't crash silently - it's logged to
Logs/agmarknet_automation.log and, for scraping errors, a screenshot is
saved to Screenshots/.
"""

import argparse
import sys
from datetime import date

import config
import database
from logger import get_logger
from scraper import AgmarknetScraper, ScraperError
from excel_report import generate_excel_report
from pdf_report import generate_pdf_report
import scheduler

log = get_logger(__name__)


def run_pipeline() -> None:
    """Run the full scrape -> store -> report pipeline exactly once."""
    log.info("=" * 70)
    log.info("Starting Agmarknet automation run.")

    # 1. Database ready
    try:
        database.create_tables()
    except Exception:
        log.exception("Database setup failed - aborting this run.")
        return

    # 2. Scrape
    try:
        with AgmarknetScraper() as scraper:
            df = scraper.scrape_all()
    except ScraperError as exc:
        log.error("Scraping failed: %s", exc)
        return
    except Exception:
        log.exception("Unexpected error while scraping - aborting this run.")
        return

    if df.empty:
        log.warning("No data was scraped this run (site may have returned zero rows "
                     "for the selected filters). Skipping DB insert and reports.")
        return

    # 3. Store in SQL Server, skipping duplicates
    try:
        summary = database.insert_dataframe(df)
    except Exception:
        log.exception("Failed to insert scraped data into the database.")
        return

    # 4 & 5. Reports (built from today's DB rows so reports reflect what's
    # actually stored, not just what was scraped this run)
    try:
        todays_df = database.fetch_records_for_date(date.today())
        report_source = todays_df if not todays_df.empty else df
        excel_path = generate_excel_report(report_source)
        pdf_path = generate_pdf_report(report_source)
    except Exception:
        log.exception("Report generation failed.")
        excel_path = pdf_path = None

    log.info(
        "Run complete. Scraped=%d, Inserted=%d, Duplicates skipped=%d. "
        "Excel=%s PDF=%s",
        summary["total"], summary["inserted"], summary["skipped_duplicates"],
        excel_path, pdf_path,
    )
    log.info("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Agmarknet Market Price Automation")
    parser.add_argument(
        "--once", action="store_true",
        help="Run the pipeline a single time and exit (use this with Windows Task Scheduler).",
    )
    args = parser.parse_args()

    if args.once:
        run_pipeline()
    else:
        scheduler.run_forever(run_pipeline)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log.info("Interrupted by user.")
        sys.exit(0)
