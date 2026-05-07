from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.iam.application.commands.delete_account import (
    DeleteAccountCommand,
    DeleteAccountHandler,
)
from app.modules.iam.application.commands.forgot_password import (
    ForgotPasswordCommand,
    ForgotPasswordHandler,
)
from app.modules.iam.application.commands.login_user import (
    LoginUserCommand,
    LoginUserHandler,
)
from app.modules.iam.application.commands.register_user import (
    RegisterUserCommand,
    RegisterUserHandler,
)
from app.modules.iam.application.commands.reset_password import (
    ResetPasswordCommand,
    ResetPasswordHandler,
)
from app.modules.iam.application.commands.update_profile import (
    UpdateProfileCommand,
    UpdateProfileHandler,
)
from app.modules.iam.application.commands.verify_email import (
    VerifyEmailCommand,
    VerifyEmailHandler,
)
from app.modules.iam.application.queries.get_current_user import GetCurrentUserQuery
from app.modules.iam.application.services.token_service import TokenService
from app.modules.iam.domain.entities import User
from app.modules.iam.infrastructure.password_hasher import PasswordHasher
from app.modules.iam.infrastructure.repository import (
    SqlPasswordResetRepository,
    SqlRefreshTokenRepository,
    SqlUserRepository,
)


class AuthAppService:
    """Orchestrates IAM use cases. Wires repositories, hasher, and token service
    together with the provided database session."""

    def __init__(self, session: AsyncSession) -> None:
        user_repo = SqlUserRepository(session)
        refresh_repo = SqlRefreshTokenRepository(session)
        reset_repo = SqlPasswordResetRepository(session)
        hasher = PasswordHasher()
        token_svc = TokenService(refresh_repo)

        self._register_handler = RegisterUserHandler(user_repo, hasher)
        self._login_handler = LoginUserHandler(user_repo, hasher, token_svc)
        self._forgot_password_handler = ForgotPasswordHandler(
            user_repo, reset_repo, token_svc
        )
        self._reset_password_handler = ResetPasswordHandler(
            user_repo, reset_repo, refresh_repo, hasher
        )
        self._verify_email_handler = VerifyEmailHandler(user_repo)
        self._delete_account_handler = DeleteAccountHandler(user_repo, hasher)
        self._update_profile_handler = UpdateProfileHandler(user_repo, hasher, refresh_repo)
        self._get_user_query = GetCurrentUserQuery(user_repo)
        self._token_service = token_svc

    async def register(self, email: str, password: str, full_name: str) -> User:
        cmd = RegisterUserCommand(email=email, password=password, full_name=full_name)
        return await self._register_handler.handle(cmd)

    async def login(self, email: str, password: str) -> dict:
        cmd = LoginUserCommand(email=email, password=password)
        return await self._login_handler.handle(cmd)

    async def forgot_password(self, email: str) -> None:
        cmd = ForgotPasswordCommand(email=email)
        await self._forgot_password_handler.handle(cmd)

    async def reset_password(self, token: str, new_password: str) -> None:
        cmd = ResetPasswordCommand(token=token, new_password=new_password)
        await self._reset_password_handler.handle(cmd)

    async def verify_email(self, token: str) -> None:
        cmd = VerifyEmailCommand(token=token)
        await self._verify_email_handler.handle(cmd)

    async def rotate_refresh_token(self, raw_refresh: str) -> dict:
        return await self._token_service.rotate_refresh_token(raw_refresh)

    async def logout(self, raw_refresh: str, caller_user_id: uuid.UUID | None = None) -> None:
        await self._token_service.revoke_refresh_token(raw_refresh, caller_user_id=caller_user_id)

    async def delete_account(self, user_id: uuid.UUID, current_password: str) -> None:
        cmd = DeleteAccountCommand(user_id=user_id, current_password=current_password)
        await self._delete_account_handler.handle(cmd)

    async def update_profile(
        self,
        user_id: uuid.UUID,
        full_name: str | None = None,
        email: str | None = None,
        current_password: str | None = None,
        new_password: str | None = None,
    ) -> User:
        cmd = UpdateProfileCommand(
            user_id=user_id,
            full_name=full_name,
            email=email,
            current_password=current_password,
            new_password=new_password,
        )
        return await self._update_profile_handler.handle(cmd)

    async def get_current_user(self, user_id: uuid.UUID) -> User:
        return await self._get_user_query.execute(user_id)
