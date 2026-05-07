from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class WorkspaceSummary:
    id: uuid.UUID
    owner_user_id: uuid.UUID
    is_archived: bool
    is_active: bool


class WorkspaceLookup(Protocol):
    async def find(self, workspace_id: uuid.UUID) -> WorkspaceSummary | None: ...
