from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.billing.api.schemas import (
    CheckoutRequest,
    CheckoutResponse,
    SubscriptionResponse,
    UsageSummaryResponse,
)
from app.modules.billing.application.services.subscription_service import (
    SubscriptionService,
)
from app.modules.billing.application.services.usage_service import UsageService
from app.modules.billing.domain.entities import PlanTier
from app.shared.api.deps import get_current_user_id, get_db_session
from app.shared.api.responses import success_response
from app.shared.clients.stripe import create_checkout_session
from app.shared.kernel.config import settings
from app.shared.kernel.exceptions import ForbiddenException, ValidationException
from app.shared.kernel.logging import get_logger

router = APIRouter()
billing_router = APIRouter(prefix="/billing", tags=["Billing"])
usage_router = APIRouter(prefix="/usage", tags=["Usage"])

logger = get_logger(__name__)


# ── Billing endpoints ──────────────────────────────────────────────────


@billing_router.post("/checkout")
async def create_checkout(
    body: CheckoutRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    """Start a Stripe Checkout session to subscribe to a paid plan."""
    svc = SubscriptionService(db)

    sub = await svc.get_subscription(body.workspace_id, actor_user_id=user_id)
    if sub.is_active() and sub.plan_tier == PlanTier(body.plan_tier):
        raise ValidationException("Already subscribed to this plan")

    if body.plan_tier == "free":
        sub = await svc.change_plan(
            tenant_id=body.workspace_id, plan_tier=PlanTier.FREE, actor_user_id=user_id
        )
        return success_response(
            message="Downgraded to free plan",
            data={"subscription": SubscriptionResponse.model_validate(sub).model_dump(mode="json")},
        )

    # Create Stripe checkout session.
    from app.modules.billing.domain.entities import get_plan

    plan = get_plan(PlanTier(body.plan_tier))
    if plan.stripe_price_id is None and settings.stripe_secret_key:
        raise ValidationException(
            "Stripe price ID not configured for this plan tier"
        )

    checkout = await create_checkout_session(
        customer_email="",  # Will be filled by Stripe Checkout UI
        price_id=plan.stripe_price_id or body.plan_tier,
        success_url=body.success_url,
        cancel_url=body.cancel_url,
        tenant_id=str(body.workspace_id),
    )

    if checkout is None:
        # No Stripe configured — allow in dev mode.
        sub = await svc.change_plan(
            tenant_id=body.workspace_id, plan_tier=PlanTier(body.plan_tier), actor_user_id=user_id
        )
        return success_response(
            message=f"Subscribed to {body.plan_tier} plan (dev mode)",
            data={"subscription": SubscriptionResponse.model_validate(sub).model_dump(mode="json")},
        )

    return success_response(
        message="Checkout session created",
        data={"checkout_url": checkout["url"]},
    )


@billing_router.post("/webhook")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db_session)):
    """Handle Stripe webhook events."""
    payload = await request.body()
    signature = request.headers.get("stripe-signature", "")

    from app.shared.clients.stripe import parse_webhook_event

    event = parse_webhook_event(payload, signature)
    if event is None:
        raise ForbiddenException("Invalid webhook signature")

    svc = SubscriptionService(db)
    sub = await svc.handle_stripe_webhook(event)

    return success_response(
        message="Webhook processed",
        data={
            "subscription": SubscriptionResponse.model_validate(sub).model_dump(mode="json")
        } if sub else None,
    )


@billing_router.get("/subscription")
async def get_subscription(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    """Get the current subscription for a workspace."""
    svc = SubscriptionService(db)
    sub = await svc.get_or_create_default(workspace_id, actor_user_id=user_id)
    return success_response(
        message="Subscription retrieved",
        data={"subscription": SubscriptionResponse.model_validate(sub).model_dump(mode="json")},
    )


# ── Usage endpoints ────────────────────────────────────────────────────


@usage_router.get("/current")
async def get_current_usage(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    """Get current billing period usage summary."""
    sub_svc = SubscriptionService(db)
    sub = await sub_svc.get_or_create_default(workspace_id, actor_user_id=user_id)

    usage_svc = UsageService(db)
    summary = await usage_svc.usage_summary(
        tenant_id=workspace_id, actor_user_id=user_id, subscription=sub
    )
    return success_response(
        message="Usage retrieved",
        data=summary,
    )
