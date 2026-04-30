from __future__ import annotations

import uuid
from typing import Protocol

from app.modules.tenants.domain.entities import Workspace


class WorkspaceRepository(Protocol):
    async def find_by_id(self, workspace_id: uuid.UUID) -> Workspace | None: ...

    async def find_by_slug(self, slug: str) -> Workspace | None: ...

    async def list_owned_by(self, user_id: uuid.UUID) -> list[Workspace]: ...

    async def save(self, workspace: Workspace) -> Workspace: ...

    async def update(self, workspace: Workspace) -> Workspace: ...
