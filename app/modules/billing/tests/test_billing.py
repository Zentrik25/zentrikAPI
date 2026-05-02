from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio

from app.modules.billing.domain.workspace_lookup import WorkspaceSummary


class _StubWorkspaceLookup:
    """Always grants ownership — lets service unit tests focus on business logic."""

    def __init__(self, owner_user_id: uuid.UUID) -> None:
        self._owner = owner_user_id

    async def find(self, workspace_id: uuid.UUID) -> WorkspaceSummary:
        return WorkspaceSummary(
            id=workspace_id, owner_user_id=self._owner, is_archived=False
        )


_OWNER_ID = uuid.uuid4()
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.modules.billing.application.services.subscription_service import (
    SubscriptionService,
    _current_period_bounds,
    _map_stripe_status,
)
from app.modules.billing.application.services.usage_service import UsageService
from app.modules.billing.domain.entities import (
    Plan,
    PlanTier,
    Subscription,
    SubscriptionStatus,
    UsageMetric,
    UsageRecord,
    get_all_plans,
    get_plan,
)
from app.modules.billing.infrastructure.models import (
    SubscriptionModel,
    UsageRecordModel,
)
from app.modules.billing.infrastructure.repository import (
    SqlSubscriptionRepository,
    SqlUsageRepository,
    _to_subscription,
    _to_usage,
)
from app.shared.db.base import Base

# Ensure all FK-referenced tables exist.
from app.modules.agents.infrastructure.models import AgentModel  # noqa: F401
from app.modules.iam.infrastructure.models import RefreshTokenModel, UserModel  # noqa: F401
from app.modules.inbox.infrastructure.models import ConversationModel, MessageModel  # noqa: F401
from app.modules.knowledge.infrastructure.models import KnowledgeEntryModel  # noqa: F401
from app.modules.onboarding.infrastructure.models import OnboardingSessionModel  # noqa: F401
from app.modules.tenants.infrastructure.models import WorkspaceModel  # noqa: F401
from app.modules.channels.whatsapp.infrastructure.models import (  # noqa: F401
    WhatsAppConfigModel,
    WhatsAppMessageModel,
)
from app.modules.admin.infrastructure.models import AdminActionModel, SystemFlagModel  # noqa: F401


@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def session(engine) -> AsyncSession:
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        yield s


# ── Plan tests ────────────────────────────────────────────────────────


class TestPlans:
    def test_get_all_plans(self):
        plans = get_all_plans()
        assert len(plans) == 4
        tiers = {p.tier for p in plans}
        assert PlanTier.FREE in tiers
        assert PlanTier.BUSINESS in tiers

    def test_free_plan_limits(self):
        plan = get_plan(PlanTier.FREE)
        assert plan.limit_for(UsageMetric.INBOUND_MESSAGES) == 100
        assert plan.limit_for(UsageMetric.AI_REPLIES) == 100
        assert plan.price_monthly_usd == 0

    def test_business_unlimited(self):
        plan = get_plan(PlanTier.BUSINESS)
        assert plan.is_unlimited(UsageMetric.CONVERSATIONS)
        assert plan.is_unlimited(UsageMetric.TOKENS_USED)

    def test_starter_limits(self):
        plan = get_plan(PlanTier.STARTER)
        assert plan.price_monthly_usd == 29
        assert plan.limit_for(UsageMetric.INBOUND_MESSAGES) == 1000

    def test_is_unlimited(self):
        plan = get_plan(PlanTier.PRO)
        assert not plan.is_unlimited(UsageMetric.INBOUND_MESSAGES)


# ── Entity tests ──────────────────────────────────────────────────────


class TestSubscriptionEntity:
    def test_is_active(self):
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            plan_tier=PlanTier.FREE,
            status=SubscriptionStatus.FREE,
        )
        assert sub.is_active() is True

    def test_is_not_active_when_past_due(self):
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            plan_tier=PlanTier.PRO,
            status=SubscriptionStatus.PAST_DUE,
        )
        assert sub.is_active() is False

    def test_plan_property(self):
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            plan_tier=PlanTier.STARTER,
            status=SubscriptionStatus.ACTIVE,
        )
        assert sub.plan.tier == PlanTier.STARTER


