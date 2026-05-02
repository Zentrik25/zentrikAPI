from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.application.commands.archive_knowledge import (
    ArchiveKnowledgeCommand,
    ArchiveKnowledgeHandler,
)
from app.modules.knowledge.application.commands.create_knowledge import (
    CreateKnowledgeCommand,
    CreateKnowledgeHandler,
)
from app.modules.knowledge.application.commands.update_knowledge import (
    UpdateKnowledgeCommand,
    UpdateKnowledgeHandler,
)
from app.modules.knowledge.application.queries.get_relevant_knowledge import (
    GetRelevantKnowledgeQuery,
)
from app.modules.knowledge.application.queries.list_knowledge import ListKnowledgeQuery
from app.modules.knowledge.domain.entities import KnowledgeEntry, KnowledgeType
from app.modules.knowledge.domain.workspace_lookup import WorkspaceLookup
from app.modules.knowledge.infrastructure.repository import SqlKnowledgeRepository
from app.modules.knowledge.infrastructure.workspace_lookup import SqlWorkspaceLookup
from app.shared.kernel.exceptions import ForbiddenException, NotFoundException

MAX_PAGE_SIZE = 200
DEFAULT_PAGE_SIZE = 50


class KnowledgeAppService:
    def __init__(
        self,
        session: AsyncSession,
        workspaces: WorkspaceLookup | None = None,
    ) -> None:
        self._repo = SqlKnowledgeRepository(session)
        self._workspaces: WorkspaceLookup = (
            workspaces if workspaces is not None else SqlWorkspaceLookup(session)
        )
        self._create_handler = CreateKnowledgeHandler(self._repo)
        self._update_handler = UpdateKnowledgeHandler(self._repo)
        self._archive_handler = ArchiveKnowledgeHandler(self._repo)
        self._list_query = ListKnowledgeQuery(self._repo)
        self._get_relevant_query = GetRelevantKnowledgeQuery(self._repo)

    async def _authorize_owner(
        self, *, workspace_id: uuid.UUID, actor_user_id: uuid.UUID
    ) -> None:
        workspace = await self._workspaces.find(workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")
        if workspace.owner_user_id != actor_user_id:
            raise ForbiddenException("Only the workspace owner can manage knowledge")

    async def create_entry(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        title: str,
        content: str,
        knowledge_type: KnowledgeType,
    ) -> KnowledgeEntry:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        cmd = CreateKnowledgeCommand(
            tenant_id=workspace_id,
            title=title,
            content=content,
            knowledge_type=knowledge_type,
            created_by=actor_user_id,
        )
        return await self._create_handler.handle(cmd)

    async def list_entries(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        knowledge_type: KnowledgeType | None = None,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> tuple[list[KnowledgeEntry], int]:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        return await self._list_query.execute(
            workspace_id, knowledge_type=knowledge_type, limit=limit, offset=offset
        )

    async def get_entry(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        entry_id: uuid.UUID,
    ) -> KnowledgeEntry:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        entry = await self._repo.find_by_id_and_tenant(entry_id, workspace_id)
        if entry is None:
            raise NotFoundException("Knowledge entry not found")
        return entry

    async def get_relevant(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        query: str,
        limit: int = 5,
    ) -> list[KnowledgeEntry]:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        return await self._get_relevant_query.execute(workspace_id, query, limit=limit)

    async def update_entry(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        entry_id: uuid.UUID,
        title: str | None = None,
        content: str | None = None,
        knowledge_type: KnowledgeType | None = None,
    ) -> KnowledgeEntry:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        cmd = UpdateKnowledgeCommand(
            entry_id=entry_id,
            tenant_id=workspace_id,
            title=title,
            content=content,
            knowledge_type=knowledge_type,
        )
        return await self._update_handler.handle(cmd)

    async def archive_entry(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        entry_id: uuid.UUID,
    ) -> KnowledgeEntry:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        cmd = ArchiveKnowledgeCommand(entry_id=entry_id, tenant_id=workspace_id)
        return await self._archive_handler.handle(cmd)
