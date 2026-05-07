from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.iam.domain.repository import UserRepository
from app.shared.kernel.exceptions import UnauthorizedException, ValidationException
from app.shared.kernel.security import decode_token


@dataclass
class VerifyEmailCommand:
    token: str


class VerifyEmailHandler:
    def __init__(self, user_repo: UserRepository) -> None:
        self._user_repo = user_repo

    async def handle(self, cmd: VerifyEmailCommand) -> None:
        try:
            claims = decode_token(cmd.token)
        except UnauthorizedException:
            raise UnauthorizedException("Invalid or expired verification token")

        if claims.get("type") != "email_verify":
            raise UnauthorizedException("Invalid token type")

        user_id = uuid.UUID(claims["sub"])
        user = await self._user_repo.find_by_id(user_id)
        if user is None:
            raise ValidationException("User not found")

        if user.email_verified:
            return

        user.verify_email()
        await self._user_repo.update(user)
