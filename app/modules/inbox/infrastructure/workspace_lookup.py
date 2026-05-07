from __future__ import annotations

import uuid

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.types import Uuid

from app.modules.inbox.domain.workspace_lookup import WorkspaceSummary


class SqlWorkspaceLookup:
    """Reads the canonical `tenants` table without importing the tenants
    module's ORM. Mirrors the same pattern used by onboarding and the
    WhatsApp channel module so module boundaries stay clean.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find(
        self, workspace_id: uuid.UUID
    ) -> WorkspaceSummary | None:
        stmt = text(
            "SELECT id, owner_user_id, status FROM tenants WHERE id = :id"
        ).bindparams(bindparam("id", type_=Uuid))
        result = await self._session.execute(stmt, {"id": workspace_id})
        row = result.first()
        if row is None:
            return None

        raw_id, raw_owner, status = row
        return WorkspaceSummary(
            id=_coerce_uuid(raw_id),
            owner_user_id=_coerce_uuid(raw_owner),
            is_archived=(status == "archived"),
            is_active=(status == "active"),
        )


def _coerce_uuid(value: object) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(str(value))
