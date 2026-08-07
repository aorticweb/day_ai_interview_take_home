"""Logging setup for the application.

One stream handler on the ``secret_santa`` package logger, writing to stdout;
every module logs through ``logging.getLogger(__name__)`` and inherits it.
Level comes from the SECRET_SANTA_LOG_LEVEL environment variable (default
INFO — set DEBUG to also see storage/assigner internals).
"""

import logging
import os
import sys

FORMAT = "%(asctime)s %(levelname)-8s %(name)s - %(message)s"


def configure_logging(level: str | None = None) -> None:
    """Idempotent: safe to call once per create_app, including in tests."""
    resolved = (level or os.environ.get("SECRET_SANTA_LOG_LEVEL", "INFO")).upper()
    logger = logging.getLogger("secret_santa")
    logger.setLevel(resolved)
    # Don't hand records to the root logger: uvicorn configures its own
    # handlers there and we would log twice.
    logger.propagate = False
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(FORMAT))
        logger.addHandler(handler)
