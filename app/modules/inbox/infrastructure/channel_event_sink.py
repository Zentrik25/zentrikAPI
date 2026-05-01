from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inbox.application.commands.record_message import (
    RecordInboundCommand,
    RecordMessageHandler,
    RecordOutboundCommand,
)
from app.modules.inbox.domain.entities import (
    ConversationChannel,
    MessageStatus,
    MessageType,
)
from app.modules.inbox.infrastructure.repository import (
    SqlConversationRepository,
    SqlMessageRepository,
)
from app.shared.kernel.logging import get_logger

logger = get_logger(__name__)


def _coerce_channel(value: str) -> ConversationChannel:
    try:
        return ConversationChannel(value)
    except ValueError:
        # Unknown channel — refuse to silently relabel as whatsapp.
        raise


def _coerce_message_type(value: str) -> MessageType:
    try:
        return MessageType(value)
    except ValueError:
        return MessageType.UNKNOWN


def _coerce_status(value: str) -> MessageStatus:
    try:
        return MessageStatus(value)
    except ValueError:
        return MessageStatus.RECEIVED


class SqlInboxChannelEventSink:
    """Adapter that turns generic channel events into inbox writes.

    Operates in fail-open mode: any error is logged but never raised, so
    the channel module's webhook contract (always 200, never 5xx) is
    preserved even if the inbox write fails.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        conversations = SqlConversationRepository(session)
        self._messages = SqlMessageRepository(session)
        self._recorder = RecordMessageHandler(conversations, self._messages)

    async def on_channel_inbound(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: str,
        customer_phone: str,
        business_phone: str | None,
        channel_message_id: str | None,
        text_body: str | None,
        message_type: str,
        raw_payload: dict[str, Any],
    ) -> None:
        try:
            await self._recorder.record_inbound(
                RecordInboundCommand(
                    tenant_id=tenant_id,
                    channel=_coerce_channel(channel),
                    customer_phone=customer_phone,
                    business_phone=business_phone,
                    text_body=text_body,
                    message_type=_coerce_message_type(message_type),
                    channel_message_id=channel_message_id,
                    raw_payload=raw_payload,
                )
            )
        except Exception:
            logger.exception(
                "inbox_channel_event_inbound_failed",
                tenant_id=str(tenant_id),
                channel=channel,
                channel_message_id=channel_message_id,
            )

    async def on_channel_outbound(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: str,
        customer_phone: str,
        business_phone: str | None,
        channel_message_id: str | None,
        text_body: str | None,
        message_type: str,
        status: str,
        raw_payload: dict[str, Any],
        error_code: str | None,
        error_message: str | None,
        sent_by_user_id: uuid.UUID | None,
    ) -> None:
        try:
            await self._recorder.record_outbound(
                RecordOutboundCommand(
                    tenant_id=tenant_id,
                    channel=_coerce_channel(channel),
                    customer_phone=customer_phone,
                    business_phone=business_phone,
                    text_body=text_body,
                    message_type=_coerce_message_type(message_type),
                    channel_message_id=channel_message_id,
                    status=_coerce_status(status),
                    raw_payload=raw_payload,
                    error_code=error_code,
                    error_message=error_message,
                    sent_by_user_id=sent_by_user_id,
                )
            )
        except Exception:
            logger.exception(
                "inbox_channel_event_outbound_failed",
                tenant_id=str(tenant_id),
                channel=channel,
                channel_message_id=channel_message_id,
            )

    async def on_channel_status_update(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: str,
        channel_message_id: str,
        status: str,
        error_code: str | None,
        error_message: str | None,
    ) -> None:
        try:
            await self._messages.update_status_by_channel_id(
                tenant_id=tenant_id,
                channel=_coerce_channel(channel),
                channel_message_id=channel_message_id,
                status=_coerce_status(status),
                error_code=error_code,
                error_message=error_message,
            )
        except Exception:
            logger.exception(
                "inbox_channel_event_status_failed",
                tenant_id=str(tenant_id),
                channel=channel,
                channel_message_id=channel_message_id,
            )
