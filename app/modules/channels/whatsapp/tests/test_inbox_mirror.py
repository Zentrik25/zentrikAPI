"""End-to-end checks that WhatsApp traffic mirrors into the inbox store.

These tests exercise the wiring in the WhatsApp router that hands a
SqlInboxChannelEventSink to the WhatsAppAppService. We use the public
WhatsApp endpoints (webhook + send) to drive traffic and then read the
inbox tables directly to assert the canonical conversation+message
projection is in sync.
"""
from __future__ import annotations

import json
import uuid

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.modules.channels.whatsapp.domain.webhook_verifier import (
    compute_signature,
)
from app.modules.inbox.infrastructure.models import (
    ConversationModel,
    MessageModel,
)


def _signed_post(
    client: TestClient, body: dict[str, object]
) -> tuple[int, bytes]:
    raw = json.dumps(body).encode("utf-8")
    sig = compute_signature(raw_body=raw, app_secret="whatsapp-test-secret")
    response = client.post(
        "/api/v1/channels/whatsapp/webhook",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "x-hub-signature-256": sig,
        },
    )
    return response.status_code, raw


@pytest_asyncio.fixture
async def list_inbox(session_factory: async_sessionmaker):
    """Helper fixture that returns a callable to read inbox rows."""

    async def _read(workspace_id: uuid.UUID) -> dict[str, list]:
        async with session_factory() as session:
            convs = (
                await session.execute(
                    select(ConversationModel).where(
                        ConversationModel.tenant_id == workspace_id
                    )
                )
            ).scalars().all()
            msgs = (
                await session.execute(
                    select(MessageModel)
                    .where(MessageModel.tenant_id == workspace_id)
                    .order_by(MessageModel.created_at.asc())
                )
            ).scalars().all()
            return {"conversations": list(convs), "messages": list(msgs)}

    return _read


@pytest.mark.integration
class TestInboundWebhookMirrorsToInbox:
    def test_creates_inbox_conversation_and_message(
        self,
        client: TestClient,
        seeded_workspace: dict[str, uuid.UUID],
        list_inbox,
    ) -> None:
        body = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "WABA-T",
                    "changes": [
                        {
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {
                                    "phone_number_id": seeded_workspace[
                                        "phone_number_id"
                                    ],
                                    "display_phone_number": "+12025551234",
                                },
                                "messages": [
                                    {
                                        "from": "263771234567",
                                        "id": "wamid.MIRROR.IN.1",
                                        "type": "text",
                                        "text": {"body": "Hello inbox"},
                                    }
                                ],
                            },
                            "field": "messages",
                        }
                    ],
                }
            ],
        }
        status, _ = _signed_post(client, body)
        assert status == 200

        import asyncio

        result = asyncio.get_event_loop().run_until_complete(
            list_inbox(seeded_workspace["workspace_id"])
        )
        assert len(result["conversations"]) == 1
        conv = result["conversations"][0]
        assert conv.customer_phone == "263771234567"
        assert conv.business_phone == "+12025551234"
        assert conv.status == "open"
        assert conv.bot_paused is False
        assert conv.last_message_preview == "Hello inbox"
        assert conv.last_message_direction == "inbound"

        assert len(result["messages"]) == 1
        msg = result["messages"][0]
        assert msg.channel == "whatsapp"
        assert msg.direction == "inbound"
        assert msg.channel_message_id == "wamid.MIRROR.IN.1"
        assert msg.text_body == "Hello inbox"

    def test_redelivery_is_idempotent_in_inbox(
        self,
        client: TestClient,
        seeded_workspace: dict[str, uuid.UUID],
        list_inbox,
    ) -> None:
        body = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {
                                    "phone_number_id": seeded_workspace[
                                        "phone_number_id"
                                    ],
                                },
                                "messages": [
                                    {
                                        "from": "263771234567",
                                        "id": "wamid.MIRROR.DUPE",
                                        "type": "text",
                                        "text": {"body": "Once"},
                                    }
                                ],
                            }
                        }
                    ]
                }
            ],
        }
        for _ in range(2):
            status, _raw = _signed_post(client, body)
            assert status == 200

        import asyncio

        result = asyncio.get_event_loop().run_until_complete(
            list_inbox(seeded_workspace["workspace_id"])
        )
        assert len(result["conversations"]) == 1
        assert len(result["messages"]) == 1


@pytest.mark.integration
class TestSendMirrorsToInbox:
    def test_outbound_send_creates_inbox_message(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        fake_gateway,
        list_inbox,
    ) -> None:
        response = client.post(
            "/api/v1/channels/whatsapp/send",
            headers=auth_headers,
            json={
                "workspace_id": str(seeded_workspace["workspace_id"]),
                "to_phone": "263771234567",
                "body": "Outbound text",
            },
        )
        assert response.status_code == 201
        wamid = response.json()["data"]["message"]["wamid"]

        import asyncio

        result = asyncio.get_event_loop().run_until_complete(
            list_inbox(seeded_workspace["workspace_id"])
        )
        assert len(result["conversations"]) == 1
        conv = result["conversations"][0]
        assert conv.customer_phone == "263771234567"
        assert conv.last_message_direction == "outbound"
        assert conv.last_message_preview == "Outbound text"

        assert len(result["messages"]) == 1
        msg = result["messages"][0]
        assert msg.direction == "outbound"
        assert msg.status == "sent"
        assert msg.channel_message_id == wamid
        assert msg.sent_by_user_id == seeded_workspace["user_id"]


@pytest.mark.integration
class TestStatusUpdateMirrorsToInbox:
    def test_delivered_status_propagates_to_inbox_message(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        list_inbox,
    ) -> None:
        send = client.post(
            "/api/v1/channels/whatsapp/send",
            headers=auth_headers,
            json={
                "workspace_id": str(seeded_workspace["workspace_id"]),
                "to_phone": "263771234567",
                "body": "Status flow",
            },
        )
        assert send.status_code == 201
        wamid = send.json()["data"]["message"]["wamid"]

        status_body = {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {
                                    "phone_number_id": seeded_workspace[
                                        "phone_number_id"
                                    ]
                                },
                                "statuses": [
                                    {
                                        "id": wamid,
                                        "status": "delivered",
                                        "recipient_id": "263771234567",
                                    }
                                ],
                            }
                        }
                    ]
                }
            ],
        }
        status, _ = _signed_post(client, status_body)
        assert status == 200

        import asyncio

        result = asyncio.get_event_loop().run_until_complete(
            list_inbox(seeded_workspace["workspace_id"])
        )
        assert len(result["messages"]) == 1
        assert result["messages"][0].status == "delivered"
