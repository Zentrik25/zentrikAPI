from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.modules.iam.application.services.token_service import TokenService
from app.modules.iam.domain.policies import normalize_email
from app.modules.iam.domain.repository import UserRepository
from app.modules.iam.infrastructure.password_hasher import PasswordHasher
from app.shared.kernel.exceptions import UnauthorizedException

_LOCKOUT_THRESHOLDS: list[tuple[int, timedelta]] = [
    (5, timedelta(minutes=5)),
    (10, timedelta(minutes=30)),
    (20, timedelta(hours=24)),
]


def _lockout_duration(attempts: int) -> timedelta:
    duration = timedelta(0)
    for threshold, lockout in _LOCKOUT_THRESHOLDS:
        if attempts >= threshold:
            duration = lockout
    return duration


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

        if user.is_banned:
            raise UnauthorizedException("Account is banned")

        now = datetime.now(UTC)
        if user.locked_until is not None and user.locked_until > now:
            raise UnauthorizedException(
                "Account temporarily locked. Try again later."
            )

        if not self._hasher.verify(cmd.password, user.password_hash):
            user.failed_login_attempts += 1
            duration = _lockout_duration(user.failed_login_attempts)
            if duration:
                user.locked_until = now + duration
            await self._user_repo.update(user)
            raise UnauthorizedException("Invalid email or password")

        user.failed_login_attempts = 0
        user.locked_until = None
        await self._user_repo.update(user)

        tokens = await self._token_service.issue_tokens(user.id)
        return {"user": user, **tokens}
