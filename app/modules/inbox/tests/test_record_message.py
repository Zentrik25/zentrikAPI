from __future__ import annotations

import uuid

import pytest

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
    MessageDirection,
    MessageStatus,
    MessageType,
)


@pytest.mark.integration
@pytest.mark.asyncio
class TestRecordInbound:
    async def test_creates_conversation_on_first_inbound(
        self, db_session, seeded_workspace
    ) -> None:
        svc = InboxAppService(db_session)
        result = await svc.record_inbound(
            RecordInboundCommand(
                tenant_id=seeded_workspace["workspace_id"],
                channel=ConversationChannel.WHATSAPP,
                customer_phone="263771234567",
                business_phone="+12025551234",
                text_body="Hello",
                channel_message_id="wamid.IN.1",
                raw_payload={"meta": "payload"},
            )
        )

        assert result.message is not None
        assert result.message.direction is MessageDirection.INBOUND
        assert result.message.status is MessageStatus.RECEIVED
        assert result.message.text_body == "Hello"
        assert result.message.raw_payload == {"meta": "payload"}

        assert result.conversation.status is ConversationStatus.OPEN
        assert result.conversation.bot_paused is False
        assert result.conversation.last_message_preview == "Hello"
        assert (
            result.conversation.last_message_direction
            is MessageDirection.INBOUND
        )
        assert result.conversation.last_message_at is not None

    async def test_reuses_conversation_for_same_customer(
        self, db_session, seeded_workspace
    ) -> None:
        svc = InboxAppService(db_session)
        first = await svc.record_inbound(
            RecordInboundCommand(
                tenant_id=seeded_workspace["workspace_id"],
                channel=ConversationChannel.WHATSAPP,
                customer_phone="263771234567",
                business_phone=None,
                text_body="Hi",
                channel_message_id="wamid.IN.1",
            )
        )
        second = await svc.record_inbound(
            RecordInboundCommand(
                tenant_id=seeded_workspace["workspace_id"],
                channel=ConversationChannel.WHATSAPP,
                customer_phone="263771234567",
                business_phone=None,
                text_body="Are you there?",
                channel_message_id="wamid.IN.2",
            )
        )

        assert first.conversation.id == second.conversation.id
        assert second.conversation.last_message_preview == "Are you there?"

    async def test_duplicate_channel_message_id_is_idempotent(
        self, db_session, seeded_workspace
    ) -> None:
        svc = InboxAppService(db_session)
        first = await svc.record_inbound(
            RecordInboundCommand(
                tenant_id=seeded_workspace["workspace_id"],
                channel=ConversationChannel.WHATSAPP,
                customer_phone="263771234567",
                business_phone=None,
                text_body="Hi",
                channel_message_id="wamid.DUPE",
            )
        )
        second = await svc.record_inbound(
            RecordInboundCommand(
                tenant_id=seeded_workspace["workspace_id"],
                channel=ConversationChannel.WHATSAPP,
                customer_phone="263771234567",
                business_phone=None,
                text_body="Hi",
                channel_message_id="wamid.DUPE",
            )
        )

        assert first.message is not None
        assert second.message is None
        assert first.conversation.id == second.conversation.id

    async def test_separates_conversations_per_workspace(
        self, db_session, session_factory, seeded_workspace
    ) -> None:
        # Seed a second workspace owned by the same user so we exercise
        # tenant isolation on conversations.
        from app.modules.tenants.infrastructure.models import WorkspaceModel

        other_workspace_id = uuid.uuid4()
        async with session_factory() as session:
            session.add(
                WorkspaceModel(
                    id=other_workspace_id,
                    name="Other",
                    slug=f"other-{other_workspace_id.hex[:8]}",
                    owner_user_id=seeded_workspace["user_id"],
                    status="active",
                )
            )
            await session.commit()

        svc = InboxAppService(db_session)
        a = await svc.record_inbound(
            RecordInboundCommand(
                tenant_id=seeded_workspace["workspace_id"],
                channel=ConversationChannel.WHATSAPP,
                customer_phone="263770000001",
                business_phone=None,
                text_body="A",
            )
        )
        b = await svc.record_inbound(
            RecordInboundCommand(
                tenant_id=other_workspace_id,
                channel=ConversationChannel.WHATSAPP,
                customer_phone="263770000001",
                business_phone=None,
                text_body="B",
            )
        )
        assert a.conversation.id != b.conversation.id


@pytest.mark.integration
@pytest.mark.asyncio
class TestRecordOutbound:
    async def test_records_outbound_message_and_updates_preview(
        self, db_session, seeded_workspace
    ) -> None:
        svc = InboxAppService(db_session)
        result = await svc.record_outbound(
            RecordOutboundCommand(
                tenant_id=seeded_workspace["workspace_id"],
                channel=ConversationChannel.WHATSAPP,
                customer_phone="263771234567",
                business_phone="+12025551234",
                text_body="Hi from us",
                channel_message_id="wamid.OUT.1",
                status=MessageStatus.SENT,
                sent_by_user_id=seeded_workspace["user_id"],
            )
        )

        assert result.message is not None
        assert result.message.direction is MessageDirection.OUTBOUND
        assert result.message.status is MessageStatus.SENT
        assert result.message.sent_by_user_id == seeded_workspace["user_id"]
        assert result.message.from_phone == "+12025551234"
        assert result.message.to_phone == "263771234567"
        assert (
            result.conversation.last_message_direction
            is MessageDirection.OUTBOUND
        )
        assert result.conversation.last_message_preview == "Hi from us"

    async def test_non_text_preview_uses_type_marker(
        self, db_session, seeded_workspace
    ) -> None:
        svc = InboxAppService(db_session)
        result = await svc.record_inbound(
            RecordInboundCommand(
                tenant_id=seeded_workspace["workspace_id"],
                channel=ConversationChannel.WHATSAPP,
                customer_phone="263770000001",
                business_phone=None,
                text_body=None,
                message_type=MessageType.IMAGE,
                channel_message_id="wamid.IMG.1",
            )
        )
        assert result.conversation.last_message_preview == "[image]"
