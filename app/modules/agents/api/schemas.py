from __future__ import annotations

import uuid
from datetime import datetime, time

from pydantic import BaseModel, ConfigDict, Field

from app.modules.agents.domain.entities import AgentStatus, LLMProvider, ResponseStyle
from app.modules.agents.domain.policies import (
    DESCRIPTION_MAX_LENGTH,
    KEYWORDS_MAX_COUNT,
    MAX_TOKENS_MAX,
    MAX_TOKENS_MIN,
    MESSAGE_MAX_LENGTH,
    MODEL_MAX_LENGTH,
    NAME_MAX_LENGTH,
    NAME_MIN_LENGTH,
    TEMPERATURE_MAX,
    TEMPERATURE_MIN,
    TIMEZONE_MAX_LENGTH,
    TONE_MAX_LENGTH,
    TOPICS_MAX_COUNT,
)


class CreateAgentRequest(BaseModel):
    workspace_id: uuid.UUID
    name: str = Field(
        ...,
        min_length=NAME_MIN_LENGTH,
        max_length=NAME_MAX_LENGTH,
        examples=["Acme Support Bot"],
    )
    tone: str | None = Field(default=None, max_length=TONE_MAX_LENGTH)
    business_description: str | None = Field(
        default=None, max_length=DESCRIPTION_MAX_LENGTH
    )
    fallback_message: str | None = Field(default=None, max_length=MESSAGE_MAX_LENGTH)
    handoff_message: str | None = Field(default=None, max_length=MESSAGE_MAX_LENGTH)
    response_style: ResponseStyle = Field(default=ResponseStyle.FRIENDLY)
    escalation_keywords: list[str] = Field(
        default_factory=list, max_length=KEYWORDS_MAX_COUNT
    )
    allowed_topics: list[str] = Field(
        default_factory=list, max_length=TOPICS_MAX_COUNT
    )
    blocked_topics: list[str] = Field(
        default_factory=list, max_length=TOPICS_MAX_COUNT
    )
    business_hours_start: time | None = Field(default=None)
    business_hours_end: time | None = Field(default=None)
    business_hours_timezone: str = Field(
        default="UTC", min_length=1, max_length=TIMEZONE_MAX_LENGTH
    )
    provider: LLMProvider = Field(default=LLMProvider.OPENAI)
    model: str = Field(
        default="gpt-4o-mini", min_length=1, max_length=MODEL_MAX_LENGTH
    )
    temperature: float = Field(default=0.3, ge=TEMPERATURE_MIN, le=TEMPERATURE_MAX)
    max_tokens: int = Field(default=1024, ge=MAX_TOKENS_MIN, le=MAX_TOKENS_MAX)
    auto_reply_enabled: bool = Field(default=True)


class UpdateAgentRequest(BaseModel):
    name: str | None = Field(
        default=None, min_length=NAME_MIN_LENGTH, max_length=NAME_MAX_LENGTH
    )
    status: AgentStatus | None = Field(default=None)
    tone: str | None = Field(default=None, max_length=TONE_MAX_LENGTH)
    business_description: str | None = Field(
        default=None, max_length=DESCRIPTION_MAX_LENGTH
    )
    fallback_message: str | None = Field(default=None, max_length=MESSAGE_MAX_LENGTH)
    handoff_message: str | None = Field(default=None, max_length=MESSAGE_MAX_LENGTH)
    response_style: ResponseStyle | None = Field(default=None)
    escalation_keywords: list[str] | None = Field(
        default=None, max_length=KEYWORDS_MAX_COUNT
    )
    allowed_topics: list[str] | None = Field(
        default=None, max_length=TOPICS_MAX_COUNT
    )
    blocked_topics: list[str] | None = Field(
        default=None, max_length=TOPICS_MAX_COUNT
    )
    business_hours_start: time | None = Field(default=None)
    business_hours_end: time | None = Field(default=None)
    business_hours_timezone: str | None = Field(
        default=None, min_length=1, max_length=TIMEZONE_MAX_LENGTH
    )
    provider: LLMProvider | None = Field(default=None)
    model: str | None = Field(default=None, min_length=1, max_length=MODEL_MAX_LENGTH)
    temperature: float | None = Field(
        default=None, ge=TEMPERATURE_MIN, le=TEMPERATURE_MAX
    )
    max_tokens: int | None = Field(
        default=None, ge=MAX_TOKENS_MIN, le=MAX_TOKENS_MAX
    )
    auto_reply_enabled: bool | None = Field(default=None)


class AgentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID = Field(..., validation_alias="tenant_id")
    name: str
    status: AgentStatus
    is_default: bool
    tone: str | None
    business_description: str | None
    fallback_message: str
    handoff_message: str
    response_style: ResponseStyle
    escalation_keywords: list[str]
    allowed_topics: list[str]
    blocked_topics: list[str]
    business_hours_start: time | None
    business_hours_end: time | None
    business_hours_timezone: str
    provider: LLMProvider
    model: str
    temperature: float
    max_tokens: int
    auto_reply_enabled: bool
    created_at: datetime | None
    updated_at: datetime | None


class AgentListResponse(BaseModel):
    items: list[AgentResponse]
