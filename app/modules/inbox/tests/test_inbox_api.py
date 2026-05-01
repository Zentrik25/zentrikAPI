from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient

from app.modules.inbox.application.commands.record_message import (
    RecordInboundCommand,
    RecordOutboundCommand,
)
from app.modules.inbox.application.services.inbox_app_service import (
    InboxAppService,
)
from app.modules.inbox.domain.entities import (
    ConversationChannel,
    ConversationStatus,
    MessageStatus,
    MessageType,
)


async def _seed_conversation(
    session_factory,
    *,
    workspace_id: uuid.UUID,
    customer_phone: str,
    inbound_count: int = 1,
    outbound_count: int = 0,
) -> uuid.UUID:
    """Seed messages so we have a conversation row to query against.
    Returns the conversation_id.
    """
    conversation_id: uuid.UUID | None = None
    async with session_factory() as session:
        svc = InboxAppService(session)
        for i in range(inbound_count):
            result = await svc.record_inbound(
                RecordInboundCommand(
                    tenant_id=workspace_id,
                    channel=ConversationChannel.WHATSAPP,
                    customer_phone=customer_phone,
                    business_phone="+12025551234",
                    text_body=f"in-{i}",
                    channel_message_id=f"wamid.IN.{customer_phone}.{i}",
                )
            )
            conversation_id = result.conversation.id
        for i in range(outbound_count):
            result = await svc.record_outbound(
                RecordOutboundCommand(
                    tenant_id=workspace_id,
                    channel=ConversationChannel.WHATSAPP,
                    customer_phone=customer_phone,
                    business_phone="+12025551234",
                    text_body=f"out-{i}",
                    channel_message_id=f"wamid.OUT.{customer_phone}.{i}",
                    status=MessageStatus.SENT,
                    message_type=MessageType.TEXT,
                )
            )
            conversation_id = result.conversation.id
        await session.commit()
    assert conversation_id is not None
    return conversation_id


@pytest_asyncio.fixture
async def seed_one_conversation(
    session_factory, seeded_workspace
) -> uuid.UUID:
    return await _seed_conversation(
        session_factory,
        workspace_id=seeded_workspace["workspace_id"],
        customer_phone="263770000001",
        inbound_count=2,
        outbound_count=1,
    )


@pytest_asyncio.fixture
async def seed_open_and_closed(
    session_factory, seeded_workspace
) -> dict[str, uuid.UUID]:
    cid_open = await _seed_conversation(
        session_factory,
        workspace_id=seeded_workspace["workspace_id"],
        customer_phone="263770000001",
    )
    cid_closed = await _seed_conversation(
        session_factory,
        workspace_id=seeded_workspace["workspace_id"],
        customer_phone="263770000002",
    )
    async with session_factory() as session:
        svc = InboxAppService(session)
        await svc.update_status(
            workspace_id=seeded_workspace["workspace_id"],
            actor_user_id=seeded_workspace["user_id"],
            conversation_id=cid_closed,
            status=ConversationStatus.CLOSED,
        )
        await session.commit()
    return {"open": cid_open, "closed": cid_closed}


@pytest.mark.integration
class TestListConversations:
    def test_requires_authentication(self, client: TestClient) -> None:
        response = client.get(
            "/api/v1/inbox/conversations",
            params={"workspace_id": str(uuid.uuid4())},
        )
        assert response.status_code == 401

    def test_returns_owned_workspace_conversations(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        seed_one_conversation: uuid.UUID,
    ) -> None:
        response = client.get(
            "/api/v1/inbox/conversations",
            params={"workspace_id": str(seeded_workspace["workspace_id"])},
            headers=auth_headers,
        )
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        items = body["data"]["items"]
        assert len(items) == 1
        assert items[0]["customer_phone"] == "263770000001"
        assert items[0]["status"] == "open"
        assert items[0]["bot_paused"] is False
        assert body["data"]["meta"]["total"] == 1

    def test_filters_by_status(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        seed_open_and_closed: dict[str, uuid.UUID],
    ) -> None:
        response = client.get(
            "/api/v1/inbox/conversations",
            params={
                "workspace_id": str(seeded_workspace["workspace_id"]),
                "status": "open",
            },
            headers=auth_headers,
        )
        items = response.json()["data"]["items"]
        assert len(items) == 1
        assert items[0]["id"] == str(seed_open_and_closed["open"])

    def test_rejects_non_owner(
        self,
        client: TestClient,
        other_auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        seed_one_conversation: uuid.UUID,
    ) -> None:
        response = client.get(
            "/api/v1/inbox/conversations",
            params={"workspace_id": str(seeded_workspace["workspace_id"])},
            headers=other_auth_headers,
        )
        assert response.status_code == 403


