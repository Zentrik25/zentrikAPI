from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.admin.infrastructure.repository import AdminRepository, UserProjection
from app.shared.kernel.exceptions import NotFoundException, ValidationException


@dataclass
class UnbanUserCommand:
    user_id: uuid.UUID
    admin_user_id: uuid.UUID
    reason: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None


class UnbanUserHandler:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def handle(self, cmd: UnbanUserCommand) -> UserProjection:
        target = await self._repo.get_user(cmd.user_id)
        if target is None:
            raise NotFoundException("User not found")
        if not target.is_banned:
            raise ValidationException("User is not currently banned")

        updated = await self._repo.update_user(cmd.user_id, is_banned=False, banned_at=None, banned_reason=None)
        await self._repo.log_action(
            admin_user_id=cmd.admin_user_id, action="unban_user", target_type="user",
            target_id=cmd.user_id, reason=cmd.reason,
            ip_address=cmd.ip_address, user_agent=cmd.user_agent,
        )
        return updated
