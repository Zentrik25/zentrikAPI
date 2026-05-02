from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.knowledge.domain.entities import KnowledgeEntry
from app.modules.knowledge.domain.repository import KnowledgeRepository
from app.shared.kernel.exceptions import NotFoundException


@dataclass
class ArchiveKnowledgeCommand:
    entry_id: uuid.UUID
    tenant_id: uuid.UUID


class ArchiveKnowledgeHandler:
    def __init__(self, knowledge_repo: KnowledgeRepository) -> None:
        self._repo = knowledge_repo

    async def handle(self, cmd: ArchiveKnowledgeCommand) -> KnowledgeEntry:
        entry = await self._repo.find_by_id_and_tenant(cmd.entry_id, cmd.tenant_id)
        if entry is None:
            raise NotFoundException("Knowledge entry not found")

        entry.archive()
        return await self._repo.update(entry)
