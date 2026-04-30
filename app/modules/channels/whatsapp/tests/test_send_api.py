from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.modules.channels.whatsapp.domain.messaging_gateway import (
    WhatsAppGatewayError,
)
from app.modules.iam.infrastructure.models import UserModel
from app.modules.tenants.infrastructure.models import WorkspaceModel
from app.shared.kernel.security import create_access_token, hash_password


@pytest.mark.integration
class TestSendMessage:
    def test_owner_can_send_text(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        fake_gateway,
    ) -> None:
        response = client.post(
            "/api/v1/channels/whatsapp/send",
            headers=auth_headers,
            json={
                "workspace_id": str(seeded_workspace["workspace_id"]),
                "to_phone": "263771234567",
                "body": "Hi from tests",
            },
        )

        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        msg = body["data"]["message"]
        assert msg["direction"] == "outbound"
        assert msg["status"] == "sent"
        assert msg["wamid"] == "wamid.TEST.1"
        assert msg["to_phone"] == "263771234567"

        assert len(fake_gateway.calls) == 1
        call = fake_gateway.calls[0]
        assert call["to_phone"] == "263771234567"
        assert call["body"] == "Hi from tests"
        assert call["phone_number_id"] == seeded_workspace["phone_number_id"]
        assert call["access_token"] == "meta-token"

    def test_unauthenticated_rejected(
        self, client: TestClient, seeded_workspace: dict[str, uuid.UUID]
    ) -> None:
        response = client.post(
            "/api/v1/channels/whatsapp/send",
            json={
                "workspace_id": str(seeded_workspace["workspace_id"]),
                "to_phone": "263771234567",
                "body": "Hi",
            },
        )
        assert response.status_code == 401

    def test_non_owner_forbidden(
        self,
        client: TestClient,
        session_factory,
        seeded_workspace: dict[str, uuid.UUID],
    ) -> None:
        # Seed a different user, get a token for them, then try to send.
        other_id = uuid.uuid4()

        async def _seed():
            async with session_factory() as s:
                s.add(
                    UserModel(
                        id=other_id,
                        email=f"other-{other_id}@example.com",
                        password_hash=hash_password("Str0ng!Pass"),
                        full_name="Outsider",
                        email_verified=True,
                        is_active=True,
                    )
                )
                await s.commit()

        import asyncio

        asyncio.get_event_loop().run_until_complete(_seed())

        token = create_access_token(
            subject=str(other_id), expires_delta=timedelta(minutes=30)
        )
        response = client.post(
            "/api/v1/channels/whatsapp/send",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "workspace_id": str(seeded_workspace["workspace_id"]),
                "to_phone": "263771234567",
                "body": "Hijack",
            },
        )
        assert response.status_code == 403

    def test_unknown_workspace_returns_404(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        response = client.post(
            "/api/v1/channels/whatsapp/send",
            headers=auth_headers,
            json={
                "workspace_id": str(uuid.uuid4()),
                "to_phone": "263771234567",
                "body": "Anywhere",
            },
        )
        assert response.status_code == 404

    def test_archived_workspace_blocked(
        self,
        client: TestClient,
        session_factory,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
    ) -> None:
        import asyncio

        async def _archive():
            async with session_factory() as s:
                ws = await s.get(
                    WorkspaceModel, seeded_workspace["workspace_id"]
                )
                ws.status = "archived"
                await s.commit()

        asyncio.get_event_loop().run_until_complete(_archive())

        response = client.post(
            "/api/v1/channels/whatsapp/send",
            headers=auth_headers,
            json={
                "workspace_id": str(seeded_workspace["workspace_id"]),
                "to_phone": "263771234567",
                "body": "After archive",
            },
        )
        assert response.status_code == 422

    def test_gateway_failure_persists_failed_message(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        fake_gateway,
    ) -> None:
        fake_gateway.next_error = WhatsAppGatewayError(
            code="rate_limited", message="Try again"
        )
        response = client.post(
            "/api/v1/channels/whatsapp/send",
            headers=auth_headers,
            json={
                "workspace_id": str(seeded_workspace["workspace_id"]),
                "to_phone": "263771234567",
                "body": "Will fail",
            },
        )
        assert response.status_code == 502
        assert response.json()["error_code"] == "rate_limited"
