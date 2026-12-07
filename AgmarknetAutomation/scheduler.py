"""
scheduler.py
------------
Keeps the automation running every day at config.SCHEDULE_TIME.

Two ways to run this project daily:

  1. RECOMMENDED (Windows Task Scheduler): schedule `python main.py --once`
     to run once per day. This is more reliable than a long-running Python
     process because it doesn't depend on a process staying alive for
     weeks/months. See README.md for the exact steps.

  2. This scheduler.py, if you prefer a single always-on Python process
     (e.g. running inside a Docker container or a server that's always on).
     Run `python main.py` with no arguments and it will call
     scheduler.run_forever(), which blocks and triggers the job daily.
"""

import time

import schedule

import config
from logger import get_logger

log = get_logger(__name__)


def run_forever(job_func):
    """Block forever, running job_func() once a day at config.SCHEDULE_TIME."""
    schedule.every().day.at(config.SCHEDULE_TIME).do(_run_job_safely, job_func)
    log.info("Scheduler started. Job will run daily at %s. Press Ctrl+C to stop.", config.SCHEDULE_TIME)

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        log.info("Scheduler stopped by user (Ctrl+C).")


def _run_job_safely(job_func):
    try:
        job_func()
    except Exception:  # noqa: BLE001 - the job itself already logs details
        log.exception("Scheduled job raised an exception; will retry at the next scheduled time.")
