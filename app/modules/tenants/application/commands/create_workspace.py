from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.tenants.domain.entities import Workspace, WorkspaceStatus
from app.modules.tenants.domain.policies import (
    normalize_slug,
    validate_name,
    validate_slug,
)
from app.modules.tenants.domain.repository import WorkspaceRepository
from app.shared.kernel.exceptions import ConflictException, ValidationException


@dataclass
class CreateWorkspaceCommand:
    name: str
    slug: str | None
    owner_user_id: uuid.UUID


class CreateWorkspaceHandler:
    def __init__(self, workspace_repo: WorkspaceRepository) -> None:
        self._workspaces = workspace_repo

    async def handle(self, cmd: CreateWorkspaceCommand) -> Workspace:
        name = cmd.name.strip()
        try:
            validate_name(name)
        except ValueError as exc:
            raise ValidationException(str(exc)) from exc

        slug_source = cmd.slug if cmd.slug else name
        slug = normalize_slug(slug_source)
        try:
            validate_slug(slug)
        except ValueError as exc:
            raise ValidationException(str(exc)) from exc

        if await self._workspaces.find_by_slug(slug) is not None:
            raise ConflictException(f"Workspace slug '{slug}' is already taken")

        workspace = Workspace(
            id=uuid.uuid4(),
            name=name,
            slug=slug,
            owner_user_id=cmd.owner_user_id,
            status=WorkspaceStatus.ACTIVE,
        )
        return await self._workspaces.save(workspace)
