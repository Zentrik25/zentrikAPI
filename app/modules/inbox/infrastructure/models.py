from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.inbox.domain.entities import (
    ConversationChannel,
    ConversationStatus,
    MessageDirection,
    MessageStatus,
    MessageType,
)
from app.shared.db.base import Base, TenantMixin, TimestampMixin


class ConversationModel(Base, TimestampMixin, TenantMixin):
    """A canonical, channel-agnostic conversation between a workspace and
    one customer endpoint (today: a phone number on WhatsApp).

    The (tenant_id, channel, customer_phone) unique key is what makes
    `get_or_create` safe under concurrent inbound webhooks.
    """

    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "channel",
            "customer_phone",
            name="uq_conversations_tenant_channel_phone",
        ),
        Index(
            "ix_conversations_tenant_status_last_msg",
            "tenant_id",
            "status",
            "last_message_at",
        ),
    )

    channel: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ConversationChannel.WHATSAPP.value,
    )
    customer_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    business_phone: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ConversationStatus.OPEN.value,
        index=True,
    )
    bot_paused: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    last_message_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )
    last_message_preview: Mapped[str | None] = mapped_column(
        String(280), nullable=True, default=None
    )
    last_message_direction: Mapped[str | None] = mapped_column(
        String(16), nullable=True, default=None
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        default=None,
        index=True,
    )


class MessageModel(Base, TimestampMixin, TenantMixin):
    """One message in a conversation. Both inbound and outbound messages
    land here so the inbox can render a single timeline.

    `raw_payload` stores the verbatim provider payload (Meta webhook
    body for inbound, Meta send response for outbound) so we never lose
    information that wasn't projected onto a typed column.
    """

    __tablename__ = "inbox_messages"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "channel",
            "channel_message_id",
            name="uq_inbox_messages_tenant_channel_msgid",
        ),
        Index(
            "ix_inbox_messages_conversation_created",
            "conversation_id",
            "created_at",
        ),
    )

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    channel: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ConversationChannel.WHATSAPP.value,
    )
    direction: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=MessageDirection.INBOUND.value,
    )
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=MessageStatus.RECEIVED.value,
    )
    message_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=MessageType.TEXT.value,
    )
    channel_message_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    from_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    text_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(
        String(512), nullable=True
    )
    sent_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        default=None,
    )
