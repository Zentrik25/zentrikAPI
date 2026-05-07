from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.domain.entities import KnowledgeEntry, KnowledgeStatus, KnowledgeType
from app.modules.knowledge.infrastructure.models import KnowledgeEntryModel


def _to_entity(model: KnowledgeEntryModel) -> KnowledgeEntry:
    return KnowledgeEntry(
        id=model.id,
        tenant_id=model.tenant_id,
        title=model.title,
        content=model.content,
        knowledge_type=KnowledgeType(model.knowledge_type),
        status=KnowledgeStatus(model.status),
        created_by=model.created_by,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SqlKnowledgeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_id(self, entry_id: uuid.UUID) -> KnowledgeEntry | None:
        result = await self._session.execute(
            select(KnowledgeEntryModel).where(KnowledgeEntryModel.id == entry_id)
        )
        model = result.scalar_one_or_none()
        return _to_entity(model) if model else None

    async def find_by_id_and_tenant(
        self, entry_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> KnowledgeEntry | None:
        result = await self._session.execute(
            select(KnowledgeEntryModel).where(
                KnowledgeEntryModel.id == entry_id,
                KnowledgeEntryModel.tenant_id == tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        return _to_entity(model) if model else None

    async def list_active_for_tenant(
        self,
        tenant_id: uuid.UUID,
        *,
        knowledge_type: KnowledgeType | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[KnowledgeEntry]:
        stmt = (
            select(KnowledgeEntryModel)
            .where(
                KnowledgeEntryModel.tenant_id == tenant_id,
                KnowledgeEntryModel.status == KnowledgeStatus.ACTIVE.value,
            )
            .order_by(KnowledgeEntryModel.updated_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if knowledge_type is not None:
            stmt = stmt.where(KnowledgeEntryModel.knowledge_type == knowledge_type.value)

        result = await self._session.execute(stmt)
        return [_to_entity(m) for m in result.scalars().all()]

    async def count_active_for_tenant(
        self,
        tenant_id: uuid.UUID,
        *,
        knowledge_type: KnowledgeType | None = None,
    ) -> int:
        stmt = select(func.count(KnowledgeEntryModel.id)).where(
            KnowledgeEntryModel.tenant_id == tenant_id,
            KnowledgeEntryModel.status == KnowledgeStatus.ACTIVE.value,
        )
        if knowledge_type is not None:
            stmt = stmt.where(KnowledgeEntryModel.knowledge_type == knowledge_type.value)

        result = await self._session.execute(stmt)
        return result.scalar_one()

    async def get_relevant(
        self, tenant_id: uuid.UUID, query: str, *, limit: int = 5
    ) -> list[KnowledgeEntry]:
        safe = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{safe}%"
        stmt = (
            select(KnowledgeEntryModel)
            .where(
                KnowledgeEntryModel.tenant_id == tenant_id,
                KnowledgeEntryModel.status == KnowledgeStatus.ACTIVE.value,
                or_(
                    KnowledgeEntryModel.title.ilike(pattern, escape="\\"),
                    KnowledgeEntryModel.content.ilike(pattern, escape="\\"),
                ),
            )
            .order_by(KnowledgeEntryModel.updated_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return [_to_entity(m) for m in result.scalars().all()]

    async def save(self, entry: KnowledgeEntry) -> KnowledgeEntry:
        model = KnowledgeEntryModel(
            id=entry.id,
            tenant_id=entry.tenant_id,
            title=entry.title,
            content=entry.content,
            knowledge_type=entry.knowledge_type.value,
            status=entry.status.value,
            created_by=entry.created_by,
        )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return _to_entity(model)

    async def update(self, entry: KnowledgeEntry) -> KnowledgeEntry:
        await self._session.execute(
            update(KnowledgeEntryModel)
            .where(KnowledgeEntryModel.id == entry.id)
            .values(
                title=entry.title,
                content=entry.content,
                knowledge_type=entry.knowledge_type.value,
                status=entry.status.value,
            )
        )
        await self._session.flush()
        result = await self._session.execute(
            select(KnowledgeEntryModel).where(KnowledgeEntryModel.id == entry.id)
        )
        model = result.scalar_one()
        return _to_entity(model)
