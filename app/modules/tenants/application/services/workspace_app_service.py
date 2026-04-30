from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tenants.application.commands.create_workspace import (
    CreateWorkspaceCommand,
    CreateWorkspaceHandler,
)
from app.modules.tenants.application.commands.update_workspace import (
    UpdateWorkspaceCommand,
    UpdateWorkspaceHandler,
)
from app.modules.tenants.application.queries.list_my_workspaces import (
    ListMyWorkspacesQuery,
)
from app.modules.tenants.domain.entities import Workspace, WorkspaceStatus
from app.modules.tenants.infrastructure.repository import SqlWorkspaceRepository


class WorkspaceAppService:
    """Composition root for workspace use cases. One instance per request."""

    def __init__(self, session: AsyncSession) -> None:
        repo = SqlWorkspaceRepository(session)
        self._create_handler = CreateWorkspaceHandler(repo)
        self._update_handler = UpdateWorkspaceHandler(repo)
        self._list_query = ListMyWorkspacesQuery(repo)

    async def create_workspace(
        self,
        *,
        owner_user_id: uuid.UUID,
        name: str,
        slug: str | None,
    ) -> Workspace:
        cmd = CreateWorkspaceCommand(
            name=name,
            slug=slug,
            owner_user_id=owner_user_id,
        )
        return await self._create_handler.handle(cmd)

    async def list_my_workspaces(self, user_id: uuid.UUID) -> list[Workspace]:
        return await self._list_query.execute(user_id)

    async def update_workspace(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        name: str | None = None,
        slug: str | None = None,
        status: WorkspaceStatus | None = None,
    ) -> Workspace:
        cmd = UpdateWorkspaceCommand(
            workspace_id=workspace_id,
            actor_user_id=actor_user_id,
            name=name,
            slug=slug,
            status=status,
        )
        return await self._update_handler.handle(cmd)
