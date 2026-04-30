from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class WorkspaceSummary:
    """Minimal projection of a workspace for ownership/eligibility checks.

    Lives in the onboarding domain so this module never imports another
    module's ORM. The infrastructure adapter that fulfils this port is free
    to query the `tenants` table directly.
    """

    id: uuid.UUID
    owner_user_id: uuid.UUID
    is_archived: bool


class WorkspaceLookup(Protocol):
    async def find(self, workspace_id: uuid.UUID) -> WorkspaceSummary | None: ...
