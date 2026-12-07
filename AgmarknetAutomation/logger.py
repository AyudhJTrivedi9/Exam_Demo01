"""
logger.py
---------
Central logging setup. Every module in the project should do:

    from logger import get_logger
    log = get_logger(__name__)

so that every log line clearly shows which module it came from, and every
run is written both to the console and to a rotating file under Logs/.
"""

import logging
from logging.handlers import RotatingFileHandler

import config

_CONFIGURED = False


def _configure_root_logger() -> None:
    """Configure the root logger exactly once per process."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    root = logging.getLogger()
    root.setLevel(getattr(logging, config.LOG_LEVEL, logging.INFO))

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Rotating file handler -> Logs/agmarknet_automation.log
    file_handler = RotatingFileHandler(
        config.LOG_FILE,
        maxBytes=config.LOG_MAX_BYTES,
        backupCount=config.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)
    root.addHandler(console_handler)

    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a module-level logger, configuring the root logger on first use."""
    _configure_root_logger()
    return logging.getLogger(name)
