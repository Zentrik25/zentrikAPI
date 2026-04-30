from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.admin.infrastructure.repository import AdminRepository, UserProjection
from app.shared.kernel.exceptions import ForbiddenException, NotFoundException, ValidationException


@dataclass
class BanUserCommand:
    user_id: uuid.UUID
    reason: str
    admin_user_id: uuid.UUID
    admin_is_super_admin: bool
    ip_address: str | None = None
    user_agent: str | None = None


class BanUserHandler:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def handle(self, cmd: BanUserCommand) -> UserProjection:
        target = await self._repo.get_user(cmd.user_id)
        if target is None:
            raise NotFoundException("User not found")
        if target.id == cmd.admin_user_id:
            raise ValidationException("Cannot ban yourself")
        if target.is_super_admin and not cmd.admin_is_super_admin:
            raise ForbiddenException("Only a super admin can ban another super admin")
        if target.is_banned:
            raise ValidationException("User is already banned")

        updated = await self._repo.update_user(cmd.user_id, is_banned=True, banned_reason=cmd.reason)
        await self._repo.revoke_user_tokens(cmd.user_id)
        await self._repo.log_action(
            admin_user_id=cmd.admin_user_id, action="ban_user", target_type="user",
            target_id=cmd.user_id, reason=cmd.reason,
            ip_address=cmd.ip_address, user_agent=cmd.user_agent,
        )
        return updated
