from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Coroutine
from typing import Any, TypeVar

from celery import Celery
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db.session import get_async_session_factory
from app.shared.kernel.config import settings

celery_app = Celery(
    "zentrik",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)

T = TypeVar("T")


def run_async(coro: Coroutine[Any, Any, T]) -> T:
    """Run an async coroutine inside a Celery task (sync context)."""
    return asyncio.run(coro)


async def get_task_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an independent async DB session for background tasks.

    The session is committed on success, rolled back on exception.
    """
    async with get_async_session_factory()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
