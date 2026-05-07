from __future__ import annotations

import uuid
from datetime import time

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agents.application.commands.create_agent import (
    CreateAgentCommand,
    CreateAgentHandler,
)
from app.modules.agents.application.commands.update_agent import (
    UNSET,
    UpdateAgentCommand,
    UpdateAgentHandler,
)
from app.modules.agents.application.queries.list_agents import ListAgentsQuery
from app.modules.agents.domain.entities import Agent, AgentStatus, LLMProvider, ResponseStyle
from app.modules.agents.domain.workspace_lookup import WorkspaceLookup
from app.modules.agents.infrastructure.repository import SqlAgentRepository
from app.modules.agents.infrastructure.workspace_lookup import SqlWorkspaceLookup
from app.shared.kernel.exceptions import ForbiddenException, NotFoundException


class AgentAppService:
    """Composition root for agent use cases. One instance per request."""

    def __init__(
        self,
        session: AsyncSession,
        workspaces: WorkspaceLookup | None = None,
    ) -> None:
        self._repo = SqlAgentRepository(session)
        self._workspaces: WorkspaceLookup = (
            workspaces if workspaces is not None else SqlWorkspaceLookup(session)
        )
        self._create_handler = CreateAgentHandler(self._repo)
        self._update_handler = UpdateAgentHandler(self._repo)
        self._list_query = ListAgentsQuery(self._repo)

    async def _authorize_owner(
        self, *, workspace_id: uuid.UUID, actor_user_id: uuid.UUID
    ) -> None:
        workspace = await self._workspaces.find(workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")
        if workspace.owner_user_id != actor_user_id:
            raise ForbiddenException("Only the workspace owner can manage agents")

    async def create_agent(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        name: str,
        tone: str | None = None,
        business_description: str | None = None,
        fallback_message: str | None = None,
        handoff_message: str | None = None,
        response_style: ResponseStyle = ResponseStyle.FRIENDLY,
        escalation_keywords: list[str] | None = None,
        allowed_topics: list[str] | None = None,
        blocked_topics: list[str] | None = None,
        business_hours_start: time | None = None,
        business_hours_end: time | None = None,
        business_hours_timezone: str = "UTC",
        provider: LLMProvider = LLMProvider.OPENAI,
        model: str = "gpt-4o-mini",
        temperature: float = 0.3,
        max_tokens: int = 1024,
        auto_reply_enabled: bool = True,
    ) -> Agent:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        cmd = CreateAgentCommand(
            tenant_id=workspace_id,
            name=name,
            tone=tone,
            business_description=business_description,
            fallback_message=fallback_message,
            handoff_message=handoff_message,
            response_style=response_style,
            escalation_keywords=list(escalation_keywords or []),
            allowed_topics=list(allowed_topics or []),
            blocked_topics=list(blocked_topics or []),
            business_hours_start=business_hours_start,
            business_hours_end=business_hours_end,
            business_hours_timezone=business_hours_timezone,
            provider=provider,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            auto_reply_enabled=auto_reply_enabled,
        )
        return await self._create_handler.handle(cmd)

    async def list_agents(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
    ) -> list[Agent]:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        return await self._list_query.execute(workspace_id)

    async def get_agent(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        agent_id: uuid.UUID,
    ) -> Agent:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        agent = await self._repo.find_by_id_and_tenant(agent_id, workspace_id)
        if agent is None:
            raise NotFoundException("Agent not found")
        return agent

    async def delete_agent(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        agent_id: uuid.UUID,
    ) -> Agent:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        agent = await self._repo.find_by_id_and_tenant(agent_id, workspace_id)
        if agent is None:
            raise NotFoundException("Agent not found")
        await self._repo.delete(agent_id)
        return agent

    async def update_agent(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        agent_id: uuid.UUID,
        name: str | None = None,
        status: AgentStatus | None = None,
        tone: str | None = UNSET,
        business_description: str | None = UNSET,
        fallback_message: str | None = None,
        handoff_message: str | None = None,
        response_style: ResponseStyle | None = None,
        escalation_keywords: list[str] | None = None,
        allowed_topics: list[str] | None = None,
        blocked_topics: list[str] | None = None,
        business_hours_start: time | None = UNSET,
        business_hours_end: time | None = UNSET,
        business_hours_timezone: str | None = None,
        provider: LLMProvider | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        auto_reply_enabled: bool | None = None,
    ) -> Agent:
        await self._authorize_owner(workspace_id=workspace_id, actor_user_id=actor_user_id)
        cmd = UpdateAgentCommand(
            agent_id=agent_id,
            tenant_id=workspace_id,
            name=name,
            status=status,
            tone=tone,
            business_description=business_description,
            fallback_message=fallback_message,
            handoff_message=handoff_message,
            response_style=response_style,
            escalation_keywords=escalation_keywords,
            allowed_topics=allowed_topics,
            blocked_topics=blocked_topics,
            business_hours_start=business_hours_start,
            business_hours_end=business_hours_end,
            business_hours_timezone=business_hours_timezone,
            provider=provider,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            auto_reply_enabled=auto_reply_enabled,
        )
        return await self._update_handler.handle(cmd)
