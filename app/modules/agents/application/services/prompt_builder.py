from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.modules.agents.application.services.memory_builder import (
    ConversationMemory,
    _estimate_tokens,
)
from app.modules.agents.domain.entities import Agent, AgentStatus
from app.modules.agents.infrastructure.prompt_loader import PromptLoader, get_prompt_loader
from app.modules.knowledge.domain.entities import KnowledgeEntry

# Best-effort prompt injection mitigation. This cannot fully prevent
# injection, but strips obvious attack patterns from user-controlled
# values before they reach the LLM.
_INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore\s+(previous|above|all)\s+instructions?"),
    re.compile(r"(?i)system\s*:"),
    re.compile(r"(?i)assistant\s*:"),
    re.compile(r"(?i)human\s*:"),
    re.compile(r"<\|.*?\|>"),
]


def sanitize_prompt_input(value: str, max_length: int = 500) -> str:
    """Strip prompt injection patterns from user-controlled values."""
    if len(value) > max_length:
        value = value[:max_length]
    for pattern in _INJECTION_PATTERNS:
        value = pattern.sub("[removed]", value)
    return value

# Token budget allocations (fractions of max_tokens).
_BUDGET_SYSTEM = 0.25
_BUDGET_RULES = 0.10
_BUDGET_KNOWLEDGE = 0.20
_BUDGET_MEMORY = 0.25
_BUDGET_CURRENT = 0.10
# Remaining ~10% is buffer for agent config, working hours, etc.

# Cap each section at a hard character limit as a safety net.
_HARD_CHAR_LIMIT = 8000


def _truncate(text: str, max_tokens: int) -> str:
    """Truncate text to fit within a token budget, preserving whole words."""
    if max_tokens <= 0:
        return ""
    words = text.split()
    current = 0
    kept: list[str] = []
    for w in words:
        next_est = current + int(len(w) * 1.3) + 1
        if current > 0 and next_est > max_tokens:
            break
        kept.append(w)
        current = next_est if current == 0 else next_est
    return " ".join(kept)


@dataclass
class AssembledPrompt:
    """The complete, token-budgeted prompt ready to send to an LLM.

    Attributes:
        system: The full system message (instructions + rules + config + knowledge).
        messages: Ordered chat messages including conversation history and the
            current customer message.
        token_estimate: Rough total token count for the assembled prompt.
    """

    system: str
    messages: list[dict[str, str]]
    token_estimate: int = 0


