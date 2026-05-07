from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.channels.whatsapp.domain.entities import (
    MessageDirection,
    MessageStatus,
    MessageType,
    WhatsAppMessage,
)
from app.modules.channels.whatsapp.domain.messaging_gateway import (
    WhatsAppGatewayError,
    WhatsAppMessagingGateway,
)
from app.modules.channels.whatsapp.domain.repository import (
    WhatsAppConfigRepository,
    WhatsAppMessageRepository,
)
from app.modules.channels.whatsapp.domain.workspace_lookup import WorkspaceLookup
from app.shared.kernel.exceptions import (
    AppException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.shared.kernel.messaging_events import (
    ChannelMessageEventSink,
    NullChannelMessageEventSink,
)

WHATSAPP_CHANNEL = "whatsapp"


@dataclass
class SendTextMessageCommand:
    workspace_id: uuid.UUID
    actor_user_id: uuid.UUID
    to_phone: str
    body: str


class SendTextMessageHandler:
    def __init__(
        self,
        configs: WhatsAppConfigRepository,
        messages: WhatsAppMessageRepository,
        workspaces: WorkspaceLookup,
        gateway: WhatsAppMessagingGateway,
        event_sink: ChannelMessageEventSink | None = None,
    ) -> None:
        self._configs = configs
        self._messages = messages
        self._workspaces = workspaces
        self._gateway = gateway
        self._sink: ChannelMessageEventSink = (
            event_sink if event_sink is not None else NullChannelMessageEventSink()
        )

    async def handle(self, cmd: SendTextMessageCommand) -> WhatsAppMessage:
        workspace = await self._workspaces.find(cmd.workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")
        if workspace.is_archived:
            raise ValidationException(
                "Cannot send messages from an archived workspace"
            )
        if workspace.owner_user_id != cmd.actor_user_id:
            raise ForbiddenException(
                "Only the workspace owner can send messages"
            )

        config = await self._configs.find_by_workspace(cmd.workspace_id)
        if config is None:
            raise ValidationException(
                "Workspace has no WhatsApp configuration; complete onboarding first"
            )
        if not config.is_active():
            raise ValidationException("WhatsApp configuration is disabled")
        if not config.access_token_encrypted:
            raise ValidationException(
                "WhatsApp access token missing for workspace"
            )
        if not config.phone_number_id:
            raise ValidationException(
                "WhatsApp phone number missing for workspace"
            )

        # Persist QUEUED row first so we always have a record, even if the
        # outbound HTTP call crashes mid-flight.
        outbound = WhatsAppMessage(
            id=uuid.uuid4(),
            tenant_id=cmd.workspace_id,
            config_id=config.id,
            direction=MessageDirection.OUTBOUND,
            status=MessageStatus.QUEUED,
            message_type=MessageType.TEXT,
            wamid=None,
            from_phone=config.display_phone_number,
            to_phone=cmd.to_phone,
            text_body=cmd.body,
            raw_payload={},
        )
        saved = await self._messages.save_idempotent(outbound)
        if saved is None:
            raise AppException(
                "Failed to persist outbound message",
                status_code=500,
                error_code="persistence_error",
            )

        try:
            result = await self._gateway.send_text(
                access_token=config.access_token_encrypted,
                phone_number_id=config.phone_number_id,
                to_phone=cmd.to_phone,
                body=cmd.body,
            )
        except WhatsAppGatewayError as exc:
            stamped_failed = await self._messages.stamp_outbound_result(
                message_id=saved.id,
                wamid=None,
                status=MessageStatus.FAILED,
                error_code=exc.code,
                error_message=exc.message,
            )
            await self._sink.on_channel_outbound(
                tenant_id=cmd.workspace_id,
                channel=WHATSAPP_CHANNEL,
                customer_phone=cmd.to_phone,
                business_phone=config.display_phone_number,
                channel_message_id=None,
                text_body=cmd.body,
                message_type=MessageType.TEXT.value,
                status=MessageStatus.FAILED.value,
                raw_payload=(stamped_failed.raw_payload if stamped_failed else {}),
                error_code=exc.code,
                error_message=exc.message,
                sent_by_user_id=cmd.actor_user_id,
            )
            raise AppException(
                exc.message, status_code=502, error_code=exc.code
            ) from exc

        stamped = await self._messages.stamp_outbound_result(
            message_id=saved.id,
            wamid=result.wamid,
            status=MessageStatus.SENT,
            raw_response=result.raw_response,
        )
        await self._sink.on_channel_outbound(
            tenant_id=cmd.workspace_id,
            channel=WHATSAPP_CHANNEL,
            customer_phone=cmd.to_phone,
            business_phone=config.display_phone_number,
            channel_message_id=result.wamid,
            text_body=cmd.body,
            message_type=MessageType.TEXT.value,
            status=MessageStatus.SENT.value,
            raw_payload=result.raw_response or {},
            error_code=None,
            error_message=None,
            sent_by_user_id=cmd.actor_user_id,
        )
        return stamped or saved
