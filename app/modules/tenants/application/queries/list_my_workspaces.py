from __future__ import annotations

import uuid

from app.modules.tenants.domain.entities import Workspace
from app.modules.tenants.domain.repository import WorkspaceRepository


class ListMyWorkspacesQuery:
    """Return every workspace owned by the given user, oldest first."""

    def __init__(self, workspace_repo: WorkspaceRepository) -> None:
        self._workspaces = workspace_repo

    async def execute(self, user_id: uuid.UUID) -> list[Workspace]:
        return await self._workspaces.list_owned_by(user_id)
