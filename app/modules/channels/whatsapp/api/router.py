from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.channels.whatsapp.api.schemas import (
    DisconnectWhatsAppConfigRequest,
    SendTextRequest,
    WhatsAppConfigResponse,
    WhatsAppMessageResponse,
    WhatsAppOAuthUrlResponse,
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
from app.modules.channels.whatsapp.infrastructure.models import WhatsAppConfigModel
from app.modules.inbox.infrastructure.channel_event_sink import (
    SqlInboxChannelEventSink,
)
from app.modules.onboarding.application.services.onboarding_app_service import (
    OnboardingAppService,
)
from app.modules.onboarding.domain.meta_gateway import MetaGateway
from app.modules.onboarding.api.router import get_meta_gateway
from app.modules.tenants.infrastructure.models import WorkspaceModel
from app.shared.api.deps import get_current_user_id, get_db_session
from app.shared.api.errors import forbidden, not_found, unprocessable
from app.shared.api.responses import success_response
from app.shared.clients.meta import build_oauth_url, revoke_access_token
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


def _webhook_status(config: WhatsAppConfigModel) -> str:
    return "healthy" if config.status == "active" else "unknown"


def _config_response(config: WhatsAppConfigModel) -> dict:
    return WhatsAppConfigResponse(
        waba_id=config.waba_id,
        phone_number_id=config.phone_number_id,
        display_phone_number=config.display_phone_number,
        status=config.status,
        business_id=config.business_id,
        webhook_status=_webhook_status(config),
        created_at=config.created_at,
    ).model_dump()


async def _get_current_workspace_id(
    db: AsyncSession, user_id: uuid.UUID
) -> uuid.UUID:
    result = await db.execute(
        select(WorkspaceModel.id)
        .where(WorkspaceModel.owner_user_id == user_id)
        .order_by(WorkspaceModel.created_at.asc())
        .limit(1)
    )
    workspace_id = result.scalar_one_or_none()
    if workspace_id is None:
        raise not_found("Workspace not found")
    return workspace_id


async def _get_current_config(
    db: AsyncSession, user_id: uuid.UUID
) -> WhatsAppConfigModel:
    result = await db.execute(
        select(WhatsAppConfigModel)
        .join(WorkspaceModel, WorkspaceModel.id == WhatsAppConfigModel.tenant_id)
        .where(WorkspaceModel.owner_user_id == user_id)
        .order_by(WhatsAppConfigModel.created_at.desc())
        .limit(1)
    )
    config = result.scalar_one_or_none()
    if config is None:
        raise not_found("WhatsApp config not found")
    return config


@router.get("/config")
async def get_config(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    config = await _get_current_config(db, user_id)
    return success_response(
        message="WhatsApp config retrieved",
        data=_config_response(config),
    )


@router.delete("/config")
async def disconnect_config(
    body: DisconnectWhatsAppConfigRequest,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
):
    if body.confirm is not True:
        raise unprocessable("Confirmation is required")

    config = await _get_current_config(db, user_id)
    token = config.access_token_encrypted
    if token:
        try:
            await revoke_access_token(access_token=token)
        except Exception:
            logger.exception(
                "whatsapp_config_token_revoke_failed",
                config_id=str(config.id),
            )

    await db.execute(
        update(WhatsAppConfigModel)
        .where(WhatsAppConfigModel.id == config.id)
        .values(
            status="disabled",
            phone_number_id=None,
            access_token_encrypted=None,
        )
    )
    await db.flush()

    return success_response(
        message="WhatsApp config disconnected",
        data=None,
    )


@router.get("/oauth-url")
async def get_oauth_url(
    redirect_uri: str = Query(..., min_length=1, max_length=512),
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db_session),
    meta: MetaGateway = Depends(get_meta_gateway),
):
    workspace_id = await _get_current_workspace_id(db, user_id)
    svc = OnboardingAppService(db, meta_gateway=meta)
    session = await svc.start(workspace_id=workspace_id, actor_user_id=user_id)
    try:
        url = build_oauth_url(
            state_token=session.state_token,
            redirect_uri=redirect_uri,
        )
    except Exception:
        raise not_found("Meta OAuth is not configured")

    return success_response(
        message="WhatsApp OAuth URL generated",
        data=WhatsAppOAuthUrlResponse(url=url).model_dump(),
    )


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
