"""
MeTi Logging Configuration
"""

import logging
import sys


def setup_logging() -> None:
    """Configure application logging. Must be called after load_settings()."""
    from config import settings

    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )

    # Reduce library noise
    for lib in ("httpx", "httpcore", "sqlalchemy.engine", "aiohttp"):
        logging.getLogger(lib).setLevel(logging.WARNING)
    logging.getLogger("aiogram").setLevel(logging.INFO)
    logging.getLogger("apscheduler").setLevel(logging.INFO)

    logger = logging.getLogger("meti")
    logger.info("Logging initialized (%s)", settings.LOG_LEVEL)
