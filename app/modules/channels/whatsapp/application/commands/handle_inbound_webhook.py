from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from app.modules.channels.whatsapp.domain.entities import (
    MessageDirection,
    MessageStatus,
    WhatsAppConfig,
    WhatsAppMessage,
)
from app.modules.channels.whatsapp.domain.payload_parser import (
    ParsedInboundMessage,
    ParsedStatusUpdate,
    parse_inbound_payload,
)
from app.modules.channels.whatsapp.domain.repository import (
    WhatsAppConfigRepository,
    WhatsAppMessageRepository,
)
from app.shared.kernel.logging import get_logger
from app.shared.kernel.messaging_events import (
    ChannelMessageEventSink,
    NullChannelMessageEventSink,
)

WHATSAPP_CHANNEL = "whatsapp"

logger = get_logger(__name__)


@dataclass(frozen=True)
class HandleInboundResult:
    received: int
    duplicates: int
    statuses_applied: int
    statuses_unmatched: int
    parse_errors: int


class HandleInboundWebhookHandler:
    """Persists every inbound message and status update from a Meta webhook
    POST. This handler does NOT trigger AI replies — a separate worker
    (out of scope for this module) consumes received messages from the
    table. The webhook route always returns 200.
    """

    def __init__(
        self,
        configs: WhatsAppConfigRepository,
        messages: WhatsAppMessageRepository,
        event_sink: ChannelMessageEventSink | None = None,
    ) -> None:
        self._configs = configs
        self._messages = messages
        self._sink: ChannelMessageEventSink = (
            event_sink if event_sink is not None else NullChannelMessageEventSink()
        )

    async def handle(self, payload: dict[str, Any]) -> HandleInboundResult:
        parsed = parse_inbound_payload(payload)

        received = duplicates = applied = unmatched = 0

        for inbound in parsed.messages:
            saved, config = await self._persist_inbound(inbound)
            if saved is None:
                duplicates += 1
            else:
                received += 1
                if config is not None:
                    await self._sink.on_channel_inbound(
                        tenant_id=saved.tenant_id,
                        channel=WHATSAPP_CHANNEL,
                        customer_phone=saved.from_phone or "",
                        business_phone=config.display_phone_number,
                        channel_message_id=saved.wamid,
                        text_body=saved.text_body,
                        message_type=saved.message_type.value,
                        raw_payload=saved.raw_payload,
                    )

        for status in parsed.statuses:
            if await self._apply_status(status):
                applied += 1
            else:
                unmatched += 1

        return HandleInboundResult(
            received=received,
            duplicates=duplicates,
            statuses_applied=applied,
            statuses_unmatched=unmatched,
            parse_errors=len(parsed.parse_errors),
        )

    async def _persist_inbound(
        self, inbound: ParsedInboundMessage
    ) -> tuple[WhatsAppMessage | None, WhatsAppConfig | None]:
        config = await self._configs.find_by_phone_number_id(
            inbound.phone_number_id
        )
        if config is None:
            # Drop messages addressed to a phone number we don't manage.
            logger.info(
                "whatsapp_webhook_unknown_phone_number_id",
                phone_number_id=inbound.phone_number_id,
                wamid=inbound.wamid,
            )
            return None, None

        message = WhatsAppMessage(
            id=uuid.uuid4(),
            tenant_id=config.tenant_id,
            config_id=config.id,
            direction=MessageDirection.INBOUND,
            status=MessageStatus.RECEIVED,
            message_type=inbound.message_type,
            wamid=inbound.wamid,
            from_phone=inbound.from_phone,
            to_phone=config.display_phone_number,
            text_body=inbound.text_body,
            raw_payload=inbound.raw,
        )
        saved = await self._messages.save_idempotent(message)
        return saved, config

    async def _apply_status(self, status: ParsedStatusUpdate) -> bool:
        tenant_id = await self._messages.find_tenant_by_wamid(status.wamid)
        if tenant_id is None:
            return False
        updated = await self._messages.update_status_by_wamid(
            tenant_id=tenant_id,
            wamid=status.wamid,
            status=status.status,
            error_code=status.error_code,
            error_message=status.error_message,
        )
        if updated:
            await self._sink.on_channel_status_update(
                tenant_id=tenant_id,
                channel=WHATSAPP_CHANNEL,
                channel_message_id=status.wamid,
                status=status.status.value,
                error_code=status.error_code,
                error_message=status.error_message,
            )
        return updated
