from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.billing.domain.entities import (
    Subscription,
    UsageMetric,
    UsageRecord,
    get_plan,
)
from app.modules.billing.domain.workspace_lookup import WorkspaceLookup
from app.modules.billing.infrastructure.repository import SqlUsageRepository
from app.modules.billing.infrastructure.workspace_lookup import SqlWorkspaceLookup
from app.shared.kernel.exceptions import ForbiddenException, NotFoundException, ValidationException


def _current_period_bounds() -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if now.month == 12:
        end = now.replace(year=now.year + 1, month=1, day=1)
    else:
        end = now.replace(month=now.month + 1, day=1)
    return start, end


class UsageService:
    """Tracks and enforces plan usage limits."""

    GRACE_FACTOR = 1.1  # 10% overage grace before hard block.

    def __init__(
        self,
        session: AsyncSession,
        workspaces: WorkspaceLookup | None = None,
    ) -> None:
        self._repo = SqlUsageRepository(session)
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
            raise ForbiddenException("Only the workspace owner can view usage")

    async def get_current_usage(
        self,
        *,
        tenant_id: uuid.UUID,
        subscription: Subscription,
    ) -> dict[str, int]:
        period_start, period_end = _current_period_bounds()
        return await self._repo.get_current_usage(
            tenant_id=tenant_id,
            subscription_id=subscription.id,
            period_start=period_start,
            period_end=period_end,
        )

    async def record_event(
        self,
        *,
        tenant_id: uuid.UUID,
        subscription: Subscription,
        metric: UsageMetric,
        delta: int = 1,
    ) -> UsageRecord:
        period_start, period_end = _current_period_bounds()
        return await self._repo.increment(
            tenant_id=tenant_id,
            subscription_id=subscription.id,
            period_start=period_start,
            period_end=period_end,
            metric=metric,
            delta=delta,
        )

    async def check_limit(
        self,
        *,
        tenant_id: uuid.UUID,
        subscription: Subscription,
        metric: UsageMetric,
    ) -> bool:
        """Return True if the action is allowed under the current plan limit.

        Raises ValidationException if the limit is exceeded (including grace).
        """
        plan = get_plan(subscription.plan_tier)
        limit = plan.limit_for(metric)
        if limit is None:
            return True  # Unlimited.

        current = await self.get_current_usage(
            tenant_id=tenant_id, subscription=subscription
        )
        count = current.get(metric.value, 0)

        # Hard block at 110% of limit.
        hard_limit = int(limit * self.GRACE_FACTOR)
        if count >= hard_limit:
            raise ValidationException(
                f"Usage limit reached for {metric.value}: {count}/{limit}"
            )

        return True

    async def usage_summary(
        self,
        *,
        tenant_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        subscription: Subscription,
    ) -> dict:
        """Return a summary of current usage vs plan limits."""
        await self._authorize_owner(workspace_id=tenant_id, actor_user_id=actor_user_id)
        plan = get_plan(subscription.plan_tier)
        current = await self.get_current_usage(
            tenant_id=tenant_id, subscription=subscription
        )

        metrics = {}
        for metric in UsageMetric:
            limit = plan.limit_for(metric)
            used = current.get(metric.value, 0)
            metrics[metric.value] = {
                "used": used,
                "limit": limit,
                "remaining": None if limit is None else max(0, limit - used),
                "pct_used": 0 if limit is None or limit == 0 else round(used / limit * 100, 1),
            }

        return {
            "plan": subscription.plan_tier.value,
            "status": subscription.status.value,
            "period_start": subscription.current_period_start.isoformat()
            if subscription.current_period_start else None,
            "period_end": subscription.current_period_end.isoformat()
            if subscription.current_period_end else None,
            "metrics": metrics,
        }
