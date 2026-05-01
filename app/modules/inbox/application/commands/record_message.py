from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.modules.inbox.domain.entities import (
    Conversation,
    ConversationChannel,
    Message,
    MessageDirection,
    MessageStatus,
    MessageType,
)
from app.modules.inbox.domain.repository import (
    ConversationRepository,
    MessageRepository,
)

PREVIEW_MAX_LEN = 280


def _normalize_phone(phone: str) -> str:
    """Strip whitespace; preserve digits and a leading '+'.

    Phones come from Meta as bare digits (e.g. '263771234567') and from
    operators as E.164 (+263771234567). We treat them as opaque strings
    after trimming so 'get-or-create' is deterministic.
    """
    cleaned = phone.strip()
    if not cleaned:
        raise ValueError("customer_phone must be non-empty")
    return cleaned


def _build_preview(text_body: str | None, message_type: MessageType) -> str | None:
    if text_body:
        return text_body[:PREVIEW_MAX_LEN]
    if message_type is MessageType.TEXT:
        return None
    return f"[{message_type.value}]"


@dataclass(frozen=True)
class RecordInboundCommand:
    tenant_id: uuid.UUID
    channel: ConversationChannel
    customer_phone: str
    business_phone: str | None
    text_body: str | None
    message_type: MessageType = MessageType.TEXT
    channel_message_id: str | None = None
    raw_payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RecordOutboundCommand:
    tenant_id: uuid.UUID
    channel: ConversationChannel
    customer_phone: str
    business_phone: str | None
    text_body: str | None
    message_type: MessageType = MessageType.TEXT
    channel_message_id: str | None = None
    status: MessageStatus = MessageStatus.QUEUED
    raw_payload: dict[str, Any] = field(default_factory=dict)
    error_code: str | None = None
    error_message: str | None = None
    sent_by_user_id: uuid.UUID | None = None


@dataclass(frozen=True)
class RecordedMessage:
    conversation: Conversation
    message: Message | None  # None if duplicate (idempotency hit)


class RecordMessageHandler:
    """Records inbound or outbound messages into the canonical inbox store.

    Responsibilities:
    - Upsert the conversation (channel + customer_phone uniqueness).
    - Persist the message idempotently against (channel, channel_message_id).
    - Stamp last_message_at + last_message_preview on the conversation
      so the inbox list view can sort and render previews efficiently.

    This handler does NOT perform any guardrails, AI handoff decisions,
    or status transitions — those are separate concerns owned by the
    agents and inbox routing services.
    """

    def __init__(
        self,
        conversations: ConversationRepository,
        messages: MessageRepository,
    ) -> None:
        self._conversations = conversations
        self._messages = messages

    async def record_inbound(
        self, cmd: RecordInboundCommand
    ) -> RecordedMessage:
        customer_phone = _normalize_phone(cmd.customer_phone)
        conversation = await self._conversations.get_or_create(
            tenant_id=cmd.tenant_id,
            channel=cmd.channel,
            customer_phone=customer_phone,
            business_phone=cmd.business_phone,
        )

        now = datetime.now(timezone.utc)
        message = Message(
            id=uuid.uuid4(),
            tenant_id=cmd.tenant_id,
            conversation_id=conversation.id,
            channel=cmd.channel,
            direction=MessageDirection.INBOUND,
            status=MessageStatus.RECEIVED,
            message_type=cmd.message_type,
            channel_message_id=cmd.channel_message_id,
            from_phone=customer_phone,
            to_phone=cmd.business_phone,
            text_body=cmd.text_body,
            raw_payload=dict(cmd.raw_payload or {}),
        )
        saved = await self._messages.save_idempotent(message)
        if saved is None:
            # Duplicate webhook delivery — leave conversation untouched so
            # last_message_at reflects the first receive timestamp.
            return RecordedMessage(conversation=conversation, message=None)

        updated = await self._conversations.update_last_message(
            tenant_id=cmd.tenant_id,
            conversation_id=conversation.id,
            last_message_at=saved.created_at or now,
            last_message_preview=_build_preview(saved.text_body, saved.message_type),
            last_message_direction=MessageDirection.INBOUND,
        )
        return RecordedMessage(
            conversation=updated or conversation, message=saved
        )

    async def record_outbound(
        self, cmd: RecordOutboundCommand
    ) -> RecordedMessage:
        customer_phone = _normalize_phone(cmd.customer_phone)
        conversation = await self._conversations.get_or_create(
            tenant_id=cmd.tenant_id,
            channel=cmd.channel,
            customer_phone=customer_phone,
            business_phone=cmd.business_phone,
        )

        now = datetime.now(timezone.utc)
        message = Message(
            id=uuid.uuid4(),
            tenant_id=cmd.tenant_id,
            conversation_id=conversation.id,
            channel=cmd.channel,
            direction=MessageDirection.OUTBOUND,
            status=cmd.status,
            message_type=cmd.message_type,
            channel_message_id=cmd.channel_message_id,
            from_phone=cmd.business_phone,
            to_phone=customer_phone,
            text_body=cmd.text_body,
            raw_payload=dict(cmd.raw_payload or {}),
            error_code=cmd.error_code,
            error_message=cmd.error_message,
            sent_by_user_id=cmd.sent_by_user_id,
        )
        saved = await self._messages.save_idempotent(message)
        if saved is None:
            return RecordedMessage(conversation=conversation, message=None)

        updated = await self._conversations.update_last_message(
            tenant_id=cmd.tenant_id,
            conversation_id=conversation.id,
            last_message_at=saved.created_at or now,
            last_message_preview=_build_preview(saved.text_body, saved.message_type),
            last_message_direction=MessageDirection.OUTBOUND,
        )
        return RecordedMessage(
            conversation=updated or conversation, message=saved
        )