class TestUsageRecordEntity:
    def test_construction(self):
        now = datetime.now(timezone.utc)
        record = UsageRecord(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            subscription_id=uuid.uuid4(),
            period_start=now,
            period_end=now,
            metric=UsageMetric.AI_REPLIES,
            count=5,
        )
        assert record.metric == UsageMetric.AI_REPLIES
        assert record.count == 5


# ── Repository tests ──────────────────────────────────────────────────


class TestSubscriptionRepository:
    @pytest.mark.asyncio
    async def test_save_and_find(self, session):
        repo = SqlSubscriptionRepository(session)
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            plan_tier=PlanTier.STARTER,
            status=SubscriptionStatus.ACTIVE,
            stripe_customer_id="cus_123",
            stripe_subscription_id="sub_456",
        )
        saved = await repo.save(sub)
        assert saved.stripe_customer_id == "cus_123"

        found = await repo.find_by_tenant(sub.tenant_id)
        assert found is not None
        assert found.id == sub.id

    @pytest.mark.asyncio
    async def test_find_by_stripe_subscription(self, session):
        repo = SqlSubscriptionRepository(session)
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            plan_tier=PlanTier.PRO,
            status=SubscriptionStatus.ACTIVE,
            stripe_subscription_id="sub_xyz",
        )
        await repo.save(sub)
        found = await repo.find_by_stripe_subscription("sub_xyz")
        assert found is not None

    @pytest.mark.asyncio
    async def test_find_not_found(self, session):
        repo = SqlSubscriptionRepository(session)
        result = await repo.find_by_tenant(uuid.uuid4())
        assert result is None

    @pytest.mark.asyncio
    async def test_update(self, session):
        repo = SqlSubscriptionRepository(session)
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            plan_tier=PlanTier.FREE,
            status=SubscriptionStatus.FREE,
        )
        saved = await repo.save(sub)
        saved.plan_tier = PlanTier.PRO
        saved.status = SubscriptionStatus.ACTIVE
        updated = await repo.update(saved)
        assert updated.plan_tier == PlanTier.PRO
        assert updated.status == SubscriptionStatus.ACTIVE


class TestUsageRepository:
    @pytest.mark.asyncio
    async def test_increment_and_get(self, session):
        repo = SqlUsageRepository(session)
        tenant_id = uuid.uuid4()
        sub_id = uuid.uuid4()
        period_start = datetime(2026, 5, 1, tzinfo=timezone.utc)
        period_end = datetime(2026, 6, 1, tzinfo=timezone.utc)

        r1 = await repo.increment(
            tenant_id=tenant_id,
            subscription_id=sub_id,
            period_start=period_start,
            period_end=period_end,
            metric=UsageMetric.AI_REPLIES,
            delta=1,
        )
        assert r1.count == 1

        r2 = await repo.increment(
            tenant_id=tenant_id,
            subscription_id=sub_id,
            period_start=period_start,
            period_end=period_end,
            metric=UsageMetric.AI_REPLIES,
            delta=2,
        )
        assert r2.count == 3  # 1 + 2

        usage = await repo.get_current_usage(
            tenant_id=tenant_id,
            subscription_id=sub_id,
            period_start=period_start,
            period_end=period_end,
        )
        assert usage["ai_replies"] == 3

    @pytest.mark.asyncio
    async def test_multiple_metrics(self, session):
        repo = SqlUsageRepository(session)
        tenant_id = uuid.uuid4()
        sub_id = uuid.uuid4()
        ps = datetime(2026, 5, 1, tzinfo=timezone.utc)
        pe = datetime(2026, 6, 1, tzinfo=timezone.utc)

        await repo.increment(tenant_id=tenant_id, subscription_id=sub_id, period_start=ps, period_end=pe, metric=UsageMetric.INBOUND_MESSAGES, delta=5)
        await repo.increment(tenant_id=tenant_id, subscription_id=sub_id, period_start=ps, period_end=pe, metric=UsageMetric.AI_REPLIES, delta=3)

        usage = await repo.get_current_usage(tenant_id=tenant_id, subscription_id=sub_id, period_start=ps, period_end=pe)
        assert usage["inbound_messages"] == 5
        assert usage["ai_replies"] == 3


