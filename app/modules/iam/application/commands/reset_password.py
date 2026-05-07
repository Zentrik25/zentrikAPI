from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.iam.domain.policies import validate_password_strength
from app.modules.iam.domain.repository import PasswordResetRepository, RefreshTokenRepository, UserRepository
from app.modules.iam.infrastructure.password_hasher import PasswordHasher
from app.shared.kernel.exceptions import UnauthorizedException, ValidationException
from app.shared.kernel.logging import get_logger
from app.shared.kernel.security import decode_token, hash_token

logger = get_logger(__name__)


@dataclass
class ResetPasswordCommand:
    token: str
    new_password: str


class ResetPasswordHandler:
    def __init__(
        self,
        user_repo: UserRepository,
        reset_repo: PasswordResetRepository,
        refresh_repo: RefreshTokenRepository,
        password_hasher: PasswordHasher,
    ) -> None:
        self._user_repo = user_repo
        self._reset_repo = reset_repo
        self._refresh_repo = refresh_repo
        self._hasher = password_hasher

    async def handle(self, cmd: ResetPasswordCommand) -> None:
        try:
            validate_password_strength(cmd.new_password)
        except ValueError as exc:
            raise ValidationException(str(exc)) from exc

        try:
            claims = decode_token(cmd.token)
        except UnauthorizedException:
            raise UnauthorizedException("Invalid or expired reset token")

        if claims.get("type") != "password_reset":
            raise UnauthorizedException("Invalid token type")

        user_id = uuid.UUID(claims["sub"])
        token_hash_value = hash_token(cmd.token)

        reset = await self._reset_repo.find_by_token_hash(token_hash_value)
        if reset is None or reset.is_expired():
            raise UnauthorizedException("Invalid or expired reset token")

        user = await self._user_repo.find_by_id(user_id)
        if user is None:
            raise UnauthorizedException("User not found")

        user.update_profile(password_hash=self._hasher.hash(cmd.new_password))
        await self._user_repo.update(user)

        reset.mark_used()
        await self._reset_repo.mark_used(reset)

        await self._refresh_repo.find_by_user_id_and_revoke_all(user_id)

        logger.info("password_reset_complete", user_id=str(user_id))
