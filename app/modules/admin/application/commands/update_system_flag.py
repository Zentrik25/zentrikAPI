from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from app.modules.admin.infrastructure.models import SystemFlagModel
from app.modules.admin.infrastructure.repository import AdminRepository
from app.shared.kernel.exceptions import ForbiddenException


SUPER_ADMIN_ONLY_FLAGS = frozenset({"maintenance_mode", "registration_enabled"})


@dataclass
class UpdateSystemFlagCommand:
    key: str
    value: dict[str, Any]
    reason: str
    admin_user_id: uuid.UUID
    admin_is_super_admin: bool
    ip_address: str | None = None
    user_agent: str | None = None


class UpdateSystemFlagHandler:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def handle(self, cmd: UpdateSystemFlagCommand) -> SystemFlagModel:
        if cmd.key in SUPER_ADMIN_ONLY_FLAGS and not cmd.admin_is_super_admin:
            raise ForbiddenException(f"Only a super admin can update the '{cmd.key}' flag")

        flag = await self._repo.upsert_flag(key=cmd.key, value=cmd.value, updated_by=cmd.admin_user_id)
        await self._repo.log_action(
            admin_user_id=cmd.admin_user_id, action="update_system_flag",
            target_type="system_flag", target_id=None, reason=cmd.reason,
            action_metadata={"key": cmd.key, "value": cmd.value},
            ip_address=cmd.ip_address, user_agent=cmd.user_agent,
        )
        return flag
