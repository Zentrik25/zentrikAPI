from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import time

from app.modules.agents.domain.entities import Agent, AgentStatus, LLMProvider, ResponseStyle
from app.modules.agents.domain.policies import (
    DESCRIPTION_MAX_LENGTH,
    MESSAGE_MAX_LENGTH,
    MODEL_MAX_LENGTH,
    TIMEZONE_MAX_LENGTH,
    TONE_MAX_LENGTH,
    normalize_keywords,
    normalize_topics,
    validate_max_tokens,
    validate_name,
    validate_temperature,
)
from app.modules.agents.domain.repository import AgentRepository
from app.shared.kernel.exceptions import ConflictException, ValidationException


@dataclass
class CreateAgentCommand:
    tenant_id: uuid.UUID
    name: str
    tone: str | None = None
    business_description: str | None = None
    fallback_message: str | None = None
    handoff_message: str | None = None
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


class CreateAgentHandler:
    def __init__(self, agent_repo: AgentRepository) -> None:
        self._repo = agent_repo

    async def handle(self, cmd: CreateAgentCommand) -> Agent:
        # v1: one default agent per workspace.
        existing = await self._repo.find_default_for_tenant(cmd.tenant_id)
        if existing is not None:
            raise ConflictException(
                "Workspace already has an agent. Update the existing one instead."
            )

        defaults = Agent(id=uuid.uuid4(), tenant_id=cmd.tenant_id, name="placeholder")

        name = cmd.name.strip()
        try:
            validate_name(name)
        except ValueError as exc:
            raise ValidationException(str(exc)) from exc

        tone = _validate_optional_string(cmd.tone, TONE_MAX_LENGTH, "Tone")
        description = _validate_optional_string(
            cmd.business_description, DESCRIPTION_MAX_LENGTH, "Business description"
        )

        fallback = _validate_message(
            cmd.fallback_message, defaults.fallback_message, "Fallback message"
        )
        handoff = _validate_message(
            cmd.handoff_message, defaults.handoff_message, "Handoff message"
        )

        timezone_value = (cmd.business_hours_timezone or defaults.business_hours_timezone).strip()
        if not timezone_value:
            timezone_value = defaults.business_hours_timezone
        if len(timezone_value) > TIMEZONE_MAX_LENGTH:
            raise ValidationException(
                f"Timezone must be {TIMEZONE_MAX_LENGTH} characters or fewer"
            )

        _validate_business_hours(cmd.business_hours_start, cmd.business_hours_end)

        try:
            validate_temperature(cmd.temperature)
            validate_max_tokens(cmd.max_tokens)
        except ValueError as exc:
            raise ValidationException(str(exc)) from exc

        model_value = cmd.model.strip() or defaults.model
        if len(model_value) > MODEL_MAX_LENGTH:
            raise ValidationException(
                f"Model name must be {MODEL_MAX_LENGTH} characters or fewer"
            )

        try:
            escalation_keywords = normalize_keywords(cmd.escalation_keywords)
            allowed_topics = normalize_topics(cmd.allowed_topics)
            blocked_topics = normalize_topics(cmd.blocked_topics)
        except ValueError as exc:
            raise ValidationException(str(exc)) from exc

        agent = Agent(
            id=uuid.uuid4(),
            tenant_id=cmd.tenant_id,
            name=name,
            status=AgentStatus.ACTIVE,
            is_default=True,
            tone=tone,
            business_description=description,
            fallback_message=fallback,
            handoff_message=handoff,
            response_style=cmd.response_style,
            escalation_keywords=escalation_keywords,
            allowed_topics=allowed_topics,
            blocked_topics=blocked_topics,
            business_hours_start=cmd.business_hours_start,
            business_hours_end=cmd.business_hours_end,
            business_hours_timezone=timezone_value,
            provider=cmd.provider,
            model=model_value,
            temperature=cmd.temperature,
            max_tokens=cmd.max_tokens,
            auto_reply_enabled=cmd.auto_reply_enabled,
        )
        return await self._repo.save(agent)


def _validate_optional_string(
    value: str | None, max_length: int, field_name: str
) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise ValidationException(
            f"{field_name} must be {max_length} characters or fewer"
        )
    return cleaned


def _validate_message(value: str | None, default: str, field_name: str) -> str:
    if value is None:
        return default
    cleaned = value.strip()
    if not cleaned:
        raise ValidationException(f"{field_name} cannot be empty")
    if len(cleaned) > MESSAGE_MAX_LENGTH:
        raise ValidationException(
            f"{field_name} must be {MESSAGE_MAX_LENGTH} characters or fewer"
        )
    return cleaned


def _validate_business_hours(start: time | None, end: time | None) -> None:
    if (start is None) != (end is None):
        raise ValidationException(
            "Both business_hours_start and business_hours_end must be set together"
        )
    if start is not None and end is not None and start >= end:
        raise ValidationException(
            "business_hours_start must be earlier than business_hours_end"
        )