# ── SubscriptionService tests ─────────────────────────────────────────


class TestSubscriptionService:
    @pytest.mark.asyncio
    async def test_get_or_create_default(self, session):
        svc = SubscriptionService(session, workspaces=_StubWorkspaceLookup(_OWNER_ID))
        tenant_id = uuid.uuid4()
        sub = await svc.get_or_create_default(tenant_id, actor_user_id=_OWNER_ID)
        assert sub.plan_tier == PlanTier.FREE
        assert sub.status == SubscriptionStatus.FREE

    @pytest.mark.asyncio
    async def test_idempotent_default(self, session):
        svc = SubscriptionService(session, workspaces=_StubWorkspaceLookup(_OWNER_ID))
        tenant_id = uuid.uuid4()
        s1 = await svc.get_or_create_default(tenant_id, actor_user_id=_OWNER_ID)
        s2 = await svc.get_or_create_default(tenant_id, actor_user_id=_OWNER_ID)
        assert s1.id == s2.id

    @pytest.mark.asyncio
    async def test_change_plan_free_to_free(self, session):
        svc = SubscriptionService(session, workspaces=_StubWorkspaceLookup(_OWNER_ID))
        tenant_id = uuid.uuid4()
        await svc.get_or_create_default(tenant_id, actor_user_id=_OWNER_ID)
        updated = await svc.change_plan(
            tenant_id=tenant_id, plan_tier=PlanTier.FREE, actor_user_id=_OWNER_ID
        )
        assert updated.plan_tier == PlanTier.FREE

    @pytest.mark.asyncio
    async def test_handle_stripe_webhook_checkout_completed(self, session):
        svc = SubscriptionService(session, workspaces=_StubWorkspaceLookup(_OWNER_ID))
        tenant_id = uuid.uuid4()
        sub = await svc.get_or_create_default(tenant_id, actor_user_id=_OWNER_ID)

        event = {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test_123",
                    "customer": "cus_abc",
                    "subscription": "sub_xyz",
                    "metadata": {"tenant_id": str(tenant_id)},
                }
            },
        }
        result = await svc.handle_stripe_webhook(event)
        assert result is not None
        assert result.stripe_subscription_id == "sub_xyz"
        assert result.stripe_customer_id == "cus_abc"

    @pytest.mark.asyncio
    async def test_handle_stripe_webhook_subscription_deleted(self, session):
        svc = SubscriptionService(session, workspaces=_StubWorkspaceLookup(_OWNER_ID))
        tenant_id = uuid.uuid4()
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            plan_tier=PlanTier.PRO,
            status=SubscriptionStatus.ACTIVE,
            stripe_subscription_id="sub_xyz",
        )
        await SqlSubscriptionRepository(session).save(sub)

        event = {
            "type": "customer.subscription.deleted",
            "data": {"object": {"id": "sub_xyz", "customer": "cus_abc"}},
        }
        result = await svc.handle_stripe_webhook(event)
        assert result is not None
        assert result.status == SubscriptionStatus.FREE
        assert result.plan_tier == PlanTier.FREE

    @pytest.mark.asyncio
    async def test_handle_stripe_payment_failed(self, session):
        svc = SubscriptionService(session, workspaces=_StubWorkspaceLookup(_OWNER_ID))
        tenant_id = uuid.uuid4()
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            plan_tier=PlanTier.PRO,
            status=SubscriptionStatus.ACTIVE,
            stripe_subscription_id="sub_fail",
        )
        await SqlSubscriptionRepository(session).save(sub)

        event = {
            "type": "invoice.payment_failed",
            "data": {"object": {"id": "sub_fail"}},
        }
        result = await svc.handle_stripe_webhook(event)
        assert result.status == SubscriptionStatus.PAST_DUE


# ── UsageService tests ────────────────────────────────────────────────


