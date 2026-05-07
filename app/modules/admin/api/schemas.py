from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ── Request schemas ────────────────────────────────────────────────


class BanUserRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1024)


class UnbanUserRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1024)


class PromotePlatformAdminRequest(BaseModel):
    set_super_admin: bool = False


class DemotePlatformAdminRequest(BaseModel):
    pass


class SuspendWorkspaceRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1024)


class ActivateWorkspaceRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1024)


class UpdateSystemFlagRequest(BaseModel):
    value: dict[str, Any]
    reason: str = Field(..., min_length=1, max_length=1024)


# ── Response schemas ───────────────────────────────────────────────


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    is_platform_admin: bool
    is_super_admin: bool
    is_banned: bool
    banned_at: datetime | None
    banned_reason: str | None
    email_verified: bool
    created_at: datetime
    updated_at: datetime


class WorkspaceSummary(BaseModel):
    """Lightweight workspace stitched into user detail."""
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    slug: str
    status: str
    owner_user_id: uuid.UUID


class UserDetailResponse(UserResponse):
    workspaces: list[WorkspaceSummary] = Field(default_factory=list)
    workspace_count: int = 0
    is_banned: bool
    banned_at: datetime | None
    banned_reason: str | None


class WorkspaceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    owner_user_id: uuid.UUID
    status: str
    suspended_at: datetime | None
    suspended_reason: str | None
    created_at: datetime
    updated_at: datetime


class OwnerSummary(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str


class WorkspaceDetailResponse(WorkspaceResponse):
    owner: OwnerSummary | None = None
    channel_count: int = 0
    agent_count: int = 0
    message_count_today: int = 0


class PaginatedUsersResponse(BaseModel):
    users: list[UserResponse]
    total: int
    page: int
    page_size: int


class PaginatedWorkspacesResponse(BaseModel):
    workspaces: list[WorkspaceResponse]
    total: int
    page: int
    page_size: int


class SystemMetricsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_users: int
    total_active_users: int
    total_banned_users: int
    total_workspaces: int
    total_suspended_workspaces: int
    messages_today: int = 0
    ai_calls_today: int = 0
    webhooks_today: int = 0


class UsageEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    workspace_id: uuid.UUID
    workspace_name: str
    message_count: int
    ai_call_count: int


class UsageOverviewResponse(BaseModel):
    top_by_messages: list[UsageEntry] = Field(default_factory=list)
    top_by_ai_calls: list[UsageEntry] = Field(default_factory=list)


class SystemFlagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    key: str
    value: dict[str, Any]
    description: str | None
    updated_by: uuid.UUID | None
    updated_at: datetime
    created_at: datetime


class AdminActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    admin_user_id: uuid.UUID
    action: str
    target_type: str
    target_id: uuid.UUID | None
    reason: str | None
    action_metadata: dict[str, Any] | None = Field(default=None, validation_alias="action_metadata")
    ip_address: str | None
    user_agent: str | None
    created_at: datetime


class PaginatedAuditLogResponse(BaseModel):
    actions: list[AdminActionResponse]
    total: int
    page: int
    page_size: int
