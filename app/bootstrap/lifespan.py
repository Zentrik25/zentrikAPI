from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.shared.db.session import close_db, ping_db
from app.shared.kernel.logging import configure_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application lifespan — runs startup/shutdown logic.

    Startup:
        - Configure structured logging
        - Verify database connectivity

    Shutdown:
        - Close database connection pool
    """
    configure_logging()
    logger.info("starting_application", app_name=_app.title)

    await _check_database()

    yield

    await _shutdown_database()
    logger.info("application_shutdown_complete")


async def _check_database() -> None:
    try:
        await ping_db()
        logger.info("database_connection_ok")
    except Exception:
        logger.warning("database_connection_failed")


async def _shutdown_database() -> None:
    try:
        await close_db()
    except Exception:
        logger.warning("database_close_failed")
