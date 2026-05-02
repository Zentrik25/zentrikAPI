from __future__ import annotations

import json
from typing import Any

from app.modules.channels.whatsapp.application.services.whatsapp_app_service import (
    WhatsAppAppService,
)
from app.modules.inbox.infrastructure.channel_event_sink import SqlInboxChannelEventSink
from app.shared.kernel.logging import get_logger
from app.shared.tasks.celery_app import celery_app, get_task_db, run_async

logger = get_logger(__name__)


@celery_app.task(name="whatsapp.process_webhook")
def process_webhook_payload(payload: dict[str, Any]) -> None:
    """Process a verified WhatsApp webhook payload in the background.

    Creates its own DB session, persists inbound messages, applies status
    updates, and mirrors events to the inbox — all off the webhook thread
    so Meta gets a fast 200 response.
    """

    async def _process() -> None:
        async for session in get_task_db():
            svc = WhatsAppAppService(session, event_sink=SqlInboxChannelEventSink(session))
            result = await svc.handle_inbound_webhook(
                payload if isinstance(payload, dict) else {}
            )
            logger.info(
                "whatsapp_celery_webhook_processed",
                received=result.received,
                duplicates=result.duplicates,
                statuses_applied=result.statuses_applied,
                statuses_unmatched=result.statuses_unmatched,
                parse_errors=result.parse_errors,
            )

    try:
        run_async(_process())
    except Exception:
        logger.exception("whatsapp_celery_task_failed")
        raise
