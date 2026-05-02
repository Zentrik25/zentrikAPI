from __future__ import annotations

import uuid

from app.modules.knowledge.domain.entities import KnowledgeEntry, KnowledgeType
from app.modules.knowledge.domain.repository import KnowledgeRepository


class ListKnowledgeQuery:
    def __init__(self, knowledge_repo: KnowledgeRepository) -> None:
        self._repo = knowledge_repo

    async def execute(
        self,
        tenant_id: uuid.UUID,
        *,
        knowledge_type: KnowledgeType | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[KnowledgeEntry], int]:
        entries = await self._repo.list_active_for_tenant(
            tenant_id,
            knowledge_type=knowledge_type,
            limit=limit,
            offset=offset,
        )
        total = await self._repo.count_active_for_tenant(
            tenant_id, knowledge_type=knowledge_type
        )
        return entries, total
