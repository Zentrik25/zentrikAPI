from __future__ import annotations

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-admin-tests")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

import uuid
from collections.abc import AsyncGenerator
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.modules.admin.infrastructure.models import (  # noqa: F401
    AdminActionModel,
    SystemFlagModel,
)
from app.modules.iam.infrastructure.models import (  # noqa: F401
    RefreshTokenModel,
    UserModel,
)
from app.modules.tenants.infrastructure.models import (  # noqa: F401
    WorkspaceModel,
)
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
async def seed_admin(session_factory) -> uuid.UUID:
    user_id = uuid.uuid4()
    async with session_factory() as session:
        await session.execute(
            insert(UserModel).values(
                id=user_id,
                email="admin@zentrik.ai",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Platform Admin",
                email_verified=True,
                is_active=True,
                is_platform_admin=True,
                is_super_admin=True,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()
    return user_id


@pytest_asyncio.fixture
async def seed_regular_user(session_factory) -> uuid.UUID:
    user_id = uuid.uuid4()
    async with session_factory() as session:
        await session.execute(
            insert(UserModel).values(
                id=user_id,
                email="user@zentrik.ai",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Regular User",
                email_verified=True,
                is_active=True,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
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
                email="banned@zentrik.ai",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Banned User",
                email_verified=True,
                is_active=True,
                is_banned=True,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()
    return user_id


@pytest_asyncio.fixture
async def seed_admin_platform_only(session_factory) -> uuid.UUID:
    user_id = uuid.uuid4()
    async with session_factory() as session:
        await session.execute(
            insert(UserModel).values(
                id=user_id,
                email="platform@zentrik.ai",
                password_hash=hash_password("Str0ng!Pass"),
                full_name="Platform Only",
                email_verified=True,
                is_active=True,
                is_platform_admin=True,
                is_super_admin=False,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()
    return user_id


@pytest_asyncio.fixture
async def seed_workspace(session_factory, seed_admin) -> uuid.UUID:
    ws_id = uuid.uuid4()
    async with session_factory() as session:
        await session.execute(
            insert(WorkspaceModel).values(
                id=ws_id,
                name="Test WS",
                slug=f"test-ws-{ws_id}",
                owner_user_id=seed_admin,
                status="active",
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()
    return ws_id


def _make_token(user_id: uuid.UUID) -> str:
    from datetime import timedelta

    return create_access_token(
        subject=str(user_id), expires_delta=timedelta(minutes=30)
    )


@pytest.fixture
def admin_auth_headers(seed_admin: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(seed_admin)}"}


@pytest.fixture
def user_auth_headers(seed_regular_user: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(seed_regular_user)}"}


@pytest.fixture
def platform_auth_headers(seed_admin_platform_only: uuid.UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(seed_admin_platform_only)}"}
