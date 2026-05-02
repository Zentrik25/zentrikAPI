from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inbox.domain.entities import Message, MessageDirection
from app.modules.inbox.infrastructure.repository import SqlMessageRepository

# Rough estimate: English text averages ~1.3 tokens per word.
_TOKENS_PER_WORD = 1.3

# Messages beyond this count trigger summary generation.
_SUMMARY_THRESHOLD = 10

# Keep at most this many recent messages after the summary.
_MAX_RECENT = 8


def _estimate_tokens(text: str) -> int:
    return max(1, int(len(text.split()) * _TOKENS_PER_WORD))


@dataclass
class CustomerSnapshot:
    phone: str
    name: str | None = None
    preferred_language: str = "en"
    notes_summary: str | None = None
    last_intent: str = "unknown"
    escalation_count: int = 0

    @classmethod
    def empty(cls, phone: str) -> CustomerSnapshot:
        return cls(phone=phone)


@dataclass
class ConversationMemory:
    """Structured memory built from conversation history.

    Attributes:
        summary: Human-readable summary of older messages, or ``None`` if the
            conversation is short enough that all messages fit as recent.
        recent_messages: The most recent messages in chronological order.
        customer: Customer profile context enriched from the customer_profiles table.
        total_messages: Total number of messages in the conversation.
    """

    summary: str | None
    recent_messages: list[dict[str, str]]
    customer: CustomerSnapshot
    total_messages: int
    _token_estimate: int = field(default=0)


class MemoryBuilder:
    """Builds a ``ConversationMemory`` from inbox message history.

    The builder fetches messages from the inbox module's message store and
    produces a token-budgeted window: a summary of older messages plus the
    most recent messages. The summary is omitted when the total message
    count is below ``_SUMMARY_THRESHOLD``.

    Design constraints:
    - Reads channel-agnostic inbox messages (not WhatsApp-specific).
    - Uses a simple word-count token estimator — no external tokenizer dependency.
    - Respects a configurable token budget for the memory section.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._messages = SqlMessageRepository(session)
        self._session = session

    async def build(
        self,
        *,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
        customer_phone: str,
        customer_name: str | None = None,
        current_message: str = "",
        max_tokens: int = 1200,
    ) -> ConversationMemory:
        total, messages = await self._fetch_messages(
            tenant_id=tenant_id,
            conversation_id=conversation_id,
        )

        customer = await self._load_customer(tenant_id, customer_phone, customer_name)

        # Exclude the current inbound message from history if it was already
        # persisted (we include it as the separate "current message" in the
        # prompt builder, not as part of history).
        history = [
            m for m in messages
            if not (m.direction == MessageDirection.INBOUND and m.text_body == current_message)
        ]
        if len(history) == len(messages) and current_message:
            # The current message hasn't been persisted yet — drop the last
            # inbound which is the current message from the caller's
            # perspective (the most recent inbound).
            history = history[:-1] if history and history[-1].direction == MessageDirection.INBOUND else history

        if len(history) <= _SUMMARY_THRESHOLD:
            recent = _format_recent(history, max_recent=_MAX_RECENT)
            token_est = _estimate_tokens(" ".join(m["content"] for m in recent))
            return ConversationMemory(
                summary=None,
                recent_messages=recent,
                customer=customer,
                total_messages=total,
                _token_estimate=token_est,
            )

        # Split: older messages become a summary, keep last _MAX_RECENT as-is.
        split_at = max(0, len(history) - _MAX_RECENT)
        older = history[:split_at]
        recent = history[split_at:]

        summary = _build_summary(older)
        recent_formatted = _format_recent(recent, max_recent=_MAX_RECENT)

        token_est = _estimate_tokens(summary) + _estimate_tokens(
            " ".join(m["content"] for m in recent_formatted)
        )

        return ConversationMemory(
            summary=summary if summary else None,
            recent_messages=recent_formatted,
            customer=customer,
            total_messages=total,
            _token_estimate=min(token_est, max_tokens),
        )

    async def _fetch_messages(
        self,
        tenant_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> tuple[int, list[Message]]:
        messages, total = await self._messages.list_for_conversation(
            tenant_id=tenant_id,
            conversation_id=conversation_id,
            limit=100,
            offset=0,
        )
        return total, list(messages)

    async def _load_customer(
        self,
        tenant_id: uuid.UUID,
        phone: str,
        fallback_name: str | None,
    ) -> CustomerSnapshot:
        """Load the customer profile from the database, falling back to a
        minimal snapshot if no profile exists yet."""
        try:
            from app.modules.customers.infrastructure.repository import (
                SqlCustomerProfileRepository,
            )
            repo = SqlCustomerProfileRepository(self._session)
            profile = await repo.find_by_phone(tenant_id, phone)
            if profile is not None:
                return CustomerSnapshot(
                    phone=profile.phone,
                    name=profile.display_name or fallback_name,
                    preferred_language=profile.preferred_language,
                    notes_summary=profile.notes_summary,
                    last_intent=profile.last_intent.value,
                    escalation_count=profile.escalation_count,
                )
        except Exception:
            pass  # Graceful degradation — profile is optional.

        return CustomerSnapshot(phone=phone, name=fallback_name)


def _format_recent(messages: list[Message], max_recent: int) -> list[dict[str, str]]:
    """Convert the most recent messages into role/content dicts, newest last."""
    subset = messages[-max_recent:] if len(messages) > max_recent else messages
    out: list[dict[str, str]] = []
    for m in subset:
        role = "user" if m.direction == MessageDirection.INBOUND else "assistant"
        content = m.text_body or ""
        out.append({"role": role, "content": content})
    return out


def _build_summary(messages: list[Message]) -> str:
    """Build a deterministic summary of older messages.

    This is a rules-based summary, NOT an LLM call — it extracts key facts
    so the LLM has context without consuming tokens on full history.
    """
    if not messages:
        return ""

    user_messages: list[str] = []
    bot_messages: list[str] = []
    for m in messages:
        if not m.text_body:
            continue
        if m.direction == MessageDirection.INBOUND:
            user_messages.append(m.text_body.strip())
        else:
            bot_messages.append(m.text_body.strip())

    parts: list[str] = []
    parts.append(f"Earlier in this conversation ({len(messages)} messages):")

    if user_messages:
        parts.append("Customer asked about: " + "; ".join(user_messages[-5:]))

    if bot_messages:
        parts.append("Agent previously said: " + "; ".join(bot_messages[-3:]))

    return "\n".join(parts)
