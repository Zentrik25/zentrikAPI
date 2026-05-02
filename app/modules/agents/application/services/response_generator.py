from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agents.application.services.memory_builder import MemoryBuilder
from app.modules.agents.application.services.prompt_builder import PromptBuilder
from app.modules.agents.domain.entities import Agent
from app.modules.agents.infrastructure.llm_gateway import LLMGateway
from app.modules.knowledge.domain.entities import KnowledgeEntry
from app.shared.clients.llm_client import TokenUsage
from app.shared.kernel.exceptions import ServiceUnavailableException

logger = logging.getLogger(__name__)

_ESCALATION_PHRASES = frozenset({
    "speak to a human",
    "talk to a person",
    "real person",
    "agent please",
    "escalate",
    "i need help",
    "this is urgent",
    "emergency",
})

_HEDGING_PHRASES = frozenset({
    "i'm not sure",
    "i am not sure",
    "i don't know",
    "i do not know",
    "i'm unable",
    "i am unable",
    "cannot help",
    "can't help",
    "i'm uncertain",
    "i am uncertain",
    "perhaps",
    "maybe",
    "i think",
    "i believe",
    "i'm not certain",
})


@dataclass(frozen=True)
class GenerationResult:
    reply_text: str
    confidence: float
    should_escalate: bool
    reason: str
    token_usage: TokenUsage


def _score_confidence(text: str) -> float:
    lower = text.lower()
    word_count = len(text.split())

    if word_count < 8:
        return 0.4

    for phrase in _HEDGING_PHRASES:
        if phrase in lower:
            return 0.6

    return 1.0


def _check_escalation(
    inbound_message: str,
    reply_text: str,
    agent: Agent,
    confidence: float,
) -> tuple[bool, str]:
    lower_msg = inbound_message.lower()
    lower_reply = reply_text.lower()

    for kw in agent.escalation_keywords:
        if kw.lower() in lower_msg:
            return True, f"Escalation keyword '{kw}' found in customer message"

    for phrase in _ESCALATION_PHRASES:
        if phrase in lower_msg:
            return True, f"Customer requested human handoff ('{phrase}')"

    if confidence < 0.5:
        return True, f"Low confidence reply (score={confidence:.2f}) — routing to human"

    if agent.fallback_message.lower() in lower_reply:
        return True, "Agent returned fallback message — escalating to human"

    return False, "Automated reply sent"


class ResponseGenerator:
    """Orchestrates the full AI reply pipeline for a single inbound message.

    Steps:
    1. Build conversation memory from inbox history.
    2. Assemble the token-budgeted prompt via PromptBuilder.
    3. Call the LLM through LLMGateway (provider chosen by agent config).
    4. Derive confidence and escalation signal from the reply.
    5. Return a structured GenerationResult.

    On any LLM failure the service catches the error, logs it, and returns
    the agent's configured fallback_message with should_escalate=True so the
    conversation is handed off to a human operator automatically.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._memory_builder = MemoryBuilder(session)
        self._prompt_builder = PromptBuilder()
        self._gateway = LLMGateway()

    async def generate(
        self,
        *,
        agent: Agent,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        customer_phone: str,
        customer_name: str | None = None,
        knowledge: list[KnowledgeEntry],
        current_message: str,
    ) -> GenerationResult:
        zero_usage = TokenUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)

        try:
            memory = await self._memory_builder.build(
                tenant_id=tenant_id,
                conversation_id=conversation_id,
                customer_phone=customer_phone,
                customer_name=customer_name,
                current_message=current_message,
            )

            assembled = await self._prompt_builder.build(
                agent=agent,
                knowledge=knowledge,
                memory=memory,
                current_message=current_message,
            )

            llm_response = await self._gateway.generate(
                agent=agent,
                system=assembled.system,
                messages=assembled.messages,
            )

        except ServiceUnavailableException as exc:
            logger.error(
                "LLM unavailable for agent=%s provider=%s model=%s: %s",
                agent.id,
                agent.provider,
                agent.model,
                exc,
            )
            return GenerationResult(
                reply_text=agent.fallback_message,
                confidence=0.0,
                should_escalate=True,
                reason=f"LLM service unavailable: {exc}",
                token_usage=zero_usage,
            )
        except Exception as exc:
            logger.exception("Unexpected error during LLM generation for agent=%s: %s", agent.id, exc)
            return GenerationResult(
                reply_text=agent.fallback_message,
                confidence=0.0,
                should_escalate=True,
                reason="Unexpected generation error — escalated to human",
                token_usage=zero_usage,
            )

        reply_text = llm_response.text.strip() or agent.fallback_message
        confidence = _score_confidence(reply_text)
        should_escalate, reason = _check_escalation(current_message, reply_text, agent, confidence)

        logger.info(
            "LLM reply generated: agent=%s provider=%s model=%s tokens=%d confidence=%.2f escalate=%s",
            agent.id,
            agent.provider,
            agent.model,
            llm_response.usage.total_tokens,
            confidence,
            should_escalate,
        )

        return GenerationResult(
            reply_text=reply_text,
            confidence=confidence,
            should_escalate=should_escalate,
            reason=reason,
            token_usage=llm_response.usage,
        )
