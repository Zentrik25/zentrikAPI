from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.knowledge.domain.entities import KnowledgeEntry, KnowledgeType
from app.modules.knowledge.domain.repository import KnowledgeRepository
from app.shared.kernel.exceptions import NotFoundException, ValidationException


@dataclass
class UpdateKnowledgeCommand:
    entry_id: uuid.UUID
    tenant_id: uuid.UUID
    title: str | None = None
    content: str | None = None
    knowledge_type: KnowledgeType | None = None


class UpdateKnowledgeHandler:
    def __init__(self, knowledge_repo: KnowledgeRepository) -> None:
        self._repo = knowledge_repo

    async def handle(self, cmd: UpdateKnowledgeCommand) -> KnowledgeEntry:
        entry = await self._repo.find_by_id_and_tenant(cmd.entry_id, cmd.tenant_id)
        if entry is None:
            raise NotFoundException("Knowledge entry not found")

        if cmd.title is not None:
            title = cmd.title.strip()
            if not title:
                raise ValidationException("Title is required")
            if len(title) > 255:
                raise ValidationException("Title must be 255 characters or fewer")
            entry.title = title

        if cmd.content is not None:
            content = cmd.content.strip()
            if not content:
                raise ValidationException("Content is required")
            entry.content = content

        if cmd.knowledge_type is not None:
            entry.knowledge_type = cmd.knowledge_type

        return await self._repo.update(entry)