class PromptBuilder:
    """Assembles a complete LLM prompt from all components in deterministic order.

    Order (fixed):
    1. System instructions (from ``system.md`` template)
    2. Safety rules (from ``rules.md`` template)
    3. Agent configuration (tone, style, etc.)
    4. Relevant business knowledge
    5. Conversation memory (summary + recent messages as chat history)
    6. Current customer message

    The builder enforces a configurable token budget by truncating the
    middle sections (knowledge, memory) while always preserving system
    instructions, rules, and the current message.
    """

    def __init__(self, loader: PromptLoader | None = None) -> None:
        self._loader = loader or get_prompt_loader()

    async def build(
        self,
        *,
        agent: Agent,
        knowledge: list[KnowledgeEntry],
        memory: ConversationMemory,
        current_message: str,
        max_tokens: int = 4000,
    ) -> AssembledPrompt:
        if agent.status != AgentStatus.ACTIVE:
            return AssembledPrompt(
                system="",
                messages=[],
                token_estimate=0,
            )

        if not current_message.strip():
            raise ValueError("current_message must not be empty")

        # ── Load templates ──────────────────────────────────────────
        system_tpl = self._loader.load("system")
        rules_tpl = self._loader.load("rules")

        # ── Build sections ──────────────────────────────────────────
        business_name = sanitize_prompt_input(agent.name, max_length=200)
        business_description = sanitize_prompt_input(
            agent.business_description or f"{agent.name} is an AI assistant.",
            max_length=500,
        )

        allowed = ", ".join(agent.allowed_topics) if agent.allowed_topics else "general customer support"
        blocked = ", ".join(agent.blocked_topics) if agent.blocked_topics else "nothing specific"

        working_hours = _format_working_hours(agent)

        escalation = ", ".join(agent.escalation_keywords) if agent.escalation_keywords else "none configured"

        system_body = system_tpl.render(
            agent_name=sanitize_prompt_input(agent.name, max_length=200),
            business_name=business_name,
            business_description=business_description,
            tone=sanitize_prompt_input(agent.tone or "friendly and helpful", max_length=200),
            response_style=agent.response_style.value,
            allowed_topics=sanitize_prompt_input(allowed, max_length=500),
            blocked_topics=sanitize_prompt_input(blocked, max_length=200),
            working_hours=working_hours,
            escalation_keywords=sanitize_prompt_input(escalation, max_length=500),
            fallback_message=sanitize_prompt_input(agent.fallback_message, max_length=500),
            current_time=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

        rules_body = rules_tpl.render(
            business_name=business_name,
            taboo_topic="",
        )

        # ── Knowledge section ───────────────────────────────────────
        knowledge_entries = _format_knowledge(knowledge)

        # ── Token budgeting ─────────────────────────────────────────
        budget_system = int(max_tokens * _BUDGET_SYSTEM)
        budget_rules = int(max_tokens * _BUDGET_RULES)
        budget_knowledge = int(max_tokens * _BUDGET_KNOWLEDGE)
        budget_memory = int(max_tokens * _BUDGET_MEMORY)
        budget_current = int(max_tokens * _BUDGET_CURRENT)

        system_body = _truncate(system_body, budget_system)
        rules_body = _truncate(rules_body, budget_rules)
        knowledge_entries = _truncate(knowledge_entries, budget_knowledge)
        current_msg_truncated = _truncate(current_message, budget_current)

        # ── Assemble system message ─────────────────────────────────
        system_parts: list[str] = []
        system_parts.append(system_body)
        system_parts.append("\n---\n")
        system_parts.append(rules_body)
        if knowledge_entries.strip():
            system_parts.append("\n---\n## Business Knowledge\n" + knowledge_entries)

        full_system = "\n".join(system_parts)

        # ── Assemble chat messages ──────────────────────────────────
        chat_messages: list[dict[str, str]] = []

        # Conversation summary as a system-level note in the first user turn.
        if memory.summary:
            chat_messages.append({
                "role": "user",
                "content": _truncate(
                    f"[Conversation summary]\n{memory.summary}",
                    budget_memory // 2,
                ),
            })
            chat_messages.append({
                "role": "assistant",
                "content": "Understood. I'll continue from here.",
            })

        # Recent message history, budgeted.
        history_budget = budget_memory // 2 if memory.summary else budget_memory
        for msg in memory.recent_messages:
            chat_messages.append({
                "role": msg["role"],
                "content": _truncate(msg["content"], history_budget // max(1, len(memory.recent_messages))),
            })

        # Current customer message (always last).
        chat_messages.append({
            "role": "user",
            "content": current_msg_truncated,
        })

        # ── Estimate total tokens ───────────────────────────────────
        total_estimate = (
            _estimate_tokens(full_system)
            + sum(_estimate_tokens(m["content"]) for m in chat_messages)
        )

        return AssembledPrompt(
            system=full_system,
            messages=chat_messages,
            token_estimate=min(total_estimate, max_tokens),
        )

    def render_fallback(self, agent: Agent) -> str:
        tpl = self._loader.load("fallback")
        return tpl.render(fallback_message=agent.fallback_message)

    def render_handoff(self, agent: Agent) -> str:
        tpl = self._loader.load("handoff")
        return tpl.render(handoff_message=agent.handoff_message)


def _format_working_hours(agent: Agent) -> str:
    if agent.business_hours_start is None or agent.business_hours_end is None:
        return "24/7 — the business has not set restricted working hours."
    return (
        f"{agent.business_hours_start.strftime('%H:%M')} to "
        f"{agent.business_hours_end.strftime('%H:%M')} "
        f"({agent.business_hours_timezone})"
    )


def _format_knowledge(entries: list[KnowledgeEntry]) -> str:
    if not entries:
        return ""
    parts: list[str] = []
    for entry in entries:
        parts.append(f"### {entry.title}\n{entry.content}")
    return "\n\n".join(parts)
