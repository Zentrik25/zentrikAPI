from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.tenants.domain.entities import Workspace
from app.modules.tenants.domain.policies import ensure_owner
from app.modules.tenants.domain.repository import WorkspaceRepository
from app.shared.kernel.exceptions import (
    ForbiddenException,
    NotFoundException,
    ValidationException,
)


@dataclass
class DeleteWorkspaceCommand:
    workspace_id: uuid.UUID
    actor_user_id: uuid.UUID
    confirm_name: str


class DeleteWorkspaceHandler:
    def __init__(self, workspace_repo: WorkspaceRepository) -> None:
        self._workspaces = workspace_repo

    async def handle(self, cmd: DeleteWorkspaceCommand) -> Workspace:
        workspace = await self._workspaces.find_by_id(cmd.workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")

        try:
            ensure_owner(workspace, cmd.actor_user_id)
        except PermissionError as exc:
            raise ForbiddenException(str(exc)) from exc

        if cmd.confirm_name.strip().lower() != workspace.name.strip().lower():
            raise ValidationException(
                "Confirmation name does not match workspace name"
            )

        await self._workspaces.delete(cmd.workspace_id)
        return workspace
