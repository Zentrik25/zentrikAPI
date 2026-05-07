from __future__ import annotations

import uuid

from sqlalchemy import delete as sql_delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agents.domain.entities import Agent, AgentStatus, LLMProvider, ResponseStyle
from app.modules.agents.infrastructure.models import AgentModel


def _to_entity(model: AgentModel) -> Agent:
    return Agent(
        id=model.id,
        tenant_id=model.tenant_id,
        name=model.name,
        status=AgentStatus(model.status),
        is_default=model.is_default,
        tone=model.tone,
        business_description=model.business_description,
        fallback_message=model.fallback_message,
        handoff_message=model.handoff_message,
        response_style=ResponseStyle(model.response_style),
        escalation_keywords=list(model.escalation_keywords or []),
        allowed_topics=list(model.allowed_topics or []),
        blocked_topics=list(model.blocked_topics or []),
        business_hours_start=model.business_hours_start,
        business_hours_end=model.business_hours_end,
        business_hours_timezone=model.business_hours_timezone,
        provider=LLMProvider(model.provider),
        model=model.model,
        temperature=model.temperature,
        max_tokens=model.max_tokens,
        auto_reply_enabled=model.auto_reply_enabled,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SqlAgentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_id_and_tenant(
        self, agent_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> Agent | None:
        result = await self._session.execute(
            select(AgentModel).where(
                AgentModel.id == agent_id,
                AgentModel.tenant_id == tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        return _to_entity(model) if model else None

    async def find_default_for_tenant(
        self, tenant_id: uuid.UUID
    ) -> Agent | None:
        result = await self._session.execute(
            select(AgentModel).where(
                AgentModel.tenant_id == tenant_id,
                AgentModel.is_default.is_(True),
            )
        )
        model = result.scalar_one_or_none()
        return _to_entity(model) if model else None

    async def list_for_tenant(self, tenant_id: uuid.UUID) -> list[Agent]:
        result = await self._session.execute(
            select(AgentModel)
            .where(AgentModel.tenant_id == tenant_id)
            .order_by(AgentModel.created_at.asc())
        )
        return [_to_entity(m) for m in result.scalars().all()]

    async def save(self, agent: Agent) -> Agent:
        model = AgentModel(
            id=agent.id,
            tenant_id=agent.tenant_id,
            name=agent.name,
            status=agent.status.value,
            is_default=agent.is_default,
            tone=agent.tone,
            business_description=agent.business_description,
            fallback_message=agent.fallback_message,
            handoff_message=agent.handoff_message,
            response_style=agent.response_style.value,
            escalation_keywords=list(agent.escalation_keywords),
            allowed_topics=list(agent.allowed_topics),
            blocked_topics=list(agent.blocked_topics),
            business_hours_start=agent.business_hours_start,
            business_hours_end=agent.business_hours_end,
            business_hours_timezone=agent.business_hours_timezone,
            provider=agent.provider.value,
            model=agent.model,
            temperature=agent.temperature,
            max_tokens=agent.max_tokens,
            auto_reply_enabled=agent.auto_reply_enabled,
        )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return _to_entity(model)

    async def update(self, agent: Agent) -> Agent:
        await self._session.execute(
            update(AgentModel)
            .where(AgentModel.id == agent.id)
            .values(
                name=agent.name,
                status=agent.status.value,
                is_default=agent.is_default,
                tone=agent.tone,
                business_description=agent.business_description,
                fallback_message=agent.fallback_message,
                handoff_message=agent.handoff_message,
                response_style=agent.response_style.value,
                escalation_keywords=list(agent.escalation_keywords),
                allowed_topics=list(agent.allowed_topics),
                blocked_topics=list(agent.blocked_topics),
                business_hours_start=agent.business_hours_start,
                business_hours_end=agent.business_hours_end,
                business_hours_timezone=agent.business_hours_timezone,
                provider=agent.provider.value,
                model=agent.model,
                temperature=agent.temperature,
                max_tokens=agent.max_tokens,
                auto_reply_enabled=agent.auto_reply_enabled,
            )
        )
        await self._session.flush()
        result = await self._session.execute(
            select(AgentModel).where(AgentModel.id == agent.id)
        )
        model = result.scalar_one()
        return _to_entity(model)

    async def delete(self, agent_id: uuid.UUID) -> None:
        await self._session.execute(
            sql_delete(AgentModel).where(AgentModel.id == agent_id)
        )
        await self._session.flush()
