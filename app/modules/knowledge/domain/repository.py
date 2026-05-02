from __future__ import annotations

import uuid
from typing import Protocol

from app.modules.knowledge.domain.entities import KnowledgeEntry, KnowledgeType


class KnowledgeRepository(Protocol):
    async def find_by_id(self, entry_id: uuid.UUID) -> KnowledgeEntry | None: ...

    async def find_by_id_and_tenant(
        self, entry_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> KnowledgeEntry | None: ...

    async def list_active_for_tenant(
        self,
        tenant_id: uuid.UUID,
        *,
        knowledge_type: KnowledgeType | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[KnowledgeEntry]: ...

    async def count_active_for_tenant(
        self,
        tenant_id: uuid.UUID,
        *,
        knowledge_type: KnowledgeType | None = None,
    ) -> int: ...

    async def get_relevant(
        self, tenant_id: uuid.UUID, query: str, *, limit: int = 5
    ) -> list[KnowledgeEntry]: ...

    async def save(self, entry: KnowledgeEntry) -> KnowledgeEntry: ...

    async def update(self, entry: KnowledgeEntry) -> KnowledgeEntry: ...
