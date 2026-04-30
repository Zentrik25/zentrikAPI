from __future__ import annotations

import uuid

from app.modules.admin.infrastructure.repository import AdminRepository, WorkspaceProjection
from app.shared.kernel.exceptions import NotFoundException


class GetWorkspaceDetailQuery:
    def __init__(self, repo: AdminRepository) -> None:
        self._repo = repo

    async def execute(self, workspace_id: uuid.UUID) -> WorkspaceProjection:
        workspace = await self._repo.get_workspace(workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")
        return workspace
