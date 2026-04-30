from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.admin.infrastructure.repository import AdminRepository, WorkspaceProjection
from app.shared.kernel.exceptions import NotFoundException, ValidationException


@dataclass
class ActivateWorkspaceCommand:
    workspace_id: uuid.UUID
    admin_user_id: uuid.UUID
    reason: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None


class ActivateWorkspaceHandler:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def handle(self, cmd: ActivateWorkspaceCommand) -> WorkspaceProjection:
        target = await self._repo.get_workspace(cmd.workspace_id)
        if target is None:
            raise NotFoundException("Workspace not found")
        if target.status not in ("suspended",):
            raise ValidationException(f"Cannot activate workspace in '{target.status}' status")

        updated = await self._repo.update_workspace(
            cmd.workspace_id, status="active", suspended_at=None, suspended_reason=None,
        )
        await self._repo.log_action(
            admin_user_id=cmd.admin_user_id, action="activate_workspace",
            target_type="workspace", target_id=cmd.workspace_id,
            reason=cmd.reason, ip_address=cmd.ip_address, user_agent=cmd.user_agent,
        )
        return updated
