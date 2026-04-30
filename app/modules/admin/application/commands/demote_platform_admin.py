from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.admin.infrastructure.repository import AdminRepository, UserProjection
from app.shared.kernel.exceptions import ForbiddenException, NotFoundException, ValidationException


@dataclass
class DemotePlatformAdminCommand:
    user_id: uuid.UUID
    admin_user_id: uuid.UUID
    admin_is_super_admin: bool
    ip_address: str | None = None
    user_agent: str | None = None


class DemotePlatformAdminHandler:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def handle(self, cmd: DemotePlatformAdminCommand) -> UserProjection:
        if not cmd.admin_is_super_admin:
            raise ForbiddenException("Only super admins can demote platform admins")

        target = await self._repo.get_user(cmd.user_id)
        if target is None:
            raise NotFoundException("User not found")
        if target.id == cmd.admin_user_id:
            raise ValidationException("Cannot change your own admin flags")
        if not target.is_platform_admin:
            raise ValidationException("User is not a platform admin")

        updated = await self._repo.update_user(cmd.user_id, is_platform_admin=False, is_super_admin=False)
        await self._repo.log_action(
            admin_user_id=cmd.admin_user_id, action="demote_platform_admin",
            target_type="user", target_id=cmd.user_id,
            ip_address=cmd.ip_address, user_agent=cmd.user_agent,
        )
        return updated
