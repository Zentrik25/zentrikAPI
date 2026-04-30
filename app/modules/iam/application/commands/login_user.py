from __future__ import annotations

from dataclasses import dataclass

from app.modules.iam.application.services.token_service import TokenService
from app.modules.iam.domain.policies import normalize_email
from app.modules.iam.domain.repository import UserRepository
from app.modules.iam.infrastructure.password_hasher import PasswordHasher
from app.shared.kernel.exceptions import UnauthorizedException


@dataclass
class LoginUserCommand:
    email: str
    password: str


class LoginUserHandler:
    def __init__(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
        token_service: TokenService,
    ) -> None:
        self._user_repo = user_repo
        self._hasher = password_hasher
        self._token_service = token_service

    async def handle(self, cmd: LoginUserCommand) -> dict:
        email = normalize_email(cmd.email)
        user = await self._user_repo.find_by_email(email)

        if user is None:
            raise UnauthorizedException("Invalid email or password")

        if not user.is_active:
            raise UnauthorizedException("Account is deactivated")

        if not self._hasher.verify(cmd.password, user.password_hash):
            raise UnauthorizedException("Invalid email or password")

        tokens = await self._token_service.issue_tokens(user.id)
        return {"user": user, **tokens}
