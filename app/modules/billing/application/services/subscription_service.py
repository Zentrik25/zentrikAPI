from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.billing.domain.entities import (
    PlanTier,
    Subscription,
    SubscriptionStatus,
    get_plan,
)
from app.modules.billing.domain.workspace_lookup import WorkspaceLookup
from app.modules.billing.infrastructure.repository import SqlSubscriptionRepository
from app.modules.billing.infrastructure.workspace_lookup import SqlWorkspaceLookup
from app.shared.kernel.exceptions import (
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.shared.kernel.logging import get_logger

logger = get_logger(__name__)


def _current_period_bounds() -> tuple[datetime, datetime]:
    """Return the start and end of the current calendar month (UTC)."""
    now = datetime.now(timezone.utc)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    # Next month.
    if now.month == 12:
        end = now.replace(year=now.year + 1, month=1, day=1)
    else:
        end = now.replace(month=now.month + 1, day=1)
    return start, end


class SubscriptionService:
    """Manages workspace subscriptions and plan lifecycles."""

    def __init__(
        self,
        session: AsyncSession,
        workspaces: WorkspaceLookup | None = None,
    ) -> None:
        self._repo = SqlSubscriptionRepository(session)
        self._workspaces: WorkspaceLookup = (
            workspaces if workspaces is not None else SqlWorkspaceLookup(session)
        )

    async def _authorize_owner(
        self, *, workspace_id: uuid.UUID, actor_user_id: uuid.UUID
    ) -> None:
        workspace = await self._workspaces.find(workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")
        if workspace.owner_user_id != actor_user_id:
            raise ForbiddenException("Only the workspace owner can manage billing")

    async def get_or_create_default(
        self,
        tenant_id: uuid.UUID,
        actor_user_id: uuid.UUID,
    ) -> Subscription:
        await self._authorize_owner(workspace_id=tenant_id, actor_user_id=actor_user_id)
        existing = await self._repo.find_by_tenant(tenant_id)
        if existing is not None:
            return existing

        period_start, period_end = _current_period_bounds()
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            plan_tier=PlanTier.FREE,
            status=SubscriptionStatus.FREE,
            current_period_start=period_start,
            current_period_end=period_end,
        )
        return await self._repo.save(sub)

    async def get_subscription(
        self,
        tenant_id: uuid.UUID,
        actor_user_id: uuid.UUID,
    ) -> Subscription:
        await self._authorize_owner(workspace_id=tenant_id, actor_user_id=actor_user_id)
        sub = await self._repo.find_by_tenant(tenant_id)
        if sub is None:
            raise NotFoundException("No subscription found for this workspace")
        return sub

    async def change_plan(
        self,
        *,
        tenant_id: uuid.UUID,
        plan_tier: PlanTier,
        actor_user_id: uuid.UUID,
    ) -> Subscription:
        await self._authorize_owner(workspace_id=tenant_id, actor_user_id=actor_user_id)
        sub = await self._repo.find_by_tenant(tenant_id)
        if sub is None:
            raise NotFoundException("No subscription found for this workspace")
        plan = get_plan(plan_tier)

        # Downgrade to free is always allowed.
        if plan_tier == PlanTier.FREE:
            sub.plan_tier = PlanTier.FREE
            sub.status = SubscriptionStatus.FREE
            sub.stripe_subscription_id = None
            return await self._repo.update(sub)

        # Paid plans require Stripe subscription in live mode.
        if sub.status == SubscriptionStatus.FREE and sub.stripe_subscription_id is None:
            raise ValidationException(
                "Cannot upgrade to a paid plan without an active Stripe subscription. "
                "Use the checkout endpoint first."
            )

        sub.plan_tier = plan_tier
        return await self._repo.update(sub)

    async def handle_stripe_webhook(self, event: dict) -> Subscription | None:
        """Process a verified Stripe webhook event."""
        event_type = event.get("type", "")
        obj = event.get("data", {}).get("object", {})
        stripe_customer_id = obj.get("customer", "")

        # For checkout.session.completed, the object is a session; the
        # actual subscription ID is inside obj["subscription"].
        lookup_id = obj.get("id", "")
        if event_type == "checkout.session.completed":
            lookup_id = obj.get("subscription", "")

        # Find subscription by Stripe subscription ID.
        sub = await self._repo.find_by_stripe_subscription(lookup_id) if lookup_id else None
        if sub is None:
            # Try to locate by tenant metadata (set during checkout creation).
            tenant_id_str = obj.get("metadata", {}).get("tenant_id")
            if tenant_id_str:
                sub = await self._repo.find_by_tenant(uuid.UUID(tenant_id_str))

        if sub is None:
            logger.warning(
                "billing_webhook_unknown_subscription",
                stripe_sub_id=lookup_id,
                event_type=event_type,
            )
            return None

        match event_type:
            case "checkout.session.completed":
                sub.status = SubscriptionStatus.ACTIVE
                sub.stripe_subscription_id = obj.get("subscription") or lookup_id
                sub.stripe_customer_id = stripe_customer_id
                period_start, period_end = _current_period_bounds()
                sub.current_period_start = period_start
                sub.current_period_end = period_end

            case "customer.subscription.updated":
                stripe_status = obj.get("status", "")
                sub.status = _map_stripe_status(stripe_status)
                sub.stripe_customer_id = stripe_customer_id
                sub.cancel_at_period_end = obj.get("cancel_at_period_end", False)

            case "customer.subscription.deleted":
                sub.status = SubscriptionStatus.FREE
                sub.plan_tier = PlanTier.FREE
                sub.stripe_subscription_id = None
                sub.cancel_at_period_end = False

            case "invoice.payment_succeeded":
                sub.status = SubscriptionStatus.ACTIVE
                period_start, period_end = _current_period_bounds()
                sub.current_period_start = period_start
                sub.current_period_end = period_end

            case "invoice.payment_failed":
                sub.status = SubscriptionStatus.PAST_DUE

            case _:
                logger.info("billing_webhook_unhandled_event", type=event_type)
                return sub

        return await self._repo.update(sub)


def _map_stripe_status(stripe_status: str) -> SubscriptionStatus:
    mapping = {
        "active": SubscriptionStatus.ACTIVE,
        "past_due": SubscriptionStatus.PAST_DUE,
        "canceled": SubscriptionStatus.CANCELED,
        "incomplete": SubscriptionStatus.INCOMPLETE,
        "trialing": SubscriptionStatus.TRIALING,
    }
    return mapping.get(stripe_status, SubscriptionStatus.INCOMPLETE)
