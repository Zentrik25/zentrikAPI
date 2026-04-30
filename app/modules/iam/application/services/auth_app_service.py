from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.application.commands.login_user import (
    LoginUserCommand,
    LoginUserHandler,
)
from app.modules.iam.application.commands.register_user import (
    RegisterUserCommand,
    RegisterUserHandler,
)
from app.modules.iam.application.queries.get_current_user import GetCurrentUserQuery
from app.modules.iam.application.services.token_service import TokenService
from app.modules.iam.domain.entities import User
from app.modules.iam.infrastructure.password_hasher import PasswordHasher
from app.modules.iam.infrastructure.repository import (
    SqlRefreshTokenRepository,
    SqlUserRepository,
)


class AuthAppService:
    """Orchestrates IAM use cases. Wires repositories, hasher, and token service
    together with the provided database session."""

    def __init__(self, session: AsyncSession) -> None:
        user_repo = SqlUserRepository(session)
        refresh_repo = SqlRefreshTokenRepository(session)
        hasher = PasswordHasher()
        token_svc = TokenService(refresh_repo)

        self._register_handler = RegisterUserHandler(user_repo, hasher)
        self._login_handler = LoginUserHandler(user_repo, hasher, token_svc)
        self._get_user_query = GetCurrentUserQuery(user_repo)

    async def register(self, email: str, password: str, full_name: str) -> User:
        cmd = RegisterUserCommand(email=email, password=password, full_name=full_name)
        return await self._register_handler.handle(cmd)

    async def login(self, email: str, password: str) -> dict:
        cmd = LoginUserCommand(email=email, password=password)
        return await self._login_handler.handle(cmd)

    async def rotate_refresh_token(self, raw_refresh: str) -> dict:
        return await self._login_handler._token_service.rotate_refresh_token(
            raw_refresh
        )

    async def get_current_user(self, user_id: uuid.UUID) -> User:
        return await self._get_user_query.execute(user_id)
