from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.inbox.domain.entities import (
    ConversationChannel,
    ConversationStatus,
    MessageDirection,
    MessageStatus,
    MessageType,
)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID = Field(..., validation_alias="tenant_id")
    channel: ConversationChannel
    customer_phone: str
    business_phone: str | None
    status: ConversationStatus
    bot_paused: bool
    last_message_at: datetime | None
    last_message_preview: str | None
    last_message_direction: MessageDirection | None
    assigned_user_id: uuid.UUID | None
    created_at: datetime | None
    updated_at: datetime | None


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID = Field(..., validation_alias="tenant_id")
    conversation_id: uuid.UUID
    channel: ConversationChannel
    direction: MessageDirection
    status: MessageStatus
    message_type: MessageType
    channel_message_id: str | None
    from_phone: str | None
    to_phone: str | None
    text_body: str | None
    error_code: str | None
    error_message: str | None
    sent_by_user_id: uuid.UUID | None
    created_at: datetime | None
    updated_at: datetime | None


class PaginationMeta(BaseModel):
    total: int
    limit: int
    offset: int


class ConversationListResponse(BaseModel):
    items: list[ConversationResponse]
    meta: PaginationMeta


class MessageListResponse(BaseModel):
    items: list[MessageResponse]
    meta: PaginationMeta


class UpdateConversationStatusRequest(BaseModel):
    status: ConversationStatus


class UpdateBotPausedRequest(BaseModel):
    bot_paused: bool
