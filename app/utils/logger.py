"""Centralized logging configuration for Smart Attendance System."""

import logging
from logging.handlers import RotatingFileHandler

from app.config import LOGS_DIR, ensure_directories

_LOGGER_INITIALIZED = False


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Initialize and return the root application logger."""
    global _LOGGER_INITIALIZED
    ensure_directories()

    logger = logging.getLogger("smart_attendance")
    if _LOGGER_INITIALIZED:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        LOGS_DIR / "app.log",
        maxBytes=2 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    _LOGGER_INITIALIZED = True
    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the application namespace."""
    setup_logging()
    return logging.getLogger(f"smart_attendance.{name}")
