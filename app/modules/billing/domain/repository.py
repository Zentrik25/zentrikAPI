from __future__ import annotations

import uuid
from datetime import datetime
from typing import Protocol

from app.modules.billing.domain.entities import (
    Subscription,
    SubscriptionStatus,
    UsageMetric,
    UsageRecord,
)


class SubscriptionRepository(Protocol):
    async def find_by_tenant(self, tenant_id: uuid.UUID) -> Subscription | None: ...

    async def find_by_stripe_subscription(
        self, stripe_subscription_id: str
    ) -> Subscription | None: ...

    async def save(self, subscription: Subscription) -> Subscription: ...

    async def update(self, subscription: Subscription) -> Subscription: ...


class UsageRepository(Protocol):
    async def get_current_usage(
        self,
        tenant_id: uuid.UUID,
        subscription_id: uuid.UUID,
        period_start: datetime,
        period_end: datetime,
    ) -> dict[str, int]: ...

    async def increment(
        self,
        *,
        tenant_id: uuid.UUID,
        subscription_id: uuid.UUID,
        period_start: datetime,
        period_end: datetime,
        metric: UsageMetric,
        delta: int = 1,
    ) -> UsageRecord: ...
