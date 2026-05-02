"""Deterministic conversation summarization.

Generates structured, auditable conversation summaries WITHOUT calling any
LLM. The summarizer extracts key facts, intents, and outcomes from message
batches using pattern matching and heuristics.
"""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.customers.domain.entities import ConversationSummary
from app.modules.customers.infrastructure.repository import (
    SqlConversationSummaryRepository,
)
from app.modules.inbox.domain.entities import Message, MessageDirection


@dataclass
class SummaryResult:
    summary_text: str
    message_count: int
    detected_topics: list[str] = field(default_factory=list)
    detected_intent: str = "unknown"
    outcome: str = "unresolved"


class ConversationSummarizer:
    """Deterministic conversation summarizer.

    Rules:
    - Never calls an LLM — all extraction is regex + heuristics.
    - Only analyzes text messages (skips images, locations, etc.).
    - Summaries are auditable: every fact can be traced back to a message.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._summary_repo = SqlConversationSummaryRepository(session)

    def summarize(self, messages: list[Message]) -> SummaryResult:
        """Generate a deterministic summary from a batch of messages."""
        if not messages:
            return SummaryResult(
                summary_text="(empty conversation)",
                message_count=0,
            )

        text_messages = [m for m in messages if m.text_body and m.text_body.strip()]
        if not text_messages:
            return SummaryResult(
                summary_text="(no text messages)",
                message_count=len(messages),
            )

        # Extract facts.
        customer_questions = _extract_questions(text_messages)
        agent_responses = _extract_agent_actions(text_messages)
        topics = _extract_topics(text_messages)
        intent = _classify_conversation_intent(text_messages)
        outcome = _determine_outcome(text_messages)

        parts: list[str] = []
        parts.append(f"Summary of {len(messages)} messages "
                      f"({len(text_messages)} text).")

        if topics:
            parts.append(f"Topics: {', '.join(topics[:5])}.")

        parts.append(f"Intent: {intent}.")
        parts.append(f"Outcome: {outcome}.")

        if customer_questions:
            parts.append("Customer questions: " + "; ".join(customer_questions[:5]))

        if agent_responses:
            parts.append("Agent responses: " + "; ".join(agent_responses[:3]))

        return SummaryResult(
            summary_text=" ".join(parts),
            message_count=len(messages),
            detected_topics=topics[:5],
            detected_intent=intent,
            outcome=outcome,
        )

    async def persist_summary(
        self,
        *,
        tenant_id: uuid.UUID,
        customer_id: uuid.UUID,
        messages: list[Message],
    ) -> ConversationSummary:
        result = self.summarize(messages)
        first_at = messages[0].created_at if messages else None
        last_at = messages[-1].created_at if messages else None

        summary = ConversationSummary(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            customer_id=customer_id,
            summary_text=result.summary_text,
            message_count=result.message_count,
            first_message_at=first_at,
            last_message_at=last_at,
            created_at=datetime.now(timezone.utc),
        )
        return await self._summary_repo.save(summary)


# ── Extraction helpers (deterministic, no AI) ──────────────────────────

import re

_QUESTION_PATTERN = re.compile(
    r"\b(what|when|where|who|why|how|can\s+(you|i)|do\s+(you|i)|is\s+(it|there)|are\s+(you|there)|will\s+(you|it))\b.*\?",
    re.IGNORECASE,
)

_TOPIC_KEYWORDS: dict[str, list[str]] = {
    "shipping": ["ship", "shipping", "delivery", "deliver", "tracking", "track"],
    "pricing": ["price", "cost", "pricing", "discount", "refund", "charge", "fee", "plan"],
    "hours": ["open", "close", "hours", "schedule", "available", "time"],
    "returns": ["return", "refund", "exchange", "cancel", "replacement"],
    "account": ["account", "login", "password", "profile", "email", "sign in"],
    "technical": ["bug", "error", "broken", "not working", "issue", "problem", "crash"],
    "complaint": ["unhappy", "disappointed", "terrible", "awful", "frustrated", "angry"],
}


def _extract_questions(messages: list[Message]) -> list[str]:
    questions: list[str] = []
    for m in messages:
        if m.direction == MessageDirection.INBOUND and m.text_body:
            if _QUESTION_PATTERN.search(m.text_body):
                questions.append(m.text_body.strip()[:150])
    return questions


def _extract_agent_actions(messages: list[Message]) -> list[str]:
    actions: list[str] = []
    for m in messages:
        if m.direction == MessageDirection.OUTBOUND and m.text_body:
            body = m.text_body.strip()
            # Extract the first sentence or first 120 chars.
            first = body.split(".")[0][:120]
            actions.append(first)
    return actions


def _extract_topics(messages: list[Message]) -> list[str]:
    all_text = " ".join(
        m.text_body or "" for m in messages
        if m.direction == MessageDirection.INBOUND
    ).lower()

    matched: Counter[str] = Counter()
    for topic, keywords in _TOPIC_KEYWORDS.items():
        for kw in keywords:
            if kw in all_text:
                matched[topic] += 1
    return [t for t, _ in matched.most_common(5)]


def _classify_conversation_intent(messages: list[Message]) -> str:
    inbound = " ".join(
        m.text_body or "" for m in messages
        if m.direction == MessageDirection.INBOUND
    ).lower()

    if re.search(r"\b(complaint|refund|unhappy|terrible|awful|angry|disappointed)\b", inbound):
        return "complaint"
    if re.search(r"\b(buy|purchase|order|price|cost|how much|discount|plan)\b", inbound):
        return "sales"
    if re.search(r"\b(help|issue|problem|broken|not working|error|bug|fix|stuck)\b", inbound):
        return "support"
    if re.search(r"\b(manager|supervisor|escalate|human|real person)\b", inbound):
        return "escalation"
    return "inquiry"


def _determine_outcome(messages: list[Message]) -> str:
    if not messages:
        return "unresolved"

    last = messages[-1]
    if last.direction == MessageDirection.OUTBOUND:
        body = last.text_body or ""
        if re.search(r"\b(thank|great|you'?re welcome|happy to help|glad)\b", body, re.IGNORECASE):
            return "resolved"
        if re.search(r"\b(connecting|transfer|escalat|hold on|follow up|someone)\b", body, re.IGNORECASE):
            return "escalated"
        return "responded"

    if last.direction == MessageDirection.INBOUND:
        body = last.text_body or ""
        if re.search(r"\b(thank|thanks|great|awesome|perfect|appreciate)\b", body, re.IGNORECASE):
            return "customer_satisfied"
        return "awaiting_reply"

    return "unresolved"