@pytest.mark.integration
class TestGetConversation:
    def test_returns_conversation_with_last_message_preview(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        seed_one_conversation: uuid.UUID,
    ) -> None:
        response = client.get(
            f"/api/v1/inbox/conversations/{seed_one_conversation}",
            params={"workspace_id": str(seeded_workspace["workspace_id"])},
            headers=auth_headers,
        )
        assert response.status_code == 200
        conv = response.json()["data"]["conversation"]
        assert conv["id"] == str(seed_one_conversation)
        # 2 inbound + 1 outbound seeded — last message is the outbound.
        assert conv["last_message_preview"] == "out-0"
        assert conv["last_message_direction"] == "outbound"

    def test_returns_404_for_unknown_conversation(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
    ) -> None:
        response = client.get(
            f"/api/v1/inbox/conversations/{uuid.uuid4()}",
            params={"workspace_id": str(seeded_workspace["workspace_id"])},
            headers=auth_headers,
        )
        assert response.status_code == 404


@pytest.mark.integration
class TestListMessages:
    def test_returns_ordered_message_timeline(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        seed_one_conversation: uuid.UUID,
    ) -> None:
        response = client.get(
            f"/api/v1/inbox/conversations/{seed_one_conversation}/messages",
            params={"workspace_id": str(seeded_workspace["workspace_id"])},
            headers=auth_headers,
        )
        assert response.status_code == 200
        body = response.json()
        items = body["data"]["items"]
        assert len(items) == 3
        # Timeline is ascending by created_at — inbound(s) first, outbound last.
        directions = [m["direction"] for m in items]
        assert directions[0] == "inbound"
        assert directions[-1] == "outbound"
        assert body["data"]["meta"]["total"] == 3

    def test_rejects_other_workspace_owner(
        self,
        client: TestClient,
        other_auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        seed_one_conversation: uuid.UUID,
    ) -> None:
        response = client.get(
            f"/api/v1/inbox/conversations/{seed_one_conversation}/messages",
            params={"workspace_id": str(seeded_workspace["workspace_id"])},
            headers=other_auth_headers,
        )
        assert response.status_code == 403


@pytest.mark.integration
class TestStatusAndBotPausedMutations:
    def test_update_status_transitions_to_needs_human(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        seed_one_conversation: uuid.UUID,
    ) -> None:
        response = client.patch(
            f"/api/v1/inbox/conversations/{seed_one_conversation}/status",
            params={"workspace_id": str(seeded_workspace["workspace_id"])},
            headers=auth_headers,
            json={"status": "needs_human"},
        )
        assert response.status_code == 200
        assert (
            response.json()["data"]["conversation"]["status"]
            == "needs_human"
        )

    def test_set_bot_paused_flag(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        seeded_workspace: dict[str, uuid.UUID],
        seed_one_conversation: uuid.UUID,
    ) -> None:
        response = client.patch(
            f"/api/v1/inbox/conversations/{seed_one_conversation}/bot-paused",
            params={"workspace_id": str(seeded_workspace["workspace_id"])},
            headers=auth_headers,
            json={"bot_paused": True},
        )
        assert response.status_code == 200
        assert (
            response.json()["data"]["conversation"]["bot_paused"] is True
        )
