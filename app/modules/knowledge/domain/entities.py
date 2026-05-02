from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class KnowledgeType(StrEnum):
    FAQ = "faq"
    POLICY = "policy"
    SERVICE = "service"
    PRICING = "pricing"
    HOURS = "hours"
    CONTACT = "contact"
    GENERAL = "general"


class KnowledgeStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


@dataclass
class KnowledgeEntry:
    id: uuid.UUID
    tenant_id: uuid.UUID
    title: str
    content: str
    knowledge_type: KnowledgeType
    status: KnowledgeStatus = KnowledgeStatus.ACTIVE
    created_by: uuid.UUID | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def archive(self) -> None:
        self.status = KnowledgeStatus.ARCHIVED

    def is_active(self) -> bool:
        return self.status is KnowledgeStatus.ACTIVE
