from __future__ import annotations

import uuid
from typing import Protocol

from app.modules.agents.domain.entities import Agent


class AgentRepository(Protocol):
    async def find_by_id_and_tenant(
        self, agent_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> Agent | None: ...

    async def find_default_for_tenant(
        self, tenant_id: uuid.UUID
    ) -> Agent | None: ...

    async def list_for_tenant(self, tenant_id: uuid.UUID) -> list[Agent]: ...

    async def save(self, agent: Agent) -> Agent: ...

    async def update(self, agent: Agent) -> Agent: ...
