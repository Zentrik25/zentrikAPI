from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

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

    @field_validator("slug", mode="before")
    @classmethod
    def empty_slug_to_none(cls, v: str | None) -> str | None:
        return None if v == "" else v


class DeleteWorkspaceRequest(BaseModel):
    confirm_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Must exactly match the workspace name to confirm deletion.",
    )


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    owner_user_id: uuid.UUID
    status: WorkspaceStatus
    created_at: datetime
    updated_at: datetime
