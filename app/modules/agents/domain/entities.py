from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, time
from enum import StrEnum


class LLMProvider(StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    DEEPSEEK = "deepseek"


class AgentStatus(StrEnum):
    """Lifecycle state of an AI agent.

    ACTIVE   — enabled. May auto-reply when `auto_reply_enabled=True`.
    DISABLED — turned off. Will not auto-reply regardless of other toggles.
    """

    ACTIVE = "active"
    DISABLED = "disabled"


class ResponseStyle(StrEnum):
    FRIENDLY = "friendly"
    PROFESSIONAL = "professional"
    CASUAL = "casual"
    FORMAL = "formal"
    CONCISE = "concise"


@dataclass
class Agent:
    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    status: AgentStatus = AgentStatus.ACTIVE
    is_default: bool = True

    tone: str | None = None
    business_description: str | None = None
    fallback_message: str = (
        "Sorry, I can't help with that right now. A human will follow up shortly."
    )
    handoff_message: str = (
        "Connecting you with a human teammate. Please hold on."
    )
    response_style: ResponseStyle = ResponseStyle.FRIENDLY

    escalation_keywords: list[str] = field(default_factory=list)
    allowed_topics: list[str] = field(default_factory=list)
    blocked_topics: list[str] = field(default_factory=list)

    business_hours_start: time | None = None
    business_hours_end: time | None = None
    business_hours_timezone: str = "UTC"

    provider: LLMProvider = LLMProvider.OPENAI
    model: str = "gpt-4o-mini"
    temperature: float = 0.3
    max_tokens: int = 1024

    auto_reply_enabled: bool = True

    created_at: datetime | None = None
    updated_at: datetime | None = None

    def is_active(self) -> bool:
        return self.status is AgentStatus.ACTIVE

    def enable(self) -> None:
        self.status = AgentStatus.ACTIVE

    def disable(self) -> None:
        self.status = AgentStatus.DISABLED
