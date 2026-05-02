"""Root-level shared test fixtures for the Zentrik API.

Every module-level conftest can reuse these fixtures, reducing
the boilerplate duplication across the ~8 module conftest files.
"""

from __future__ import annotations

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-root")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("TRUSTED_HOSTS", '["localhost","127.0.0.1","testserver"]')
os.environ.setdefault("APP_ENV", "testing")

import uuid
from collections.abc import AsyncGenerator
from datetime import timedelta

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.shared.db.base import Base
from app.shared.kernel.config import get_settings, settings
from app.shared.kernel.security import create_access_token, hash_password


def pytest_configure(config) -> None:
    """Register custom markers so --strict-markers doesn't warn."""
    config.addinivalue_line("markers", "unit: pure in-process unit tests (no I/O)")
    config.addinivalue_line("markers", "integration: tests that exercise the API + database")
    config.addinivalue_line("markers", "e2e: full user-journey tests")


@pytest_asyncio.fixture(scope="session")
async def shared_engine():
    """Session-scoped engine shared across all tests that don't need isolation."""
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
async def session_factory(shared_engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=shared_engine, class_=AsyncSession, expire_on_commit=False
    )


@pytest_asyncio.fixture
async def db_session(session_factory) -> AsyncGenerator[AsyncSession, None]:
    """Per-test DB session — rolled back after each test."""
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest.fixture
def test_tenant_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def test_user_id() -> uuid.UUID:
    return uuid.uuid4()


def make_auth_header(user_id: uuid.UUID) -> dict[str, str]:
    token = create_access_token(
        subject=str(user_id),
        expires_delta=timedelta(minutes=30),
    )
    return {"Authorization": f"Bearer {token}"}
