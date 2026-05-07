from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.admin.infrastructure.repository import AdminRepository, UserProjection
from app.shared.kernel.exceptions import ForbiddenException, NotFoundException, ValidationException


@dataclass
class PromotePlatformAdminCommand:
    user_id: uuid.UUID
    set_super_admin: bool
    admin_user_id: uuid.UUID
    admin_is_super_admin: bool
    ip_address: str | None = None
    user_agent: str | None = None


class PromotePlatformAdminHandler:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def handle(self, cmd: PromotePlatformAdminCommand) -> UserProjection:
        if not cmd.admin_is_super_admin:
            raise ForbiddenException("Only super admins can promote platform admins")

        target = await self._repo.get_user(cmd.user_id)
        if target is None:
            raise NotFoundException("User not found")
        if target.id == cmd.admin_user_id:
            raise ValidationException("Cannot change your own admin flags")
        if target.is_platform_admin and not cmd.set_super_admin:
            raise ValidationException("User is already a platform admin")

        values = {"is_platform_admin": True, "is_super_admin": cmd.set_super_admin}
        updated = await self._repo.update_user(cmd.user_id, **values)
        await self._repo.log_action(
            admin_user_id=cmd.admin_user_id, action="promote_platform_admin",
            target_type="user", target_id=cmd.user_id,
            action_metadata={"set_super_admin": cmd.set_super_admin},
            ip_address=cmd.ip_address, user_agent=cmd.user_agent,
        )
        return updated
