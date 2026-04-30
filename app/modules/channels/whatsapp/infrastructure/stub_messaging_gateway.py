from __future__ import annotations

from app.modules.channels.whatsapp.domain.messaging_gateway import (
    SendTextResult,
    WhatsAppGatewayError,
)


class StubWhatsAppMessagingGateway:
    """Default gateway used when META_APP_SECRET is not configured.

    Always raises so production never silently 'succeeds' against fake data.
    The application service can swap in HttpWhatsAppMessagingGateway when
    real credentials are present.
    """

    async def send_text(
        self,
        *,
        access_token: str,
        phone_number_id: str,
        to_phone: str,
        body: str,
    ) -> SendTextResult:
        raise WhatsAppGatewayError(
            code="whatsapp_not_configured",
            message=(
                "WhatsApp messaging gateway is not configured. Wire "
                "HttpWhatsAppMessagingGateway with valid Meta credentials."
            ),
        )
