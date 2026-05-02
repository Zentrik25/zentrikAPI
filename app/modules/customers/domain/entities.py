from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class CustomerIntent(StrEnum):
    """High-level customer intent detected from conversation patterns."""

    SUPPORT = "support"
    SALES = "sales"
    COMPLAINT = "complaint"
    INQUIRY = "inquiry"
    ESCALATION = "escalation"
    UNKNOWN = "unknown"


@dataclass
class CustomerProfile:
    """Structured, auditable customer memory.

    Never stores raw chat noise — only stable, useful context derived from
    deterministic extraction rules. The AI agent never mutates this directly;
    only the deterministic profile service writes to it.
    """

    id: uuid.UUID
    tenant_id: uuid.UUID
    phone: str
    display_name: str | None = None
    preferred_language: str = "en"
    notes_summary: str | None = None
    last_intent: CustomerIntent = CustomerIntent.UNKNOWN
    last_seen_at: datetime | None = None
    escalation_count: int = 0
    total_conversations: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def record_escalation(self) -> None:
        self.escalation_count += 1

    def record_visit(self, when: datetime) -> None:
        self.last_seen_at = when


@dataclass
class ConversationSummary:
    """A point-in-time summary of a batch of conversation messages.

    Generated deterministically (no AI/LLM) from message text. Used both
    for prompt context and for audit trails.
    """

    id: uuid.UUID
    tenant_id: uuid.UUID
    customer_id: uuid.UUID
    summary_text: str
    message_count: int
    first_message_at: datetime | None = None
    last_message_at: datetime | None = None
    created_at: datetime | None = None
