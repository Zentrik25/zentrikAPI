from __future__ import annotations

import os
import sys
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
        - Validate required secrets are set
        - Verify database connectivity

    Shutdown:
        - Close database connection pool
    """
    configure_logging()
    logger.info("starting_application", app_name=_app.title)

    _validate_secrets()
    await _check_database()

    yield

    await _shutdown_database()
    logger.info("application_shutdown_complete")


def _validate_secrets() -> None:
    """Reject insecure PostgreSQL defaults at startup.

    Skipped when DATABASE_URL uses SQLite (development / test) since those
    environments don't need PostgreSQL credentials at all.
    """
    db_url = os.getenv("DATABASE_URL", "")
    if not db_url.startswith("postgresql"):
        return

    errors: list[str] = []

    def _check(name: str, value: str) -> None:
        if not value or value == "postgres":
            errors.append(
                f"{name} is '{value or '(empty)'}' — must not be a default value."
            )

    _check("POSTGRES_USER", os.getenv("POSTGRES_USER", ""))
    _check("POSTGRES_PASSWORD", os.getenv("POSTGRES_PASSWORD", ""))
    _check("POSTGRES_DB", os.getenv("POSTGRES_DB", ""))

    if errors:
        message = (
            "Insecure database credentials detected:\n  "
            + "\n  ".join(errors)
            + "\nSet POSTGRES_USER, POSTGRES_PASSWORD, and POSTGRES_DB in .env "
            "with a strong password."
        )
        print(message, file=sys.stderr)
        raise SystemExit(1)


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
