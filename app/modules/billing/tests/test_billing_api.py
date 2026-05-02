from __future__ import annotations

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-billing-api")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("TRUSTED_HOSTS", '["localhost","127.0.0.1","testserver"]')

import uuid
from collections.abc import AsyncGenerator, Iterator
from datetime import timedelta

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool
from unittest.mock import AsyncMock, MagicMock

# FK-referenced tables must be importedd so metadata is complete.
from app.modules.admin.infrastructure.models import AdminActionModel, SystemFlagModel  # noqa: F401
from app.modules.agents.infrastructure.models import AgentModel  # noqa: F401
from app.modules.billing.infrastructure.models import SubscriptionModel, UsageRecordModel  # noqa: F401
from app.modules.channels.whatsapp.infrastructure.models import WhatsAppConfigModel, WhatsAppMessageModel  # noqa: F401
from app.modules.iam.infrastructure.models import RefreshTokenModel, UserModel  # noqa: F401
from app.modules.inbox.infrastructure.models import ConversationModel, MessageModel  # noqa: F401
from app.modules.knowledge.infrastructure.models import KnowledgeEntryModel  # noqa: F401
from app.modules.onboarding.infrastructure.models import OnboardingSessionModel  # noqa: F401
from app.modules.tenants.infrastructure.models import WorkspaceModel  # noqa: F401
from app.shared.api.deps import get_db_session, get_redis_blacklist
from app.shared.db.base import Base
from app.shared.kernel.security import create_access_token, hash_password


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
async def session_factory(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )


@pytest_asyncio.fixture
async def seeded_workspace(session_factory) -> dict[str, uuid.UUID]:
    user_id = uuid.uuid4()
    other_id = uuid.uuid4()
    workspace_id = uuid.uuid4()

    async with session_factory() as session:
        session.add(
            UserModel(
                id=user_id,
                email=f"owner-{user_id}@example.com",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Owner",
                email_verified=True,
                is_active=True,
            )
        )
        session.add(
            UserModel(
                id=other_id,
                email=f"other-{other_id}@example.com",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Other",
                email_verified=True,
                is_active=True,
            )
        )
        session.add(
            WorkspaceModel(
                id=workspace_id,
                name="Acme",
                slug=f"acme-{workspace_id.hex[:8]}",
                owner_user_id=user_id,
                status="active",
            )
        )
        await session.commit()

    return {
        "user_id": user_id,
        "other_user_id": other_id,
        "workspace_id": workspace_id,
    }


def _token(user_id: uuid.UUID) -> str:
    return create_access_token(
        subject=str(user_id),
        expires_delta=timedelta(minutes=30),
    )


@pytest.fixture
def auth_headers(seeded_workspace) -> dict[str, str]:
    return {"Authorization": f"Bearer {_token(seeded_workspace['user_id'])}"}


@pytest.fixture
def other_auth_headers(seeded_workspace) -> dict[str, str]:
    return {"Authorization": f"Bearer {_token(seeded_workspace['other_user_id'])}"}


@pytest.fixture
def client(session_factory) -> Iterator[TestClient]:
    from app.bootstrap.app_factory import create_app

    app = create_app()

    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    mock_redis = MagicMock()
    mock_redis.aclose = AsyncMock()
    mock_redis.exists = AsyncMock(return_value=0)
    mock_redis.set = AsyncMock(return_value=True)

    async def _override_redis():
        yield mock_redis

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_redis_blacklist] = _override_redis

    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()


# ── POST /billing/checkout ────────────────────────────────────────────


class TestCheckoutAuth:
    def test_checkout_requires_auth(self, client):
        resp = client.post(
            "/api/v1/billing/checkout",
            json={
                "workspace_id": str(uuid.uuid4()),
                "plan_tier": "starter",
            },
        )
        assert resp.status_code == 401

    def test_checkout_rejects_non_owner(self, client, other_auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.post(
            "/api/v1/billing/checkout",
            json={"workspace_id": ws_id, "plan_tier": "starter"},
            headers=other_auth_headers,
        )
        assert resp.status_code == 403


# ── GET /billing/subscription ─────────────────────────────────────────


class TestGetSubscriptionAuth:
    def test_subscription_requires_auth(self, client):
        resp = client.get(
            f"/api/v1/billing/subscription?workspace_id={uuid.uuid4()}"
        )
        assert resp.status_code == 401

    def test_subscription_rejects_non_owner(self, client, other_auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.get(
            f"/api/v1/billing/subscription?workspace_id={ws_id}",
            headers=other_auth_headers,
        )
        assert resp.status_code == 403

    def test_subscription_owner_succeeds(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.get(
            f"/api/v1/billing/subscription?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()["data"]["subscription"]
        assert data["plan_tier"] == "free"
        assert data["workspace_id"] == ws_id


# ── GET /usage/current ────────────────────────────────────────────────


class TestGetUsageAuth:
    def test_usage_requires_auth(self, client):
        resp = client.get(
            f"/api/v1/usage/current?workspace_id={uuid.uuid4()}"
        )
        assert resp.status_code == 401

    def test_usage_rejects_non_owner(self, client, other_auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.get(
            f"/api/v1/usage/current?workspace_id={ws_id}",
            headers=other_auth_headers,
        )
        assert resp.status_code == 403

    def test_usage_owner_succeeds(self, client, auth_headers, seeded_workspace):
        ws_id = str(seeded_workspace["workspace_id"])
        resp = client.get(
            f"/api/v1/usage/current?workspace_id={ws_id}",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["plan"] == "free"
        assert "metrics" in data
