from __future__ import annotations

import uuid
from typing import Protocol

from app.modules.customers.domain.entities import ConversationSummary, CustomerProfile


class CustomerProfileRepository(Protocol):
    async def find_by_phone(
        self, tenant_id: uuid.UUID, phone: str
    ) -> CustomerProfile | None: ...

    async def find_by_id(
        self, customer_id: uuid.UUID
    ) -> CustomerProfile | None: ...

    async def upsert(self, profile: CustomerProfile) -> CustomerProfile: ...

    async def list_for_tenant(
        self, tenant_id: uuid.UUID, *, limit: int = 50, offset: int = 0
    ) -> list[CustomerProfile]: ...


class ConversationSummaryRepository(Protocol):
    async def save(self, summary: ConversationSummary) -> ConversationSummary: ...

    async def list_for_customer(
        self,
        customer_id: uuid.UUID,
        *,
        limit: int = 10,
        offset: int = 0,
    ) -> list[ConversationSummary]: ...
