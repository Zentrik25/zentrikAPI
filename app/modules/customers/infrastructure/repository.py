from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.customers.domain.entities import (
    ConversationSummary,
    CustomerIntent,
    CustomerProfile,
)
from app.modules.customers.infrastructure.models import (
    ConversationSummaryModel,
    CustomerProfileModel,
)


def _to_profile(model: CustomerProfileModel) -> CustomerProfile:
    return CustomerProfile(
        id=model.id,
        tenant_id=model.tenant_id,
        phone=model.phone,
        display_name=model.display_name,
        preferred_language=model.preferred_language,
        notes_summary=model.notes_summary,
        last_intent=CustomerIntent(model.last_intent),
        last_seen_at=model.last_seen_at,
        escalation_count=model.escalation_count,
        total_conversations=model.total_conversations,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _to_summary(model: ConversationSummaryModel) -> ConversationSummary:
    return ConversationSummary(
        id=model.id,
        tenant_id=model.tenant_id,
        customer_id=model.customer_id,
        summary_text=model.summary_text,
        message_count=model.message_count,
        first_message_at=model.first_message_at,
        last_message_at=model.last_message_at,
        created_at=model.created_at,
    )


class SqlCustomerProfileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_phone(
        self, tenant_id: uuid.UUID, phone: str
    ) -> CustomerProfile | None:
        result = await self._session.execute(
            select(CustomerProfileModel).where(
                CustomerProfileModel.tenant_id == tenant_id,
                CustomerProfileModel.phone == phone,
            )
        )
        model = result.scalar_one_or_none()
        return _to_profile(model) if model else None

    async def find_by_id(
        self, customer_id: uuid.UUID
    ) -> CustomerProfile | None:
        result = await self._session.execute(
            select(CustomerProfileModel).where(
                CustomerProfileModel.id == customer_id,
            )
        )
        model = result.scalar_one_or_none()
        return _to_profile(model) if model else None

    async def upsert(self, profile: CustomerProfile) -> CustomerProfile:
        stmt = sqlite_insert(CustomerProfileModel).values(
            id=profile.id,
            tenant_id=profile.tenant_id,
            phone=profile.phone,
            display_name=profile.display_name,
            preferred_language=profile.preferred_language,
            notes_summary=profile.notes_summary,
            last_intent=profile.last_intent.value,
            last_seen_at=profile.last_seen_at,
            escalation_count=profile.escalation_count,
            total_conversations=profile.total_conversations,
        ).on_conflict_do_update(
            index_elements=["tenant_id", "phone"],
            set_={
                "display_name": profile.display_name,
                "preferred_language": profile.preferred_language,
                "notes_summary": profile.notes_summary,
                "last_intent": profile.last_intent.value,
                "last_seen_at": profile.last_seen_at,
                "escalation_count": profile.escalation_count,
                "total_conversations": profile.total_conversations,
            },
        )
        await self._session.execute(stmt)
        await self._session.flush()

        # Re-fetch to get the actual row (including the id for inserts).
        result = await self._session.execute(
            select(CustomerProfileModel).where(
                CustomerProfileModel.tenant_id == profile.tenant_id,
                CustomerProfileModel.phone == profile.phone,
            )
        )
        model = result.scalar_one()
        return _to_profile(model)

    async def list_for_tenant(
        self, tenant_id: uuid.UUID, *, limit: int = 50, offset: int = 0
    ) -> list[CustomerProfile]:
        result = await self._session.execute(
            select(CustomerProfileModel)
            .where(CustomerProfileModel.tenant_id == tenant_id)
            .order_by(CustomerProfileModel.last_seen_at.desc().nulls_last())
            .limit(limit)
            .offset(offset)
        )
        return [_to_profile(m) for m in result.scalars().all()]


class SqlConversationSummaryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, summary: ConversationSummary) -> ConversationSummary:
        model = ConversationSummaryModel(
            id=summary.id,
            tenant_id=summary.tenant_id,
            customer_id=summary.customer_id,
            summary_text=summary.summary_text,
            message_count=summary.message_count,
            first_message_at=summary.first_message_at,
            last_message_at=summary.last_message_at,
        )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return _to_summary(model)

    async def list_for_customer(
        self,
        customer_id: uuid.UUID,
        *,
        limit: int = 10,
        offset: int = 0,
    ) -> list[ConversationSummary]:
        result = await self._session.execute(
            select(ConversationSummaryModel)
            .where(ConversationSummaryModel.customer_id == customer_id)
            .order_by(ConversationSummaryModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return [_to_summary(m) for m in result.scalars().all()]
