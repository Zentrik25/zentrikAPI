from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.tenants.domain.entities import WorkspaceStatus


class CreateWorkspaceRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, examples=["Acme Inc."])
    slug: str | None = Field(
        default=None,
        min_length=3,
        max_length=50,
        examples=["acme"],
        description="URL-safe identifier. Auto-derived from name if omitted.",
    )


class UpdateWorkspaceRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = Field(default=None, min_length=3, max_length=50)
    status: WorkspaceStatus | None = Field(default=None)


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    owner_user_id: uuid.UUID
    status: WorkspaceStatus
    created_at: datetime
    updated_at: datetime
