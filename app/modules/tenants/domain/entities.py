from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum


class WorkspaceStatus(StrEnum):
    """Lifecycle state of a workspace.

    PROVISIONING — created but not yet ready (reserved for async setup hooks).
    ACTIVE       — fully operational, default state on creation.
    SUSPENDED    — temporarily disabled (billing failure, owner action, abuse).
    ARCHIVED     — soft-deleted; read-only and excluded from default lists.
    """

    PROVISIONING = "provisioning"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    ARCHIVED = "archived"


@dataclass
class Workspace:
    id: uuid.UUID
    name: str
    slug: str
    owner_user_id: uuid.UUID
    status: WorkspaceStatus = WorkspaceStatus.ACTIVE
    suspended_at: datetime | None = None
    suspended_reason: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def is_owned_by(self, user_id: uuid.UUID) -> bool:
        return self.owner_user_id == user_id

    def is_mutable(self) -> bool:
        return self.status is not WorkspaceStatus.ARCHIVED

    def rename(self, name: str) -> None:
        self.name = name

    def reslug(self, slug: str) -> None:
        self.slug = slug

    def transition_status(self, new_status: WorkspaceStatus) -> None:
        self.status = new_status

    def suspend(self, reason: str | None = None) -> None:
        self.status = WorkspaceStatus.SUSPENDED
        self.suspended_at = datetime.now(timezone.utc)
        self.suspended_reason = reason

    def activate(self) -> None:
        self.status = WorkspaceStatus.ACTIVE
        self.suspended_at = None
        self.suspended_reason = None
