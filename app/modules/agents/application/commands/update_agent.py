from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import time
from typing import Any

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
from app.shared.kernel.exceptions import NotFoundException, ValidationException


class _Unset:
    """Sentinel marker for fields that were not provided in a partial update."""

    _instance: "_Unset | None" = None

    def __new__(cls) -> "_Unset":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:  # pragma: no cover
        return "UNSET"

    def __bool__(self) -> bool:
        return False


UNSET: Any = _Unset()


@dataclass
class UpdateAgentCommand:
    agent_id: uuid.UUID
    tenant_id: uuid.UUID
    name: str | None = None
    status: AgentStatus | None = None
    tone: str | None = UNSET
    business_description: str | None = UNSET
    fallback_message: str | None = None
    handoff_message: str | None = None
    response_style: ResponseStyle | None = None
    escalation_keywords: list[str] | None = None
    allowed_topics: list[str] | None = None
    blocked_topics: list[str] | None = None
    business_hours_start: time | None = UNSET
    business_hours_end: time | None = UNSET
    business_hours_timezone: str | None = None
    provider: LLMProvider | None = None
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    auto_reply_enabled: bool | None = None


class UpdateAgentHandler:
    def __init__(self, agent_repo: AgentRepository) -> None:
        self._repo = agent_repo

    async def handle(self, cmd: UpdateAgentCommand) -> Agent:
        agent = await self._repo.find_by_id_and_tenant(cmd.agent_id, cmd.tenant_id)
        if agent is None:
            raise NotFoundException("Agent not found")

        if cmd.name is not None:
            name = cmd.name.strip()
            try:
                validate_name(name)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc
            agent.name = name

        if cmd.status is not None:
            agent.status = cmd.status

        if cmd.provider is not None:
            agent.provider = cmd.provider

        if not isinstance(cmd.tone, _Unset):
            agent.tone = _normalize_optional(cmd.tone, TONE_MAX_LENGTH, "Tone")

        if not isinstance(cmd.business_description, _Unset):
            agent.business_description = _normalize_optional(
                cmd.business_description,
                DESCRIPTION_MAX_LENGTH,
                "Business description",
            )

        if cmd.fallback_message is not None:
            agent.fallback_message = _validate_message(
                cmd.fallback_message, "Fallback message"
            )

        if cmd.handoff_message is not None:
            agent.handoff_message = _validate_message(
                cmd.handoff_message, "Handoff message"
            )

        if cmd.response_style is not None:
            agent.response_style = cmd.response_style

        if cmd.escalation_keywords is not None:
            try:
                agent.escalation_keywords = normalize_keywords(cmd.escalation_keywords)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc

        if cmd.allowed_topics is not None:
            try:
                agent.allowed_topics = normalize_topics(cmd.allowed_topics)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc

        if cmd.blocked_topics is not None:
            try:
                agent.blocked_topics = normalize_topics(cmd.blocked_topics)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc

        if not isinstance(cmd.business_hours_start, _Unset):
            agent.business_hours_start = cmd.business_hours_start
        if not isinstance(cmd.business_hours_end, _Unset):
            agent.business_hours_end = cmd.business_hours_end

        if (agent.business_hours_start is None) != (agent.business_hours_end is None):
            raise ValidationException(
                "Both business_hours_start and business_hours_end must be set together"
            )
        if (
            agent.business_hours_start is not None
            and agent.business_hours_end is not None
            and agent.business_hours_start >= agent.business_hours_end
        ):
            raise ValidationException(
                "business_hours_start must be earlier than business_hours_end"
            )

        if cmd.business_hours_timezone is not None:
            tz = cmd.business_hours_timezone.strip()
            if not tz:
                raise ValidationException("Timezone cannot be empty")
            if len(tz) > TIMEZONE_MAX_LENGTH:
                raise ValidationException(
                    f"Timezone must be {TIMEZONE_MAX_LENGTH} characters or fewer"
                )
            agent.business_hours_timezone = tz

        if cmd.model is not None:
            model_value = cmd.model.strip()
            if not model_value:
                raise ValidationException("Model cannot be empty")
            if len(model_value) > MODEL_MAX_LENGTH:
                raise ValidationException(
                    f"Model name must be {MODEL_MAX_LENGTH} characters or fewer"
                )
            agent.model = model_value

        if cmd.temperature is not None:
            try:
                validate_temperature(cmd.temperature)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc
            agent.temperature = cmd.temperature

        if cmd.max_tokens is not None:
            try:
                validate_max_tokens(cmd.max_tokens)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc
            agent.max_tokens = cmd.max_tokens

        if cmd.auto_reply_enabled is not None:
            agent.auto_reply_enabled = cmd.auto_reply_enabled

        return await self._repo.update(agent)


def _normalize_optional(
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


def _validate_message(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValidationException(f"{field_name} cannot be empty")
    if len(cleaned) > MESSAGE_MAX_LENGTH:
        raise ValidationException(
            f"{field_name} must be {MESSAGE_MAX_LENGTH} characters or fewer"
        )
    return cleaned
