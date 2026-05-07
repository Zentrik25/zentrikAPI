from __future__ import annotations

import asyncio
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.modules.channels.whatsapp.infrastructure.models import WhatsAppConfigModel
from app.modules.iam.infrastructure.models import UserModel
from app.modules.tenants.infrastructure.models import WorkspaceModel
from app.shared.kernel.config import settings
from app.shared.kernel.security import create_access_token, hash_password


@pytest.mark.integration
class TestWhatsAppConfig:
    def test_get_config_returns_safe_fields(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
    ) -> None:
        response = client.get(
            "/api/v1/channels/whatsapp/config",
            headers=auth_headers,
        )

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        assert data["waba_id"] == "WABA-T"
        assert data["phone_number_id"] == "PNID-TEST-1"
        assert data["display_phone_number"] == "+12025551234"
        assert data["status"] == "active"
        assert data["business_id"] == "BIZ-T"
        assert data["webhook_status"] == "healthy"
        assert "created_at" in data
        assert "access_token_encrypted" not in data
        assert "access_token" not in data

    def test_get_config_returns_404_when_missing(
        self,
        client: TestClient,
        session_factory,
    ) -> None:
        user_id = uuid.uuid4()
        workspace_id = uuid.uuid4()

        async def _seed() -> None:
            async with session_factory() as session:
                session.add(
                    UserModel(
                        id=user_id,
                        email=f"empty-{user_id}@example.com",
                        password_hash=hash_password("Str0ng!Pass"),
                        full_name="Empty",
                        email_verified=True,
                        is_active=True,
                    )
                )
                session.add(
                    WorkspaceModel(
                        id=workspace_id,
                        name="Empty",
                        slug=f"empty-{workspace_id.hex[:8]}",
                        owner_user_id=user_id,
                        status="active",
                    )
                )
                await session.commit()

        asyncio.get_event_loop().run_until_complete(_seed())
        token = create_access_token(
            subject=str(user_id), expires_delta=timedelta(minutes=30)
        )

        response = client.get(
            "/api/v1/channels/whatsapp/config",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    def test_disconnect_requires_confirmation(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
    ) -> None:
        response = client.request(
            "DELETE",
            "/api/v1/channels/whatsapp/config",
            headers=auth_headers,
            json={"confirm": False},
        )

        assert response.status_code == 422

    def test_disconnect_disables_config_and_revokes_token(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        session_factory,
        seeded_workspace: dict[str, uuid.UUID],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        revoked_tokens: list[str] = []

        async def _fake_revoke(*, access_token: str) -> dict:
            revoked_tokens.append(access_token)
            return {"success": True}

        monkeypatch.setattr(
            "app.modules.channels.whatsapp.api.router.revoke_access_token",
            _fake_revoke,
        )

        response = client.request(
            "DELETE",
            "/api/v1/channels/whatsapp/config",
            headers=auth_headers,
            json={"confirm": True},
        )

        assert response.status_code == 200
        assert response.json()["success"] is True
        assert revoked_tokens == ["meta-token"]

        async def _load_config() -> WhatsAppConfigModel:
            async with session_factory() as session:
                config = await session.get(
                    WhatsAppConfigModel, seeded_workspace["config_id"]
                )
                assert config is not None
                return config

        config = asyncio.get_event_loop().run_until_complete(_load_config())
        assert config.status == "disabled"
        assert config.phone_number_id is None
        assert config.access_token_encrypted is None

    def test_oauth_url_delegates_to_onboarding_flow(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(settings, "meta_app_id", "123456")
        monkeypatch.setattr(settings, "whatsapp_config_id", "config-123")

        response = client.get(
            "/api/v1/channels/whatsapp/oauth-url",
            headers=auth_headers,
            params={"redirect_uri": "http://localhost:3000/dashboard/whatsapp"},
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["url"].startswith("https://www.facebook.com/v22.0/dialog/oauth")
        assert "client_id=123456" in data["url"]
        assert "config_id=config-123" in data["url"]
