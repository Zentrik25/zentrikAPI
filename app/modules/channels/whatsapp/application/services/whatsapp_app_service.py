from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.channels.whatsapp.application.commands.handle_inbound_webhook import (
    HandleInboundResult,
    HandleInboundWebhookHandler,
)
from app.modules.channels.whatsapp.application.commands.send_text_message import (
    SendTextMessageCommand,
    SendTextMessageHandler,
)
from app.modules.channels.whatsapp.domain.entities import WhatsAppMessage
from app.modules.channels.whatsapp.domain.messaging_gateway import (
    WhatsAppMessagingGateway,
)
from app.modules.channels.whatsapp.infrastructure.repository import (
    SqlWhatsAppConfigRepository,
    SqlWhatsAppMessageRepository,
)
from app.modules.channels.whatsapp.infrastructure.stub_messaging_gateway import (
    StubWhatsAppMessagingGateway,
)
from app.modules.channels.whatsapp.infrastructure.workspace_lookup import (
    SqlWorkspaceLookup,
)


class WhatsAppAppService:
    """Composition root for the WhatsApp channel module.

    The messaging gateway is injectable so tests (and a future production
    adapter wired with real Meta credentials) can swap implementations
    without touching this class.
    """

    def __init__(
        self,
        session: AsyncSession,
        gateway: WhatsAppMessagingGateway | None = None,
    ) -> None:
        configs = SqlWhatsAppConfigRepository(session)
        messages = SqlWhatsAppMessageRepository(session)
        workspaces = SqlWorkspaceLookup(session)
        messaging: WhatsAppMessagingGateway = gateway or StubWhatsAppMessagingGateway()

        self._inbound = HandleInboundWebhookHandler(configs, messages)
        self._send = SendTextMessageHandler(
            configs, messages, workspaces, messaging
        )

    async def handle_inbound_webhook(
        self, payload: dict[str, Any]
    ) -> HandleInboundResult:
        return await self._inbound.handle(payload)

    async def send_text(
        self,
        *,
        workspace_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        to_phone: str,
        body: str,
    ) -> WhatsAppMessage:
        cmd = SendTextMessageCommand(
            workspace_id=workspace_id,
            actor_user_id=actor_user_id,
            to_phone=to_phone,
            body=body,
        )
        return await self._send.handle(cmd)
