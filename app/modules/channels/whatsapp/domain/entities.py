from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class WhatsAppConfigStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


class MessageDirection(StrEnum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class MessageStatus(StrEnum):
    """Message lifecycle.

    For inbound messages we land at RECEIVED and stay there until a worker
    processes the message (out of scope for this module).

    For outbound messages we transition QUEUED → SENT → DELIVERED → READ,
    or to FAILED at any point.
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
class WhatsAppConfig:
    id: uuid.UUID
    tenant_id: uuid.UUID
    waba_id: str
    phone_number_id: str | None
    display_phone_number: str | None
    business_id: str | None
    access_token_encrypted: str | None
    status: WhatsAppConfigStatus
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def is_active(self) -> bool:
        return self.status is WhatsAppConfigStatus.ACTIVE


@dataclass
class WhatsAppMessage:
    id: uuid.UUID
    tenant_id: uuid.UUID
    config_id: uuid.UUID
    direction: MessageDirection
    status: MessageStatus
    message_type: MessageType
    wamid: str | None  # Meta's message id; nullable until we get it back on send
    from_phone: str | None
    to_phone: str | None
    text_body: str | None
    raw_payload: dict[str, Any] = field(default_factory=dict)
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
