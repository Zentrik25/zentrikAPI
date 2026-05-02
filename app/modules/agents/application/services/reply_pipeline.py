"""Complete WhatsApp inbound → AI → outbound auto-reply pipeline.

Orchestrates all 18 steps described in the auto-reply architecture.
The pipeline is designed to be called from a background task after the
inbox has persisted the inbound message — the webhook must return 200
before this runs.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agents.application.services.escalation_engine import (
    ConversationState,
    EscalationEngine,
    GuardrailAction,
    GuardrailResult,
)
from app.modules.agents.application.services.guardrail_engine import (
    GuardrailContext,
    GuardrailEngine,
)
from app.modules.agents.application.services.memory_builder import MemoryBuilder
from app.modules.agents.application.services.prompt_builder import PromptBuilder
from app.modules.agents.domain.entities import Agent
from app.modules.agents.infrastructure.repository import SqlAgentRepository
from app.modules.inbox.domain.entities import ConversationChannel, ConversationStatus
from app.modules.inbox.infrastructure.repository import (
    SqlConversationRepository,
    SqlMessageRepository,
)
from app.modules.knowledge.domain.entities import KnowledgeEntry
from app.modules.knowledge.infrastructure.repository import SqlKnowledgeRepository
from app.shared.clients.llm_client import (
    LLMProviderClient,
    LLMRequest,
    TokenUsage,
    get_llm_client,
)
from app.shared.kernel.logging import get_logger

logger = get_logger(__name__)

# ── Public types ──────────────────────────────────────────────────────


@dataclass
class PipelineResult:
    """Outcome of a single auto-reply pipeline execution."""

    action: str  # sent_reply | fallback | handoff | skipped | error
    outbound_text: str | None
    outbound_wamid: str | None
    reason: str
    flags: list[str] = field(default_factory=list)
    usage: TokenUsage | None = None

    @classmethod
    def skipped(cls, reason: str) -> PipelineResult:
        return cls(action="skipped", outbound_text=None, outbound_wamid=None, reason=reason)

    @classmethod
    def sent(cls, text: str, wamid: str | None, usage: TokenUsage | None = None) -> PipelineResult:
        return cls(action="sent_reply", outbound_text=text, outbound_wamid=wamid, reason="OK", usage=usage)

    @classmethod
    def fallback(cls, text: str, reason: str, flags: list[str] | None = None) -> PipelineResult:
        return cls(action="fallback", outbound_text=text, outbound_wamid=None, reason=reason, flags=flags or [])

    @classmethod
    def handoff(cls, text: str, reason: str, flags: list[str] | None = None) -> PipelineResult:
        return cls(action="handoff", outbound_text=text, outbound_wamid=None, reason=reason, flags=flags or [])

    @classmethod
    def error(cls, reason: str) -> PipelineResult:
        return cls(action="error", outbound_text=None, outbound_wamid=None, reason=reason)


# Outbound sender signature: (tenant_id, to_phone, text) → wamid or None.
OutboundSender = Callable[[uuid.UUID, str, str], Awaitable[str | None]]


# ── Pipeline ──────────────────────────────────────────────────────────


class AutoReplyPipeline:
    """Orchestrates the complete auto-reply flow for one inbound message.

    Steps:
    1.  Load agent config
    2.  Check agent active + auto_reply_enabled
    3.  Get conversation + check not paused / not closed / not already handed-off
    4.  Load relevant knowledge
    5.  Build conversation memory
    6.  Build prompt
    7.  Generate AI reply via LLM
    8.  Apply guardrails
    9.  Apply escalation engine
    10. Determine final reply + action
    11. Send outbound WhatsApp message
    12. Store outbound message in inbox
    13. Update conversation status + last_message
    14. Record usage (placeholder)

    The pipeline is **fail-soft**: any unhandled exception is caught,
    logged, and converted to an ``error`` result so the background task
    never crashes.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        llm_client: LLMProviderClient | None = None,
        send_outbound: OutboundSender | None = None,
    ) -> None:
        self._session = session
        self._agents = SqlAgentRepository(session)
        self._knowledge = SqlKnowledgeRepository(session)
        self._conversations = SqlConversationRepository(session)
        self._messages = SqlMessageRepository(session)
        self._prompt_builder = PromptBuilder()
        self._guardrail = GuardrailEngine()
        self._escalation = EscalationEngine()
        self._llm = llm_client
        self._send = send_outbound

    # ── Public entry point ───────────────────────────────────────────

    async def run(
        self,
        *,
        tenant_id: uuid.UUID,
        customer_phone: str,
        business_phone: str,
        inbound_text: str,
    ) -> PipelineResult:
        if not inbound_text or not inbound_text.strip():
            return PipelineResult.skipped("Empty inbound message text")

        try:
            return await self._run(tenant_id, customer_phone, business_phone, inbound_text.strip())
        except Exception:
            logger.exception(
                "auto_reply_pipeline_unhandled_error",
                tenant_id=str(tenant_id),
                customer_phone=customer_phone[-4:],
            )
            return PipelineResult.error("Unhandled pipeline exception")

    async def _run(
        self,
        tenant_id: uuid.UUID,
        customer_phone: str,
        business_phone: str,
        inbound_text: str,
    ) -> PipelineResult:
        # ── Step 1 & 2: Load agent, check active ────────────────────
        agent = await self._agents.find_default_for_tenant(tenant_id)
        if agent is None:
            return PipelineResult.skipped("No agent configured for workspace")
        if not agent.is_active():
            return PipelineResult.skipped("Agent is disabled")
        if not agent.auto_reply_enabled:
            return PipelineResult.skipped("auto_reply_enabled is False")

        # ── Step 3: Get conversation, check state ───────────────────
        conv = await self._conversations.find_by_customer(
            tenant_id=tenant_id,
            channel=ConversationChannel.WHATSAPP,
            customer_phone=customer_phone,
        )
        if conv is None:
            return PipelineResult.skipped("No conversation found — should not happen")
        if conv.is_closed():
            return PipelineResult.skipped("Conversation is closed")
        if conv.bot_paused:
            return PipelineResult.skipped("Conversation bot is paused")
        if conv.status == ConversationStatus.NEEDS_HUMAN:
            return PipelineResult.skipped("Conversation awaiting human")

        # ── Step 4: Load relevant knowledge ─────────────────────────
        knowledge = await self._knowledge.get_relevant(
            tenant_id, inbound_text, limit=5
        )

        # ── Step 5: Build conversation memory ───────────────────────
        memory_builder = MemoryBuilder(self._session)
        memory = await memory_builder.build(
            tenant_id=tenant_id,
            conversation_id=conv.id,
            customer_phone=customer_phone,
            current_message=inbound_text,
        )

        # ── Step 6: Build prompt ────────────────────────────────────
        assembled = await self._prompt_builder.build(
            agent=agent,
            knowledge=knowledge,
            memory=memory,
            current_message=inbound_text,
        )
        if not assembled.system and not assembled.messages:
            return PipelineResult.skipped("Prompt builder returned empty prompt")

        # ── Step 7: Generate AI reply ───────────────────────────────
        ai_reply_text, usage = await self._call_llm(agent, assembled)
        if ai_reply_text is None:
            # LLM unavailable — fallback.
            return PipelineResult.fallback(
                text=agent.fallback_message,
                reason="LLM unavailable or returned empty response",
            )

        # ── Step 8: Apply guardrails ─────────────────────────────────
        guardrail_ctx = GuardrailContext(
            agent=agent,
            customer_message=inbound_text,
            ai_reply=ai_reply_text,
            knowledge_entries=knowledge,
        )
        guard_result = await self._guardrail.check(guardrail_ctx)

        # ── Step 9: Apply escalation engine ─────────────────────────
        final = self._escalation.evaluate(
            customer_message=inbound_text,
            guardrail_result=guard_result,
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )

        # ── Step 10: Determine final reply ──────────────────────────
        outbound_text = final.final_reply
        if outbound_text is None:
            return PipelineResult.skipped("Guardrail produced no reply (ignore)")

        # ── Step 11: Send outbound WhatsApp message ─────────────────
        wamid: str | None = None
        if self._send is not None:
            try:
                wamid = await self._send(tenant_id, customer_phone, outbound_text)
            except Exception:
                logger.exception(
                    "auto_reply_outbound_send_failed",
                    tenant_id=str(tenant_id),
                    customer_phone=customer_phone[-4:],
                )

        # ── Step 12: Store outbound message in inbox ────────────────
        from app.modules.inbox.domain.entities import (
            Message,
            MessageDirection,
            MessageStatus,
            MessageType,
        )
        out_msg = Message(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            conversation_id=conv.id,
            channel=ConversationChannel.WHATSAPP,
            direction=MessageDirection.OUTBOUND,
            status=MessageStatus.SENT if wamid else MessageStatus.QUEUED,
            message_type=MessageType.TEXT,
            channel_message_id=wamid,
            from_phone=business_phone,
            to_phone=customer_phone,
            text_body=outbound_text,
        )
        await self._messages.save_idempotent(out_msg)

        # ── Step 13: Update conversation ────────────────────────────
        new_status = _map_action_to_status(final.action)
        from datetime import datetime, timezone
        await self._conversations.update_last_message(
            tenant_id=tenant_id,
            conversation_id=conv.id,
            last_message_at=datetime.now(timezone.utc),
            last_message_preview=outbound_text[:280] if outbound_text else None,
            last_message_direction=MessageDirection.OUTBOUND,
        )
        if new_status is not None:
            await self._conversations.update_status(
                tenant_id=tenant_id,
                conversation_id=conv.id,
                status=new_status,
            )
        if final.action == GuardrailAction.HANDOFF:
            await self._conversations.set_bot_paused(
                tenant_id=tenant_id,
                conversation_id=conv.id,
                bot_paused=True,
            )

        # ── Step 14: Record usage (placeholder) ─────────────────────
        # Future: insert a row into usage_records table.

        # ── Build result ────────────────────────────────────────────
        if final.action == GuardrailAction.SEND_REPLY:
            return PipelineResult.sent(outbound_text, wamid, usage=usage)
        if final.action == GuardrailAction.FALLBACK:
            return PipelineResult.fallback(outbound_text, final.reason, flags=final.flags)
        if final.action == GuardrailAction.HANDOFF:
            return PipelineResult.handoff(outbound_text, final.reason, flags=final.flags)
        return PipelineResult.skipped(final.reason)

    # ── LLM helper ──────────────────────────────────────────────────

    async def _call_llm(
        self, agent: Agent, assembled
    ) -> tuple[str | None, TokenUsage | None]:
        """Call the LLM. Returns (text, usage) or (None, None) on failure."""
        if self._llm is None:
            logger.warning("auto_reply_no_llm_client", agent_id=str(agent.id))
            return None, None

        request = LLMRequest(
            system=assembled.system,
            messages=assembled.messages,
            model=agent.model,
            temperature=agent.temperature,
            max_tokens=agent.max_tokens,
        )

        try:
            response = await self._llm.complete(request)
        except Exception:
            logger.exception(
                "auto_reply_llm_call_failed",
                agent_id=str(agent.id),
                model=agent.model,
            )
            return None, None

        text = response.text.strip() if response.text else ""
        if not text:
            logger.warning(
                "auto_reply_llm_empty_response",
                agent_id=str(agent.id),
                model=response.model,
            )
            return None, None

        return text, response.usage


# ── Helpers ───────────────────────────────────────────────────────────


def _map_action_to_status(action: GuardrailAction) -> ConversationStatus | None:
    if action == GuardrailAction.SEND_REPLY:
        return ConversationStatus.BOT_ACTIVE
    if action == GuardrailAction.HANDOFF:
        return ConversationStatus.NEEDS_HUMAN
    if action == GuardrailAction.FALLBACK:
        return None  # Keep current status — don't change it.
    return None
