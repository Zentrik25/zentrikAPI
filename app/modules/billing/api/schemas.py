from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.billing.domain.entities import SubscriptionStatus


class CheckoutRequest(BaseModel):
    workspace_id: uuid.UUID
    plan_tier: str = Field(..., examples=["starter", "pro", "business"])
    success_url: str = Field(default="http://localhost:3000/billing/success")
    cancel_url: str = Field(default="http://localhost:3000/billing/cancel")


class CheckoutResponse(BaseModel):
    checkout_url: str | None = None
    message: str


class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID = Field(..., validation_alias="tenant_id")
    plan_tier: str
    status: SubscriptionStatus
    stripe_customer_id: str | None = None
    stripe_subscription_id: str | None = None
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    cancel_at_period_end: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class UsageMetricResponse(BaseModel):
    used: int
    limit: int | None
    remaining: int | None
    pct_used: float


class UsageSummaryResponse(BaseModel):
    plan: str
    status: str
    period_start: str | None = None
    period_end: str | None = None
    metrics: dict[str, UsageMetricResponse]
