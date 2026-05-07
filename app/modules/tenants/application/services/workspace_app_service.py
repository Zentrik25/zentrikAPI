from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tenants.application.commands.create_workspace import (
    CreateWorkspaceCommand,
    CreateWorkspaceHandler,
)
from app.modules.tenants.application.commands.delete_workspace import (
    DeleteWorkspaceCommand,
    DeleteWorkspaceHandler,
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
from app.shared.kernel.exceptions import NotFoundException


class WorkspaceAppService:
    """Composition root for workspace use cases. One instance per request."""

    def __init__(self, session: AsyncSession) -> None:
        repo = SqlWorkspaceRepository(session)
        self._repo = repo
        self._create_handler = CreateWorkspaceHandler(repo)
        self._update_handler = UpdateWorkspaceHandler(repo)
        self._delete_handler = DeleteWorkspaceHandler(repo)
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

    async def get_workspace(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
    ) -> Workspace:
        workspace = await self._repo.find_by_id_and_owner(
            workspace_id, actor_user_id
        )
        if workspace is None:
            raise NotFoundException("Workspace not found")
        return workspace

    async def delete_workspace(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        confirm_name: str,
    ) -> Workspace:
        cmd = DeleteWorkspaceCommand(
            workspace_id=workspace_id,
            actor_user_id=actor_user_id,
            confirm_name=confirm_name,
        )
        return await self._delete_handler.handle(cmd)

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
