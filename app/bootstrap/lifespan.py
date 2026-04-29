from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.shared.db.session import close_db, ping_db
from app.shared.kernel.logging import configure_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    logger.info("starting_application")

    try:
        await ping_db()
        logger.info("database_connection_ok")
    except Exception as e:
        logger.warning("database_connection_failed", error=str(e))

    yield

    try:
        await close_db()
    except Exception as e:
        logger.warning("database_close_failed", error=str(e))
    logger.info("application_shutdown_complete")