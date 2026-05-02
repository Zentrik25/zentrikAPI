from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.iam.domain.repository import UserRepository
from app.modules.iam.infrastructure.password_hasher import PasswordHasher
from app.shared.kernel.exceptions import UnauthorizedException, ValidationException


@dataclass
class DeleteAccountCommand:
    user_id: uuid.UUID
    current_password: str


class DeleteAccountHandler:
    def __init__(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
    ) -> None:
        self._user_repo = user_repo
        self._hasher = password_hasher

    async def handle(self, cmd: DeleteAccountCommand) -> None:
        user = await self._user_repo.find_by_id(cmd.user_id)
        if user is None or not user.is_active:
            raise ValidationException("User not found")

        if not self._hasher.verify(cmd.current_password, user.password_hash):
            raise UnauthorizedException("Current password is incorrect")

        user.mark_deleted()
        await self._user_repo.delete(cmd.user_id)
