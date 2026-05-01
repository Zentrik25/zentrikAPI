from __future__ import annotations

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-whatsapp")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("META_APP_SECRET", "whatsapp-test-secret")
os.environ.setdefault("WHATSAPP_WEBHOOK_VERIFY_TOKEN", "verify-me")

import uuid
from collections.abc import AsyncGenerator, Iterator
from datetime import timedelta
from typing import Any

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

# Import every module's ORM model BEFORE create_all so SQLAlchemy metadata
# knows about all tables (whatsapp_configs FKs tenants.id, etc.).
from app.modules.channels.whatsapp.domain.entities import (  # noqa: F401
    MessageDirection,
    MessageStatus,
    MessageType,
    WhatsAppConfigStatus,
)
from app.modules.channels.whatsapp.domain.messaging_gateway import (
    SendTextResult,
    WhatsAppGatewayError,
    WhatsAppMessagingGateway,
)
from app.modules.admin.infrastructure.models import (  # noqa: F401
    AdminActionModel,
    SystemFlagModel,
)
from app.modules.channels.whatsapp.infrastructure.models import (  # noqa: F401
    WhatsAppConfigModel,
    WhatsAppMessageModel,
)
from app.modules.iam.infrastructure.models import (  # noqa: F401
    RefreshTokenModel,
    UserModel,
)
from app.modules.inbox.infrastructure.models import (  # noqa: F401
    ConversationModel,
    MessageModel,
)
from app.modules.onboarding.infrastructure.models import (  # noqa: F401
    OnboardingSessionModel,
)
from app.modules.tenants.infrastructure.models import (  # noqa: F401
    WorkspaceModel,
)
from app.shared.api.deps import get_db_session
from app.shared.db.base import Base
from app.shared.kernel.security import create_access_token, hash_password


class FakeMessagingGateway:
    """Records send_text calls and returns a deterministic wamid.

    Set `next_error` to raise the next call instead of returning a result.
    """

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.next_wamid: str = "wamid.TEST.1"
        self.next_error: WhatsAppGatewayError | None = None

    async def send_text(
        self,
        *,
        access_token: str,
        phone_number_id: str,
        to_phone: str,
        body: str,
    ) -> SendTextResult:
        self.calls.append(
            {
                "access_token": access_token,
                "phone_number_id": phone_number_id,
                "to_phone": to_phone,
                "body": body,
            }
        )
        if self.next_error is not None:
            raise self.next_error
        return SendTextResult(
            wamid=self.next_wamid,
            raw_response={"messages": [{"id": self.next_wamid}]},
        )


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
    workspace_id = uuid.uuid4()
    config_id = uuid.uuid4()
    phone_number_id = "PNID-TEST-1"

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
            WorkspaceModel(
                id=workspace_id,
                name="Acme",
                slug=f"acme-{workspace_id.hex[:8]}",
                owner_user_id=user_id,
                status="active",
            )
        )
        session.add(
            WhatsAppConfigModel(
                id=config_id,
                tenant_id=workspace_id,
                waba_id="WABA-T",
                phone_number_id=phone_number_id,
                display_phone_number="+12025551234",
                business_id="BIZ-T",
                access_token_encrypted="meta-token",
                status=WhatsAppConfigStatus.ACTIVE.value,
            )
        )
        await session.commit()

    return {
        "user_id": user_id,
        "workspace_id": workspace_id,
        "config_id": config_id,
        "phone_number_id": phone_number_id,
    }


@pytest.fixture
def auth_headers(seeded_workspace) -> dict[str, str]:
    token = create_access_token(
        subject=str(seeded_workspace["user_id"]),
        expires_delta=timedelta(minutes=30),
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def fake_gateway() -> FakeMessagingGateway:
    return FakeMessagingGateway()


@pytest.fixture
def client(
    session_factory, fake_gateway: FakeMessagingGateway
) -> Iterator[TestClient]:
    from app.bootstrap.app_factory import create_app
    from app.modules.channels.whatsapp.api.router import (
        get_messaging_gateway,
    )

    app = create_app()

    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def _override_gateway() -> WhatsAppMessagingGateway:
        return fake_gateway

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_messaging_gateway] = _override_gateway

    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()
