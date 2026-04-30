from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class WorkspaceSummary:
    """Local projection of a workspace, owned by this bounded context.

    Each module defines its own copy so it never imports another module's
    ORM. The infrastructure adapter queries the canonical `tenants` table
    by name.
    """

    id: uuid.UUID
    owner_user_id: uuid.UUID
    is_archived: bool


class WorkspaceLookup(Protocol):
    async def find(self, workspace_id: uuid.UUID) -> WorkspaceSummary | None: ...
