from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db.session import get_async_session_factory


class UnitOfWork:
    """Async unit of work wrapping a single database transaction.

    Usage:
        async with UnitOfWork() as uow:
            uow.session.add(entity)
            await uow.session.flush()
            # commit happens on __aexit__ if no exception
    """

    def __init__(self) -> None:
        self.session: AsyncSession | None = None
        self._session_factory = get_async_session_factory()

    async def __aenter__(self) -> UnitOfWork:
        self.session = self._session_factory()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        if self.session is None:
            return

        try:
            if exc_type is not None:
                await self.session.rollback()
            else:
                await self.session.commit()
        finally:
            await self.session.close()


@asynccontextmanager
async def transaction(session: AsyncSession) -> AsyncGenerator[None, None]:
    """Run an explicit transaction block within an existing session.

    Usage:
        async with transaction(session):
            repo.add(entity)
            await session.flush()
    """
    async with session.begin():
        yield
