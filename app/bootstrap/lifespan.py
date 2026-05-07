from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.shared.cache.redis import close_redis, init_redis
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
    await _init_redis()

    yield

    await _shutdown_database()
    await _shutdown_redis()
    logger.info("application_shutdown_complete")


def _validate_secrets() -> None:
    """Reject insecure defaults and missing required secrets at startup."""
    errors: list[str] = []

    # -- PostgreSQL credentials (only when using postgres) --
    db_url = os.getenv("DATABASE_URL", "")
    if db_url.startswith("postgresql"):
        def _check_pg(name: str, value: str) -> None:
            if not value or value == "postgres":
                errors.append(
                    f"{name} is '{value or '(empty)'}' — must not be a default value."
                )
        _check_pg("POSTGRES_USER", os.getenv("POSTGRES_USER", ""))
        _check_pg("POSTGRES_PASSWORD", os.getenv("POSTGRES_PASSWORD", ""))
        _check_pg("POSTGRES_DB", os.getenv("POSTGRES_DB", ""))

    # -- SendGrid (required in production for registration/password reset) --
    app_env = os.getenv("APP_ENV", "development")
    if app_env in ("production", "staging"):
        if not os.getenv("SENDGRID_API_KEY"):
            errors.append(
                "SENDGRID_API_KEY is required in production for transactional email. "
                "Set it in .env or switch APP_ENV=development."
            )

    if errors:
        message = (
            "Configuration errors detected at startup:\n  "
            + "\n  ".join(errors)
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


async def _init_redis() -> None:
    try:
        await init_redis()
        logger.info("redis_connection_ok")
    except Exception:
        logger.warning("redis_connection_failed")


async def _shutdown_redis() -> None:
    try:
        await close_redis()
    except Exception:
        logger.warning("redis_close_failed")
