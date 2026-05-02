from __future__ import annotations

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-iam-tests")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("TRUSTED_HOSTS", '["localhost","127.0.0.1","testserver"]')

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.modules.iam.infrastructure.models import (
    PasswordResetModel,
    RefreshTokenModel,
    UserModel,
)
from app.shared.api.rate_limit import reset_in_memory_limiter
from app.shared.db.base import Base
from app.shared.kernel.security import create_access_token, hash_password, hash_token


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    """Reset the in-memory rate limiter between tests so rate limits don't bleed across test cases."""
    reset_in_memory_limiter()
    yield


def _make_rate_limit_mock():
    """Build a mock Redis client that always allows rate-limited requests through."""
    pipe = MagicMock()
    # Pipeline queue methods are called without await (queued in transaction mode)
    pipe.zremrangebyscore = MagicMock()
    pipe.zadd = MagicMock()
    pipe.zcard = MagicMock()
    pipe.expire = MagicMock()
    pipe.execute = AsyncMock(return_value=(0, 1, 1, True))

    # pipeline() must return a synchronous object with __aenter__/__aexit__
    pipeline_ctx = MagicMock()
    pipeline_ctx.__aenter__ = AsyncMock(return_value=pipe)
    pipeline_ctx.__aexit__ = AsyncMock(return_value=False)

    mock_redis = MagicMock()
    mock_redis.pipeline = MagicMock(return_value=pipeline_ctx)
    mock_redis.aclose = AsyncMock()
    mock_redis.exists = AsyncMock(return_value=0)
    mock_redis.set = AsyncMock(return_value=True)
    return mock_redis


@pytest.fixture
def mock_redis():
    return _make_rate_limit_mock()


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
        await session.execute(
            insert(UserModel).values(
                id=user_id,
                email="user@example.com",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Test User",
                email_verified=True,
                is_active=True,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        await session.commit()
    return user_id


@pytest_asyncio.fixture
async def seed_unverified_user(session_factory) -> uuid.UUID:
    user_id = uuid.uuid4()
    async with session_factory() as session:
        await session.execute(
            insert(UserModel).values(
                id=user_id,
                email="unverified@example.com",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Unverified User",
                email_verified=False,
                is_active=True,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        await session.commit()
    return user_id


@pytest_asyncio.fixture
async def seed_banned_user(session_factory) -> uuid.UUID:
    user_id = uuid.uuid4()
    async with session_factory() as session:
        await session.execute(
            insert(UserModel).values(
                id=user_id,
                email="banned@example.com",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Banned User",
                email_verified=True,
                is_active=True,
                is_banned=True,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        await session.commit()
    return user_id


@pytest_asyncio.fixture
async def seed_inactive_user(session_factory) -> uuid.UUID:
    user_id = uuid.uuid4()
    async with session_factory() as session:
        await session.execute(
            insert(UserModel).values(
                id=user_id,
                email="inactive@example.com",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Inactive User",
                email_verified=True,
                is_active=False,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        await session.commit()
    return user_id


def _make_access_token(user_id: uuid.UUID) -> str:
    return create_access_token(
        subject=str(user_id), expires_delta=timedelta(minutes=30)
    )


@pytest.fixture
def auth_headers(seed_user: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_access_token(seed_user)}"}


@pytest_asyncio.fixture
async def seed_password_reset(seed_user: uuid.UUID, session_factory) -> str:
    """Create a valid password reset token for seed_user. Returns the raw JWT."""
    from datetime import timedelta

    raw_token = create_access_token(
        subject=str(seed_user),
        extra_claims={"type": "password_reset"},
        expires_delta=timedelta(minutes=60),
    )
    token_hash = hash_token(raw_token)

    async with session_factory() as session:
        await session.execute(
            insert(PasswordResetModel).values(
                id=uuid.uuid4(),
                user_id=seed_user,
                token_hash=token_hash,
                expires_at=datetime.now(UTC) + timedelta(minutes=60),
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        await session.commit()
    return raw_token


@pytest_asyncio.fixture
async def seed_expired_password_reset(seed_user: uuid.UUID, session_factory) -> str:
    """Create an expired password reset token. Returns the raw JWT."""
    from datetime import timedelta

    raw_token = create_access_token(
        subject=str(seed_user),
        extra_claims={"type": "password_reset"},
        expires_delta=timedelta(minutes=-1),  # already expired
    )
    token_hash = hash_token(raw_token)

    async with session_factory() as session:
        await session.execute(
            insert(PasswordResetModel).values(
                id=uuid.uuid4(),
                user_id=seed_user,
                token_hash=token_hash,
                expires_at=datetime.now(UTC) - timedelta(minutes=1),
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        await session.commit()
    return raw_token
