from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.tenants.domain.entities import Workspace, WorkspaceStatus
from app.modules.tenants.domain.policies import (
    ensure_mutable,
    ensure_owner,
    normalize_slug,
    validate_name,
    validate_slug,
    validate_status_transition,
)
from app.modules.tenants.domain.repository import WorkspaceRepository
from app.shared.kernel.exceptions import (
    ConflictException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)


@dataclass
class UpdateWorkspaceCommand:
    workspace_id: uuid.UUID
    actor_user_id: uuid.UUID
    name: str | None = None
    slug: str | None = None
    status: WorkspaceStatus | None = None


class UpdateWorkspaceHandler:
    def __init__(self, workspace_repo: WorkspaceRepository) -> None:
        self._workspaces = workspace_repo

    async def handle(self, cmd: UpdateWorkspaceCommand) -> Workspace:
        workspace = await self._workspaces.find_by_id(cmd.workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")

        try:
            ensure_owner(workspace, cmd.actor_user_id)
            ensure_mutable(workspace)
        except PermissionError as exc:
            raise ForbiddenException(str(exc)) from exc

        if cmd.name is not None:
            name = cmd.name.strip()
            try:
                validate_name(name)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc
            workspace.rename(name)

        if cmd.slug is not None:
            slug = normalize_slug(cmd.slug)
            try:
                validate_slug(slug)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc

            if slug != workspace.slug:
                existing = await self._workspaces.find_by_slug(slug)
                if existing is not None and existing.id != workspace.id:
                    raise ConflictException(
                        f"Workspace slug '{slug}' is already taken"
                    )
                workspace.reslug(slug)

        if cmd.status is not None and cmd.status != workspace.status:
            try:
                validate_status_transition(workspace.status, cmd.status)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc
            workspace.transition_status(cmd.status)

        return await self._workspaces.update(workspace)
