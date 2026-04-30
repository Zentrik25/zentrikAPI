from __future__ import annotations

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-tenants-tests")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

import uuid
from collections.abc import AsyncGenerator, Iterator
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

# Import every module's ORM models BEFORE Base.metadata.create_all so the
# metadata knows about every table (workspaces FKs users.id).
from app.modules.iam.infrastructure.models import (  # noqa: F401
    RefreshTokenModel,
    UserModel,
)
from app.modules.tenants.infrastructure.models import (  # noqa: F401
    WorkspaceModel,
)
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
    return async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )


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
                email=f"user-{user_id}@example.com",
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
                email=f"other-{user_id}@example.com",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Other User",
                email_verified=True,
                is_active=True,
            )
        )
        await session.commit()
    return user_id


def _make_token(user_id: uuid.UUID) -> str:
    return create_access_token(
        subject=str(user_id),
        expires_delta=timedelta(minutes=30),
    )


@pytest.fixture
def auth_headers(seed_user: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(seed_user)}"}


@pytest.fixture
def other_auth_headers(seed_other_user: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(seed_other_user)}"}


@pytest.fixture
def client(session_factory) -> Iterator[TestClient]:
    from app.bootstrap.app_factory import create_app

    app = create_app()

    async def _override_get_db_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db_session] = _override_get_db_session
    # Construct TestClient WITHOUT a context manager so the FastAPI lifespan
    # (which logs through structlog and conflicts with pytest stdout capture
    # on Windows) is skipped. Workspace endpoints don't depend on startup.
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()


__all__ = [
    "auth_headers",
    "client",
    "datetime",
    "db_session",
    "engine",
    "other_auth_headers",
    "seed_other_user",
    "seed_user",
    "session_factory",
    "timedelta",
    "UTC",
]
