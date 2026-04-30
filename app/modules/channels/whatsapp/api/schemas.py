from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.channels.whatsapp.domain.entities import (
    MessageDirection,
    MessageStatus,
    MessageType,
)


class SendTextRequest(BaseModel):
    workspace_id: uuid.UUID
    to_phone: str = Field(..., min_length=5, max_length=32)
    body: str = Field(..., min_length=1, max_length=4096)


class WhatsAppMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID = Field(..., validation_alias="tenant_id")
    direction: MessageDirection
    status: MessageStatus
    message_type: MessageType
    wamid: str | None
    from_phone: str | None
    to_phone: str | None
    text_body: str | None
    error_code: str | None
    error_message: str | None
    created_at: datetime | None
    updated_at: datetime | None
