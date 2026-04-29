from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession


class UnitOfWork:
    def __init__(self, session_factory: Callable[[], AsyncSession]) -> None:
        self._session_factory = session_factory
        self.session: AsyncSession | None = None

    async def __aenter__(self) -> "UnitOfWork":
        self.session = self._session_factory()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self.session is None:
            return

        if exc:
            await self.session.rollback()
        else:
            await self.session.commit()

        await self.session.close()