class TestUsageService:
    @pytest.mark.asyncio
    async def test_record_event(self, session):
        svc = UsageService(session)
        tenant_id = uuid.uuid4()
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            plan_tier=PlanTier.FREE,
            status=SubscriptionStatus.FREE,
        )
        record = await svc.record_event(
            tenant_id=tenant_id,
            subscription=sub,
            metric=UsageMetric.AI_REPLIES,
        )
        assert record.count == 1

    @pytest.mark.asyncio
    async def test_check_limit_allowed(self, session):
        svc = UsageService(session)
        tenant_id = uuid.uuid4()
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            plan_tier=PlanTier.PRO,
            status=SubscriptionStatus.ACTIVE,
        )
        # Should be allowed (0 < 10000).
        allowed = await svc.check_limit(
            tenant_id=tenant_id, subscription=sub, metric=UsageMetric.AI_REPLIES
        )
        assert allowed is True

    @pytest.mark.asyncio
    async def test_check_limit_unlimited(self, session):
        svc = UsageService(session)
        tenant_id = uuid.uuid4()
        sub = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            plan_tier=PlanTier.BUSINESS,
            status=SubscriptionStatus.ACTIVE,
        )
        # Business has unlimited conversations.
        allowed = await svc.check_limit(
            tenant_id=tenant_id, subscription=sub, metric=UsageMetric.CONVERSATIONS
        )
        assert allowed is True

    @pytest.mark.asyncio
    async def test_usage_summary(self, session):
        svc = UsageService(session, workspaces=_StubWorkspaceLookup(_OWNER_ID))
        tenant_id = uuid.uuid4()
        # Seed subscription first.
        sub_svc = SubscriptionService(session, workspaces=_StubWorkspaceLookup(_OWNER_ID))
        sub = await sub_svc.get_or_create_default(tenant_id, actor_user_id=_OWNER_ID)

        await svc.record_event(
            tenant_id=tenant_id, subscription=sub, metric=UsageMetric.INBOUND_MESSAGES, delta=25
        )
        await svc.record_event(
            tenant_id=tenant_id, subscription=sub, metric=UsageMetric.AI_REPLIES, delta=10
        )

        summary = await svc.usage_summary(
            tenant_id=tenant_id, actor_user_id=_OWNER_ID, subscription=sub
        )
        assert summary["plan"] == "free"
        assert summary["metrics"]["inbound_messages"]["used"] == 25
        assert summary["metrics"]["inbound_messages"]["limit"] == 100
        assert summary["metrics"]["ai_replies"]["used"] == 10


# ── Stripe status mapping ─────────────────────────────────────────────


class TestStripeStatusMapping:
    def test_active(self):
        assert _map_stripe_status("active") == SubscriptionStatus.ACTIVE

    def test_past_due(self):
        assert _map_stripe_status("past_due") == SubscriptionStatus.PAST_DUE

    def test_canceled(self):
        assert _map_stripe_status("canceled") == SubscriptionStatus.CANCELED

    def test_trialing(self):
        assert _map_stripe_status("trialing") == SubscriptionStatus.TRIALING

    def test_unknown_defaults_to_incomplete(self):
        assert _map_stripe_status("bogus") == SubscriptionStatus.INCOMPLETE


# ── Period bounds ─────────────────────────────────────────────────────


class TestPeriodBounds:
    def test_returns_tuple(self):
        start, end = _current_period_bounds()
        assert start < end
        assert start.day == 1
        assert start.hour == 0

    def test_month_boundary(self):
        start, end = _current_period_bounds()
        assert start.month == datetime.now(timezone.utc).month
        # End should be first day of next month.
        if start.month == 12:
            assert end.month == 1
        else:
            assert end.month == start.month + 1


# ── ORM mapping tests ─────────────────────────────────────────────────


class TestORMMapping:
    def test_to_subscription(self):
        model = SubscriptionModel(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            plan_tier="pro",
            status="active",
            stripe_customer_id="cus_test",
        )
        sub = _to_subscription(model)
        assert sub.plan_tier == PlanTier.PRO
        assert sub.status == SubscriptionStatus.ACTIVE
        assert sub.stripe_customer_id == "cus_test"

    def test_to_usage(self):
        now = datetime.now(timezone.utc)
        model = UsageRecordModel(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            subscription_id=uuid.uuid4(),
            period_start=now,
            period_end=now,
            metric="ai_replies",
            count=42,
        )
        record = _to_usage(model)
        assert record.metric == UsageMetric.AI_REPLIES
        assert record.count == 42
