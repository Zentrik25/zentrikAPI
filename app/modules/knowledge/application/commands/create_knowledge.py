from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.knowledge.domain.entities import (
    KnowledgeEntry,
    KnowledgeStatus,
    KnowledgeType,
)
from app.modules.knowledge.domain.repository import KnowledgeRepository
from app.shared.kernel.exceptions import ValidationException


@dataclass
class CreateKnowledgeCommand:
    tenant_id: uuid.UUID
    title: str
    content: str
    knowledge_type: KnowledgeType
    created_by: uuid.UUID | None = None


class CreateKnowledgeHandler:
    def __init__(self, knowledge_repo: KnowledgeRepository) -> None:
        self._repo = knowledge_repo

    async def handle(self, cmd: CreateKnowledgeCommand) -> KnowledgeEntry:
        title = cmd.title.strip()
        content = cmd.content.strip()

        if not title:
            raise ValidationException("Title is required")
        if len(title) > 255:
            raise ValidationException("Title must be 255 characters or fewer")
        if not content:
            raise ValidationException("Content is required")

        entry = KnowledgeEntry(
            id=uuid.uuid4(),
            tenant_id=cmd.tenant_id,
            title=title,
            content=content,
            knowledge_type=cmd.knowledge_type,
            status=KnowledgeStatus.ACTIVE,
            created_by=cmd.created_by,
        )
        return await self._repo.save(entry)
