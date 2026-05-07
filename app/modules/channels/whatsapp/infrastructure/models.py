from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import (
    JSON,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.channels.whatsapp.domain.entities import (
    MessageDirection,
    MessageStatus,
    MessageType,
    WhatsAppConfigStatus,
)
from app.shared.db.base import Base, TenantMixin, TimestampMixin


class WhatsAppConfigModel(Base, TimestampMixin, TenantMixin):
    """Per-workspace WhatsApp Business integration credentials.

    Established when onboarding completes. One row per workspace; no
    multi-number support yet (extend with a separate `whatsapp_phone_numbers`
    table later if needed).
    """

    __tablename__ = "whatsapp_configs"
    __table_args__ = (
        UniqueConstraint("tenant_id", name="uq_whatsapp_configs_tenant_id"),
    )

    waba_id: Mapped[str] = mapped_column(String(64), nullable=False)
    phone_number_id: Mapped[str | None] = mapped_column(
        String(64), unique=True, index=True, nullable=True
    )
    display_phone_number: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    business_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    access_token_encrypted: Mapped[str | None] = mapped_column(
        String(2048), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default=WhatsAppConfigStatus.ACTIVE.value,
        nullable=False,
    )


class WhatsAppMessageModel(Base, TimestampMixin, TenantMixin):
    """Inbound and outbound WhatsApp messages.

    The (tenant_id, wamid) unique constraint provides idempotency for
    webhook redeliveries — Meta sends the same `wamid` again on retry.
    """

    __tablename__ = "whatsapp_messages"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "wamid", name="uq_whatsapp_messages_tenant_wamid"
        ),
    )

    config_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("whatsapp_configs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    direction: Mapped[str] = mapped_column(
        String(16), nullable=False, default=MessageDirection.INBOUND.value
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=MessageStatus.RECEIVED.value, index=True
    )
    message_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default=MessageType.TEXT.value
    )
    wamid: Mapped[str | None] = mapped_column(
        String(128), nullable=True, index=True
    )
    from_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    text_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(512), nullable=True)
