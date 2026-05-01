from __future__ import annotations

import uuid
from datetime import datetime
from typing import Protocol

from app.modules.inbox.domain.entities import (
    Conversation,
    ConversationChannel,
    ConversationStatus,
    Message,
    MessageDirection,
    MessageStatus,
)


class ConversationRepository(Protocol):
    async def find_by_id(
        self, *, tenant_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Conversation | None: ...

    async def find_by_customer(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: ConversationChannel,
        customer_phone: str,
    ) -> Conversation | None: ...

    async def get_or_create(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: ConversationChannel,
        customer_phone: str,
        business_phone: str | None,
    ) -> Conversation:
        """Return the existing conversation for this customer or create a
        new one in OPEN state. Must be safe under concurrent webhook
        deliveries (idempotent on the tenant_id+channel+customer_phone
        unique key).
        """
        ...

    async def list_for_tenant(
        self,
        *,
        tenant_id: uuid.UUID,
        status: ConversationStatus | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Conversation], int]: ...

    async def update_last_message(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        last_message_at: datetime,
        last_message_preview: str | None,
        last_message_direction: MessageDirection,
    ) -> Conversation | None: ...

    async def update_status(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        status: ConversationStatus,
    ) -> Conversation | None: ...

    async def set_bot_paused(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        bot_paused: bool,
    ) -> Conversation | None: ...


class MessageRepository(Protocol):
    async def save_idempotent(self, message: Message) -> Message | None:
        """Insert if (tenant_id, channel, channel_message_id) doesn't already
        exist. Messages without a channel_message_id (e.g. queued outbound
        before the gateway returns) always insert.
        """
        ...

    async def list_for_conversation(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        limit: int,
        offset: int,
    ) -> tuple[list[Message], int]: ...

    async def find_by_channel_id(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: ConversationChannel,
        channel_message_id: str,
    ) -> Message | None: ...

    async def update_status_by_channel_id(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: ConversationChannel,
        channel_message_id: str,
        status: MessageStatus,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> bool:
        """Apply a delivery/read/failure status update from the channel
        provider. Returns True if a row was updated.
        """
        ...
