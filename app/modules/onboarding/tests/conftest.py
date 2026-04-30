from __future__ import annotations

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-onboarding-tests")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

import uuid
from collections.abc import AsyncGenerator, Iterator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.modules.iam.infrastructure.models import RefreshTokenModel, UserModel  # noqa: F401
from app.modules.onboarding.infrastructure.models import (  # noqa: F401
    OnboardingSessionModel,
)
from app.modules.tenants.infrastructure.models import WorkspaceModel  # noqa: F401
from app.shared.api.deps import get_db_session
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
    return async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture
async def db_session(session_factory) -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def seed_user(session_factory) -> uuid.UUID:
    user_id = uuid.uuid4()
    async with session_factory() as session:
        session.add(
            UserModel(
                id=user_id,
                email="test@zentrik.ai",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Test User",
                email_verified=True,
                is_active=True,
            )
        )
        await session.commit()
    return user_id


@pytest_asyncio.fixture
async def seed_other_user(session_factory) -> uuid.UUID:
    user_id = uuid.uuid4()
    async with session_factory() as session:
        session.add(
            UserModel(
                id=user_id,
                email="other@zentrik.ai",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Other User",
                email_verified=True,
                is_active=True,
            )
        )
        await session.commit()
    return user_id


@pytest_asyncio.fixture
async def seed_workspace(session_factory, seed_user) -> uuid.UUID:
    workspace_id = uuid.uuid4()
    async with session_factory() as session:
        session.add(
            WorkspaceModel(
                id=workspace_id,
                name="Test Workspace",
                slug=f"test-workspace-{workspace_id}",
                owner_user_id=seed_user,
                status="active",
            )
        )
        await session.commit()
    return workspace_id


def _make_token(user_id: uuid.UUID) -> str:
    from datetime import timedelta

    return create_access_token(subject=str(user_id), expires_delta=timedelta(minutes=30))


@pytest.fixture
def auth_headers(seed_user: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(seed_user)}"}


@pytest.fixture
def other_auth_headers(seed_other_user: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(seed_other_user)}"}


@pytest.fixture
def client(session_factory, seed_user, seed_workspace) -> Iterator[TestClient]:
    from app.bootstrap.app_factory import create_app
    from app.modules.onboarding.api.router import get_meta_gateway
    from app.modules.onboarding.tests.fake_meta_gateway import FakeMetaGateway

    app = create_app()
    fake_meta = FakeMetaGateway()

    async def _override_get_db_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db_session] = _override_get_db_session
    app.dependency_overrides[get_meta_gateway] = lambda: fake_meta

    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()
