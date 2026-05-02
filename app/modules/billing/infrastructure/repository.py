from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.billing.domain.entities import (
    PlanTier,
    Subscription,
    SubscriptionStatus,
    UsageMetric,
    UsageRecord,
    get_plan,
)
from app.modules.billing.infrastructure.models import (
    SubscriptionModel,
    UsageRecordModel,
)


# ── Subscription ───────────────────────────────────────────────────────


def _to_subscription(model: SubscriptionModel) -> Subscription:
    return Subscription(
        id=model.id,
        tenant_id=model.tenant_id,
        plan_tier=PlanTier(model.plan_tier),
        status=SubscriptionStatus(model.status),
        stripe_customer_id=model.stripe_customer_id,
        stripe_subscription_id=model.stripe_subscription_id,
        current_period_start=model.current_period_start,
        current_period_end=model.current_period_end,
        cancel_at_period_end=model.cancel_at_period_end,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SqlSubscriptionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_tenant(self, tenant_id: uuid.UUID) -> Subscription | None:
        result = await self._session.execute(
            select(SubscriptionModel).where(
                SubscriptionModel.tenant_id == tenant_id,
            )
        )
        model = result.scalar_one_or_none()
        return _to_subscription(model) if model else None

    async def find_by_stripe_subscription(
        self, stripe_subscription_id: str
    ) -> Subscription | None:
        result = await self._session.execute(
            select(SubscriptionModel).where(
                SubscriptionModel.stripe_subscription_id == stripe_subscription_id,
            )
        )
        model = result.scalar_one_or_none()
        return _to_subscription(model) if model else None

    async def save(self, sub: Subscription) -> Subscription:
        model = SubscriptionModel(
            id=sub.id,
            tenant_id=sub.tenant_id,
            plan_tier=sub.plan_tier.value,
            status=sub.status.value,
            stripe_customer_id=sub.stripe_customer_id,
            stripe_subscription_id=sub.stripe_subscription_id,
            current_period_start=sub.current_period_start,
            current_period_end=sub.current_period_end,
            cancel_at_period_end=sub.cancel_at_period_end,
        )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return _to_subscription(model)

    async def update(self, sub: Subscription) -> Subscription:
        from sqlalchemy import update

        await self._session.execute(
            update(SubscriptionModel)
            .where(SubscriptionModel.id == sub.id)
            .values(
                plan_tier=sub.plan_tier.value,
                status=sub.status.value,
                stripe_customer_id=sub.stripe_customer_id,
                stripe_subscription_id=sub.stripe_subscription_id,
                current_period_start=sub.current_period_start,
                current_period_end=sub.current_period_end,
                cancel_at_period_end=sub.cancel_at_period_end,
            )
        )
        await self._session.flush()
        result = await self._session.execute(
            select(SubscriptionModel).where(SubscriptionModel.id == sub.id)
        )
        return _to_subscription(result.scalar_one())


# ── Usage ──────────────────────────────────────────────────────────────


def _to_usage(model: UsageRecordModel) -> UsageRecord:
    return UsageRecord(
        id=model.id,
        tenant_id=model.tenant_id,
        subscription_id=model.subscription_id,
        period_start=model.period_start,
        period_end=model.period_end,
        metric=UsageMetric(model.metric),
        count=model.count,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class SqlUsageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_current_usage(
        self,
        tenant_id: uuid.UUID,
        subscription_id: uuid.UUID,
        period_start: datetime,
        period_end: datetime,
    ) -> dict[str, int]:
        result = await self._session.execute(
            select(UsageRecordModel).where(
                UsageRecordModel.tenant_id == tenant_id,
                UsageRecordModel.subscription_id == subscription_id,
                UsageRecordModel.period_start == period_start,
            )
        )
        usage: dict[str, int] = {}
        for model in result.scalars().all():
            usage[model.metric] = model.count
        return usage

    async def increment(
        self,
        *,
        tenant_id: uuid.UUID,
        subscription_id: uuid.UUID,
        period_start: datetime,
        period_end: datetime,
        metric: UsageMetric,
        delta: int = 1,
    ) -> UsageRecord:
        # Use upsert: insert or increment atomically.
        record_id = uuid.uuid4()

        stmt = sqlite_insert(UsageRecordModel).values(
            id=record_id,
            tenant_id=tenant_id,
            subscription_id=subscription_id,
            period_start=period_start,
            period_end=period_end,
            metric=metric.value,
            count=delta,
        ).on_conflict_do_update(
            index_elements=["tenant_id", "subscription_id", "period_start", "metric"],
            set_={"count": UsageRecordModel.count + delta},
        )
        await self._session.execute(stmt)
        await self._session.flush()

        # Re-fetch the current value.
        result = await self._session.execute(
            select(UsageRecordModel).where(
                UsageRecordModel.tenant_id == tenant_id,
                UsageRecordModel.subscription_id == subscription_id,
                UsageRecordModel.period_start == period_start,
                UsageRecordModel.metric == metric.value,
            )
        )
        model = result.scalar_one()
        return _to_usage(model)
