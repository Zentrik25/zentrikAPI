from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.channels.whatsapp.api.schemas import (
    SendTextRequest,
    WhatsAppMessageResponse,
)
from app.modules.channels.whatsapp.application.services.whatsapp_app_service import (
    WhatsAppAppService,
)
from app.modules.channels.whatsapp.domain.messaging_gateway import (
    WhatsAppMessagingGateway,
)
from app.modules.channels.whatsapp.domain.webhook_verifier import (
    verify_signature,
    verify_subscribe_challenge,
)
from app.modules.channels.whatsapp.infrastructure.http_messaging_gateway import (
    HttpWhatsAppMessagingGateway,
)
from app.modules.channels.whatsapp.infrastructure.stub_messaging_gateway import (
    StubWhatsAppMessagingGateway,
)
from app.modules.inbox.infrastructure.channel_event_sink import (
    SqlInboxChannelEventSink,
)
from app.shared.api.deps import get_current_user_id, get_db_session
from app.shared.api.errors import forbidden
from app.shared.api.responses import success_response
from app.shared.kernel.config import settings
from app.shared.kernel.logging import get_logger

router = APIRouter(prefix="/channels/whatsapp", tags=["WhatsApp"])

logger = get_logger(__name__)

_gateway_singleton: WhatsAppMessagingGateway | None = None


def _resolve_gateway() -> WhatsAppMessagingGateway:
    global _gateway_singleton
    if _gateway_singleton is None:
        if settings.meta_app_secret:
            _gateway_singleton = HttpWhatsAppMessagingGateway()
        else:
            _gateway_singleton = StubWhatsAppMessagingGateway()
    return _gateway_singleton


async def get_messaging_gateway() -> WhatsAppMessagingGateway:
    return _resolve_gateway()


@router.get("/webhook")
async def verify_webhook(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    """Meta subscription handshake. Echoes `hub.challenge` if the verify
    token matches, otherwise responds 403.
    """
    challenge = verify_subscribe_challenge(
        mode=hub_mode,
        token=hub_verify_token,
        challenge=hub_challenge,
        expected_token=settings.whatsapp_webhook_verify_token,
    )
    if challenge is None:
        raise forbidden("Webhook verification failed")
    return Response(content=challenge, media_type="text/plain")


@router.post("/webhook")
async def receive_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db_session),
):
    """Inbound message + status webhook from Meta.

    Always returns 200 quickly. The signature is verified against the raw
    body using `META_APP_SECRET`. Parsing and persistence errors are
    swallowed and logged so Meta does not pile up redelivery attempts.
    """
    raw = await request.body()

    if not verify_signature(
        raw_body=raw,
        signature_header=request.headers.get("x-hub-signature-256"),
        app_secret=settings.meta_app_secret,
    ):
        # Refusing the request itself is fine — Meta will surface the 403
        # in their delivery dashboard. We log for ops visibility.
        logger.warning("whatsapp_webhook_invalid_signature")
        raise forbidden("Invalid webhook signature")

    try:
        payload = json.loads(raw or b"{}")
    except json.JSONDecodeError:
        logger.warning("whatsapp_webhook_malformed_json", body_len=len(raw))
        return {"success": True, "message": "ignored"}

    from app.modules.admin.infrastructure.kill_switch import is_webhook_processing_enabled

    if not await is_webhook_processing_enabled(db):
        logger.info("whatsapp_webhook_skipped_kill_switch")
        return {"success": True, "message": "webhook processing disabled"}

    try:
        svc = WhatsAppAppService(db, event_sink=SqlInboxChannelEventSink(db))
        result = await svc.handle_inbound_webhook(
            payload if isinstance(payload, dict) else {}
        )
        logger.info(
            "whatsapp_webhook_processed",
            received=result.received,
            duplicates=result.duplicates,
            statuses_applied=result.statuses_applied,
            statuses_unmatched=result.statuses_unmatched,
            parse_errors=result.parse_errors,
        )
    except Exception:
        # Never let an internal error become a 5xx — Meta will retry.
        logger.exception("whatsapp_webhook_handler_error")

    return {"success": True}


@router.post("/send", status_code=status.HTTP_201_CREATED)
async def send_message(
    body: SendTextRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
    gateway: WhatsAppMessagingGateway = Depends(get_messaging_gateway),
):
    svc = WhatsAppAppService(
        db, gateway=gateway, event_sink=SqlInboxChannelEventSink(db)
    )
    message = await svc.send_text(
        workspace_id=body.workspace_id,
        actor_user_id=user_id,
        to_phone=body.to_phone,
        body=body.body,
    )
    return success_response(
        message="Message queued for delivery",
        data={"message": WhatsAppMessageResponse.model_validate(message)},
    )
