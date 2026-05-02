from __future__ import annotations

import uuid

from app.modules.agents.domain.entities import Agent
from app.modules.agents.domain.repository import AgentRepository


class ListAgentsQuery:
    def __init__(self, agent_repo: AgentRepository) -> None:
        self._repo = agent_repo

    async def execute(self, tenant_id: uuid.UUID) -> list[Agent]:
        return await self._repo.list_for_tenant(tenant_id)
