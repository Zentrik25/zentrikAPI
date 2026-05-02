"""Composite event-sink adapter that fans out channel events to the
inbox AND triggers the auto-reply pipeline for inbound messages.

Wire this in place of the bare ``SqlInboxChannelEventSink`` when the
auto-reply feature is enabled.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.agents.application.services.reply_pipeline import AutoReplyPipeline
from app.modules.inbox.infrastructure.channel_event_sink import (
    SqlInboxChannelEventSink,
)
from app.shared.clients.llm_client import LLMProviderClient
from app.shared.kernel.logging import get_logger

logger = get_logger(__name__)


class AutoReplyChannelEventSink:
    """Wraps the inbox event sink and fires the auto-reply pipeline.

    Inbound flow:
    1. Write to inbox (conversation + message) via the inner sink.
    2. Fire the auto-reply pipeline as a background task.

    Outbound and status-update events pass through to the inbox sink
    without triggering auto-reply.

    The pipeline runs in a **new** DB session obtained from the factory
    so it is fully independent of the webhook's request-scoped session.
    Failures in the pipeline are logged but never raised — the webhook
    must always return 200.

    Usage in the WhatsApp router::

        inbox_sink = SqlInboxChannelEventSink(db)
        auto_sink = AutoReplyChannelEventSink(
            inbox_sink=inbox_sink,
            session_factory=session_factory,
            llm_client=llm_client,
            send_outbound=my_send_fn,
        )
    """

    def __init__(
        self,
        *,
        inbox_sink: SqlInboxChannelEventSink,
        session_factory: async_sessionmaker[AsyncSession],
        llm_client: LLMProviderClient | None = None,
        send_outbound: Any = None,
    ) -> None:
        self._inbox = inbox_sink
        self._session_factory = session_factory
        self._llm = llm_client
        self._send = send_outbound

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
        # Step 1: Always write to inbox first.
        await self._inbox.on_channel_inbound(
            tenant_id=tenant_id,
            channel=channel,
            customer_phone=customer_phone,
            business_phone=business_phone,
            channel_message_id=channel_message_id,
            text_body=text_body,
            message_type=message_type,
            raw_payload=raw_payload,
        )

        # Step 2: Fire auto-reply for text messages (skip media, locations, etc.).
        if message_type not in ("text", "interactive"):
            return
        if not text_body or not text_body.strip():
            return
        if not business_phone:
            logger.warning(
                "auto_reply_skip_no_business_phone",
                tenant_id=str(tenant_id),
                customer_phone=customer_phone[-4:],
            )
            return

        # Fire-and-forget in a background task with its own DB session.
        asyncio.create_task(
            self._run_pipeline(
                tenant_id=tenant_id,
                customer_phone=customer_phone,
                business_phone=business_phone,
                inbound_text=text_body,
            )
        )

    async def on_channel_outbound(self, **kwargs: Any) -> None:
        # Pass through — no auto-reply on outbound events.
        await self._inbox.on_channel_outbound(**kwargs)

    async def on_channel_status_update(self, **kwargs: Any) -> None:
        # Pass through — no auto-reply on status updates.
        await self._inbox.on_channel_status_update(**kwargs)

    async def _run_pipeline(
        self,
        *,
        tenant_id: uuid.UUID,
        customer_phone: str,
        business_phone: str,
        inbound_text: str,
    ) -> None:
        """Run the auto-reply pipeline in a dedicated DB session."""
        try:
            async with self._session_factory() as session:
                pipeline = AutoReplyPipeline(
                    session,
                    llm_client=self._llm,
                    send_outbound=self._send,
                )
                result = await pipeline.run(
                    tenant_id=tenant_id,
                    customer_phone=customer_phone,
                    business_phone=business_phone,
                    inbound_text=inbound_text,
                )
                await session.commit()
                logger.info(
                    "auto_reply_pipeline_result",
                    tenant_id=str(tenant_id),
                    action=result.action,
                    reason=result.reason,
                    flags=result.flags,
                )
        except Exception:
            logger.exception(
                "auto_reply_pipeline_crash",
                tenant_id=str(tenant_id),
                customer_phone=customer_phone[-4:],
            )
