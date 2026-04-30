from __future__ import annotations

import uuid

from app.modules.iam.domain.entities import User
from app.modules.iam.domain.repository import UserRepository
from app.shared.kernel.exceptions import NotFoundException


class GetCurrentUserQuery:
    def __init__(self, user_repo: UserRepository) -> None:
        self._user_repo = user_repo

    async def execute(self, user_id: uuid.UUID) -> User:
        user = await self._user_repo.find_by_id(user_id)
        if user is None:
            raise NotFoundException("User not found")
        if not user.is_active:
            raise NotFoundException("User not found")
        return user
