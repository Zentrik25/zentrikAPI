from __future__ import annotations

import re
import uuid

from app.modules.tenants.domain.entities import Workspace, WorkspaceStatus

_SLUG_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{1,48}[a-z0-9])?$")
_SLUG_NORMALIZE = re.compile(r"[^a-z0-9]+")

NAME_MIN_LENGTH = 1
NAME_MAX_LENGTH = 100
SLUG_MIN_LENGTH = 3
SLUG_MAX_LENGTH = 50


def normalize_slug(raw: str) -> str:
    """Lowercase, collapse non-alphanumerics into single dashes, trim leading/trailing dashes."""
    lowered = raw.strip().lower()
    collapsed = _SLUG_NORMALIZE.sub("-", lowered)
    return collapsed.strip("-")


def validate_slug(slug: str) -> None:
    """Raise ValueError if slug does not meet workspace slug requirements."""
    if len(slug) < SLUG_MIN_LENGTH or len(slug) > SLUG_MAX_LENGTH:
        raise ValueError(
            f"Slug must be between {SLUG_MIN_LENGTH} and {SLUG_MAX_LENGTH} characters"
        )
    if not _SLUG_PATTERN.match(slug):
        raise ValueError(
            "Slug must contain only lowercase letters, digits, and dashes, "
            "and may not start or end with a dash"
        )


def validate_name(name: str) -> None:
    cleaned = name.strip()
    if len(cleaned) < NAME_MIN_LENGTH or len(cleaned) > NAME_MAX_LENGTH:
        raise ValueError(
            f"Name must be between {NAME_MIN_LENGTH} and {NAME_MAX_LENGTH} characters"
        )


_ALLOWED_TRANSITIONS: dict[WorkspaceStatus, frozenset[WorkspaceStatus]] = {
    WorkspaceStatus.PROVISIONING: frozenset(
        {WorkspaceStatus.ACTIVE, WorkspaceStatus.ARCHIVED}
    ),
    WorkspaceStatus.ACTIVE: frozenset(
        {WorkspaceStatus.SUSPENDED, WorkspaceStatus.ARCHIVED}
    ),
    WorkspaceStatus.SUSPENDED: frozenset(
        {WorkspaceStatus.ACTIVE, WorkspaceStatus.ARCHIVED}
    ),
    WorkspaceStatus.ARCHIVED: frozenset(),
}


def validate_status_transition(
    current: WorkspaceStatus, target: WorkspaceStatus
) -> None:
    """Raise ValueError if `current → target` is not a permitted transition.

    ARCHIVED is terminal. PROVISIONING/ACTIVE/SUSPENDED can move freely between
    each other (excluding self-transitions, which are no-ops handled upstream).
    """
    if current == target:
        return
    allowed = _ALLOWED_TRANSITIONS[current]
    if target not in allowed:
        raise ValueError(
            f"Cannot transition workspace from {current.value} to {target.value}"
        )


def ensure_owner(workspace: Workspace, user_id: uuid.UUID) -> None:
    """Raise PermissionError if `user_id` is not the workspace owner."""
    if not workspace.is_owned_by(user_id):
        raise PermissionError("Only the workspace owner can perform this action")


def ensure_mutable(workspace: Workspace) -> None:
    """Raise PermissionError if the workspace is archived (read-only)."""
    if not workspace.is_mutable():
        raise PermissionError("Archived workspaces cannot be modified")
