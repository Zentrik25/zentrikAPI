from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from app.modules.admin.infrastructure.repository import AdminRepository, WorkspaceProjection
from app.shared.kernel.exceptions import NotFoundException, ValidationException


@dataclass
class SuspendWorkspaceCommand:
    workspace_id: uuid.UUID
    reason: str
    admin_user_id: uuid.UUID
    ip_address: str | None = None
    user_agent: str | None = None


class SuspendWorkspaceHandler:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def handle(self, cmd: SuspendWorkspaceCommand) -> WorkspaceProjection:
        target = await self._repo.get_workspace(cmd.workspace_id)
        if target is None:
            raise NotFoundException("Workspace not found")
        if target.status == "suspended":
            raise ValidationException("Workspace is already suspended")
        if target.status == "archived":
            raise ValidationException("Cannot suspend an archived workspace")

        updated = await self._repo.update_workspace(
            cmd.workspace_id, status="suspended",
            suspended_at=datetime.now(timezone.utc), suspended_reason=cmd.reason,
        )
        await self._repo.log_action(
            admin_user_id=cmd.admin_user_id, action="suspend_workspace",
            target_type="workspace", target_id=cmd.workspace_id,
            reason=cmd.reason, ip_address=cmd.ip_address, user_agent=cmd.user_agent,
        )
        return updated
