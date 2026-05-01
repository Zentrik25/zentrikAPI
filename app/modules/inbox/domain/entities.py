from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class ConversationChannel(StrEnum):
    """Source channel for a conversation. Today only WhatsApp ships,
    but the conversation+message store is channel-agnostic so other
    channels (web chat, instagram, etc.) can land in the same inbox.
    """

    WHATSAPP = "whatsapp"


class ConversationStatus(StrEnum):
    """Lifecycle of a conversation as seen by the inbox.

    - OPEN: brand-new conversation, no automation has engaged yet.
    - BOT_ACTIVE: AI agent is auto-replying.
    - NEEDS_HUMAN: flagged for human handoff (guardrail, low confidence,
      explicit escalation, working hours, etc.).
    - CLOSED: terminal; resolved or archived.
    """

    OPEN = "open"
    BOT_ACTIVE = "bot_active"
    NEEDS_HUMAN = "needs_human"
    CLOSED = "closed"


class MessageDirection(StrEnum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class MessageStatus(StrEnum):
    """Mirrors the channel-level lifecycle so the inbox can render a
    single timeline regardless of which channel produced the message.
    """

    RECEIVED = "received"
    QUEUED = "queued"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"


class MessageType(StrEnum):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    DOCUMENT = "document"
    LOCATION = "location"
    INTERACTIVE = "interactive"
    UNKNOWN = "unknown"


@dataclass
class Conversation:
    id: uuid.UUID
    tenant_id: uuid.UUID
    channel: ConversationChannel
    customer_phone: str
    business_phone: str | None
    status: ConversationStatus
    bot_paused: bool
    last_message_at: datetime | None
    last_message_preview: str | None
    last_message_direction: MessageDirection | None
    assigned_user_id: uuid.UUID | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def is_closed(self) -> bool:
        return self.status is ConversationStatus.CLOSED


@dataclass
class Message:
    id: uuid.UUID
    tenant_id: uuid.UUID
    conversation_id: uuid.UUID
    channel: ConversationChannel
    direction: MessageDirection
    status: MessageStatus
    message_type: MessageType
    channel_message_id: str | None
    from_phone: str | None
    to_phone: str | None
    text_body: str | None
    raw_payload: dict[str, Any] = field(default_factory=dict)
    error_code: str | None = None
    error_message: str | None = None
    sent_by_user_id: uuid.UUID | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
