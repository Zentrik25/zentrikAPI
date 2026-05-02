from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELED = "canceled"
    INCOMPLETE = "incomplete"
    TRIALING = "trialing"
    FREE = "free"  # Internal free tier (no Stripe subscription)


class PlanTier(StrEnum):
    FREE = "free"
    STARTER = "starter"
    PRO = "pro"
    BUSINESS = "business"


class UsageMetric(StrEnum):
    INBOUND_MESSAGES = "inbound_messages"
    OUTBOUND_MESSAGES = "outbound_messages"
    AI_REPLIES = "ai_replies"
    CONVERSATIONS = "conversations"
    TOKENS_USED = "tokens_used"


# ── Plan definitions ───────────────────────────────────────────────────


@dataclass(frozen=True)
class Plan:
    tier: PlanTier
    name: str
    price_monthly_usd: int
    limits: dict[str, int | None]  # None = unlimited
    stripe_price_id: str | None = None  # Set in live mode

    def limit_for(self, metric: UsageMetric) -> int | None:
        return self.limits.get(metric.value)

    def is_unlimited(self, metric: UsageMetric) -> bool:
        return self.limit_for(metric) is None


_PLANS: dict[PlanTier, Plan] = {
    PlanTier.FREE: Plan(
        tier=PlanTier.FREE,
        name="Free",
        price_monthly_usd=0,
        limits={
            "inbound_messages": 100,
            "outbound_messages": 100,
            "ai_replies": 100,
            "conversations": 10,
            "tokens_used": 100_000,
        },
    ),
    PlanTier.STARTER: Plan(
        tier=PlanTier.STARTER,
        name="Starter",
        price_monthly_usd=29,
        limits={
            "inbound_messages": 1_000,
            "outbound_messages": 1_000,
            "ai_replies": 1_000,
            "conversations": 100,
            "tokens_used": 1_000_000,
        },
    ),
    PlanTier.PRO: Plan(
        tier=PlanTier.PRO,
        name="Pro",
        price_monthly_usd=99,
        limits={
            "inbound_messages": 10_000,
            "outbound_messages": 10_000,
            "ai_replies": 10_000,
            "conversations": 500,
            "tokens_used": 10_000_000,
        },
    ),
    PlanTier.BUSINESS: Plan(
        tier=PlanTier.BUSINESS,
        name="Business",
        price_monthly_usd=299,
        limits={
            "inbound_messages": 50_000,
            "outbound_messages": 50_000,
            "ai_replies": 50_000,
            "conversations": None,  # unlimited
            "tokens_used": None,    # unlimited
        },
    ),
}


def get_plan(tier: PlanTier | str) -> Plan:
    if isinstance(tier, str):
        tier = PlanTier(tier)
    plan = _PLANS.get(tier)
    if plan is None:
        raise ValueError(f"Unknown plan tier: {tier}")
    return plan


def get_all_plans() -> list[Plan]:
    return list(_PLANS.values())


# ── Domain entities ────────────────────────────────────────────────────


@dataclass
class Subscription:
    id: uuid.UUID
    tenant_id: uuid.UUID
    plan_tier: PlanTier
    status: SubscriptionStatus
    stripe_customer_id: str | None = None
    stripe_subscription_id: str | None = None
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    cancel_at_period_end: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def plan(self) -> Plan:
        return get_plan(self.plan_tier)

    def is_active(self) -> bool:
        return self.status in (
            SubscriptionStatus.ACTIVE,
            SubscriptionStatus.TRIALING,
            SubscriptionStatus.FREE,
        )

    def is_overdue(self) -> bool:
        return self.status == SubscriptionStatus.PAST_DUE


@dataclass
class UsageRecord:
    id: uuid.UUID
    tenant_id: uuid.UUID
    subscription_id: uuid.UUID
    period_start: datetime
    period_end: datetime
    metric: UsageMetric
    count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None
