from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.knowledge.domain.entities import KnowledgeType


class CreateKnowledgeRequest(BaseModel):
    workspace_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=255, examples=["Store Hours"])
    content: str = Field(..., min_length=1, examples=["Mon-Fri 9am-5pm, Sat 10am-2pm"])
    knowledge_type: KnowledgeType = Field(default=KnowledgeType.GENERAL)


class UpdateKnowledgeRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = Field(default=None, min_length=1)
    knowledge_type: KnowledgeType | None = Field(default=None)


class KnowledgeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID = Field(..., validation_alias="tenant_id")
    title: str
    content: str
    knowledge_type: KnowledgeType
    status: str
    created_by: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class PaginationMeta(BaseModel):
    total: int
    limit: int
    offset: int


class KnowledgeListResponse(BaseModel):
    items: list[KnowledgeResponse]
    meta: PaginationMeta


class KnowledgeRelevantResponse(BaseModel):
    items: list[KnowledgeResponse]
    query: str
