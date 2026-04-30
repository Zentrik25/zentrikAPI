from __future__ import annotations

import uuid

from app.modules.admin.infrastructure.repository import AdminRepository, UserProjection
from app.shared.kernel.exceptions import NotFoundException


class GetUserDetailQuery:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def execute(self, user_id: uuid.UUID) -> UserProjection:
        user = await self._repo.get_user(user_id)
        if user is None:
            raise NotFoundException("User not found")
        return user
