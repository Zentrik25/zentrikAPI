from __future__ import annotations

import uuid
from typing import Any, Protocol


class ChannelMessageEventSink(Protocol):
    """Cross-module port for channel modules (whatsapp, future SMS, web
    chat, etc.) to publish inbound/outbound/status events to whichever
    consumer needs them — today the inbox module's canonical
    conversation+message store.

    All arguments are primitives so the channel module never has to
    import the consumer's domain types and the consumer never has to
    import channel-specific types. Status and message-type values are
    the lowercase string forms of the relevant StrEnums.

    Implementations MUST be fail-soft: a sink raising must not break
    the channel module's own contract (the WhatsApp webhook must still
    return 200). Adapters log and swallow.
    """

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
    ) -> None: ...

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
    ) -> None: ...

    async def on_channel_status_update(
        self,
        *,
        tenant_id: uuid.UUID,
        channel: str,
        channel_message_id: str,
        status: str,
        error_code: str | None,
        error_message: str | None,
    ) -> None: ...


class NullChannelMessageEventSink:
    """Default no-op sink. Used when no consumer is wired in (e.g. unit
    tests of the channel module that don't care about the inbox).
    """

    async def on_channel_inbound(self, **_: Any) -> None:
        return None

    async def on_channel_outbound(self, **_: Any) -> None:
        return None

    async def on_channel_status_update(self, **_: Any) -> None:
        return None
