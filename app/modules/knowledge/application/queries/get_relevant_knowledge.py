from __future__ import annotations

import uuid

from app.modules.knowledge.domain.entities import KnowledgeEntry
from app.modules.knowledge.domain.repository import KnowledgeRepository


class GetRelevantKnowledgeQuery:
    def __init__(self, knowledge_repo: KnowledgeRepository) -> None:
        self._repo = knowledge_repo

    async def execute(
        self, tenant_id: uuid.UUID, query: str, *, limit: int = 5
    ) -> list[KnowledgeEntry]:
        if not query.strip():
            return await self._repo.list_active_for_tenant(
                tenant_id, limit=limit, offset=0
            )
        return await self._repo.get_relevant(tenant_id, query.strip(), limit=limit)
