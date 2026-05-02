from __future__ import annotations

import uuid
from datetime import time
from pathlib import Path

import pytest

from app.modules.agents.application.services.memory_builder import (
    ConversationMemory,
    CustomerSnapshot,
    MemoryBuilder,
    _build_summary,
    _estimate_tokens,
    _format_recent,
)
from app.modules.agents.application.services.prompt_builder import (
    AssembledPrompt,
    PromptBuilder,
    _format_knowledge,
    _format_working_hours,
    _truncate,
)
from app.modules.agents.domain.entities import Agent, AgentStatus, ResponseStyle
from app.modules.agents.infrastructure.prompt_loader import PromptLoader, PromptTemplate
from app.modules.inbox.domain.entities import (
    Message,
    MessageDirection,
    MessageStatus,
    MessageType,
)
from app.modules.knowledge.domain.entities import KnowledgeEntry, KnowledgeType


# ── PromptLoader ─────────────────────────────────────────────────────


class TestPromptLoader:
    def test_loads_system_template(self):
        loader = PromptLoader()
        tpl = loader.load("system")
        assert isinstance(tpl, PromptTemplate)
        assert "agent_name" in tpl.variables
        assert "tone" in tpl.variables
        assert "business_name" in tpl.variables

    def test_loads_rules_template(self):
        loader = PromptLoader()
        tpl = loader.load("rules")
        assert "business_name" in tpl.variables
        assert "taboo_topic" in tpl.variables

    def test_loads_fallback_template(self):
        loader = PromptLoader()
        tpl = loader.load("fallback")
        assert "fallback_message" in tpl.variables

    def test_loads_handoff_template(self):
        loader = PromptLoader()
        tpl = loader.load("handoff")
        assert "handoff_message" in tpl.variables

    def test_preload_all(self):
        loader = PromptLoader()
        loader.preload_all()
        for name in ("system", "rules", "fallback", "handoff"):
            assert name in loader._cache

    def test_render_fills_variables(self):
        loader = PromptLoader()
        tpl = loader.load("fallback")
        result = tpl.render(fallback_message="Sorry, I cannot help with that.")
        assert "Sorry, I cannot help with that." in result

    def test_render_raises_on_missing_variable(self):
        loader = PromptLoader()
        tpl = loader.load("system")
        with pytest.raises(KeyError, match="Missing template variables"):
            tpl.render()  # no kwargs

    def test_load_raises_on_missing_file(self):
        loader = PromptLoader()
        with pytest.raises(FileNotFoundError):
            loader.load("nonexistent_template")

    def test_custom_prompts_dir(self, tmp_path: Path):
        (tmp_path / "test.md").write_text("Hello {name}")
        loader = PromptLoader(str(tmp_path))
        tpl = loader.load("test")
        result = tpl.render(name="World")
        assert result == "Hello World"


# ── Token estimation ─────────────────────────────────────────────────


class TestEstimateTokens:
    def test_empty_string(self):
        assert _estimate_tokens("") == 1

    def test_single_word(self):
        tokens = _estimate_tokens("hello")
        assert tokens >= 1

    def test_sentence(self):
        tokens = _estimate_tokens("the quick brown fox jumps over the lazy dog")
        assert 10 <= tokens <= 15  # 9 words * 1.3 ≈ 12

    def test_truncate_fits_whole(self):
        text = "one two three four five"
        result = _truncate(text, 100)
        assert result == text

    def test_truncate_cuts_at_budget(self):
        text = "one two three four five six seven eight nine ten"
        result = _truncate(text, 10)
        assert len(result.split()) < len(text.split())

    def test_truncate_zero_budget(self):
        assert _truncate("anything", 0) == ""


# ── Knowledge formatting ─────────────────────────────────────────────


class TestFormatKnowledge:
    def test_empty_list(self):
        assert _format_knowledge([]) == ""

    def test_formats_entries(self):
        entries = [
            KnowledgeEntry(
                id=uuid.uuid4(),
                tenant_id=uuid.uuid4(),
                title="Shipping",
                content="We ship worldwide in 3-5 days.",
                knowledge_type=KnowledgeType.SERVICE,
            ),
        ]
        result = _format_knowledge(entries)
        assert "### Shipping" in result
        assert "We ship worldwide in 3-5 days." in result

    def test_multiple_entries(self):
        entries = [
            KnowledgeEntry(
                id=uuid.uuid4(),
                tenant_id=uuid.uuid4(),
                title="Hours",
                content="Open 9-5.",
                knowledge_type=KnowledgeType.HOURS,
            ),
            KnowledgeEntry(
                id=uuid.uuid4(),
                tenant_id=uuid.uuid4(),
                title="Returns",
                content="30-day return policy.",
                knowledge_type=KnowledgeType.POLICY,
            ),
        ]
        result = _format_knowledge(entries)
        assert "### Hours" in result
        assert "### Returns" in result


# ── Working hours ────────────────────────────────────────────────────


class TestFormatWorkingHours:
    def test_no_hours(self):
        agent = _make_agent()
        result = _format_working_hours(agent)
        assert "24/7" in result

    def test_with_hours(self):
        agent = _make_agent(
            business_hours_start=time(9, 0),
            business_hours_end=time(17, 0),
            business_hours_timezone="UTC",
        )
        result = _format_working_hours(agent)
        assert "09:00" in result
        assert "17:00" in result
        assert "UTC" in result


# ── PromptBuilder ────────────────────────────────────────────────────


class TestPromptBuilder:
    def test_build_basic_prompt(self):
        agent = _make_agent(name="TestBot", tone="professional")
        knowledge = [
            KnowledgeEntry(
                id=uuid.uuid4(),
                tenant_id=agent.tenant_id,
                title="FAQ",
                content="We answer questions.",
                knowledge_type=KnowledgeType.FAQ,
            ),
        ]
        memory = _make_memory()
        builder = PromptBuilder()

        result = builder.build(
            agent=agent,
            knowledge=knowledge,
            memory=memory,
            current_message="What are your hours?",
        )

        # We can't await directly in sync test, so run via asyncio
        import asyncio
        assembled = asyncio.get_event_loop().run_until_complete(result)
        assert isinstance(assembled, AssembledPrompt)
        assert len(assembled.system) > 0
        assert "TestBot" in assembled.system
        assert assembled.messages[-1]["role"] == "user"
        assert assembled.messages[-1]["content"] == "What are your hours?"
        assert assembled.token_estimate > 0

    def test_build_truncates_long_system(self):
        agent = _make_agent(
            name="Bot",
            business_description="A" * 10000,
        )
        knowledge: list[KnowledgeEntry] = []
        memory = _make_memory()
        builder = PromptBuilder()

        import asyncio
        assembled = asyncio.get_event_loop().run_until_complete(
            builder.build(
                agent=agent,
                knowledge=knowledge,
                memory=memory,
                current_message="Hi",
                max_tokens=1000,
            )
        )
        # System shouldn't be monstrous
        assert len(assembled.system) < 8000
        assert assembled.token_estimate <= 1000

    def test_build_rejects_empty_message(self):
        builder = PromptBuilder()
        import asyncio
        with pytest.raises(ValueError, match="current_message must not be empty"):
            asyncio.get_event_loop().run_until_complete(
                builder.build(
                    agent=_make_agent(),
                    knowledge=[],
                    memory=_make_memory(),
                    current_message="",
                )
            )

    def test_build_disabled_agent_returns_empty(self):
        agent = _make_agent()
        agent.disable()
        builder = PromptBuilder()

        import asyncio
        assembled = asyncio.get_event_loop().run_until_complete(
            builder.build(
                agent=agent,
                knowledge=[],
                memory=_make_memory(),
                current_message="Hello",
            )
        )
        assert assembled.system == ""
        assert assembled.messages == []

    def test_render_fallback_uses_agent_message(self):
        agent = _make_agent(fallback_message="Custom fallback.")
        builder = PromptBuilder()
        result = builder.render_fallback(agent)
        assert result.strip() == "Custom fallback."

    def test_render_handoff_uses_agent_message(self):
        agent = _make_agent(handoff_message="Connecting you to a human...")
        builder = PromptBuilder()
        result = builder.render_handoff(agent)
        assert result.strip() == "Connecting you to a human..."

    def test_build_includes_knowledge(self):
        agent = _make_agent()
        knowledge = [
            KnowledgeEntry(
                id=uuid.uuid4(),
                tenant_id=agent.tenant_id,
                title="Pricing",
                content="Plans start at $29/mo.",
                knowledge_type=KnowledgeType.PRICING,
            ),
        ]
        memory = _make_memory()
        builder = PromptBuilder()

        import asyncio
        assembled = asyncio.get_event_loop().run_until_complete(
            builder.build(
                agent=agent,
                knowledge=knowledge,
                memory=memory,
                current_message="How much does it cost?",
            )
        )
        assert "Pricing" in assembled.system
        assert "Plans start at $29/mo." in assembled.system

    def test_build_includes_conversation_summary(self):
        agent = _make_agent()
        memory = _make_memory(
            summary="Customer asked about shipping earlier.",
            recent_messages=[],
        )
        builder = PromptBuilder()

        import asyncio
        assembled = asyncio.get_event_loop().run_until_complete(
            builder.build(
                agent=agent,
                knowledge=[],
                memory=memory,
                current_message="What's the status?",
            )
        )
        assert any("Customer asked about shipping" in m["content"] for m in assembled.messages)


# ── Message formatting helpers ───────────────────────────────────────


class TestFormatRecent:
    def test_empty(self):
        result = _format_recent([], max_recent=5)
        assert result == []

    def test_basic_formatting(self):
        msg = _make_message("Hello", MessageDirection.INBOUND)
        result = _format_recent([msg], max_recent=5)
        assert result == [{"role": "user", "content": "Hello"}]

    def test_outbound_is_assistant(self):
        msg = _make_message("How can I help?", MessageDirection.OUTBOUND)
        result = _format_recent([msg], max_recent=5)
        assert result == [{"role": "assistant", "content": "How can I help?"}]

    def test_respects_max_recent(self):
        messages = [_make_message(f"msg{i}", MessageDirection.INBOUND) for i in range(20)]
        result = _format_recent(messages, max_recent=5)
        assert len(result) == 5

    def test_message_without_text(self):
        msg = _make_message(None, MessageDirection.INBOUND)
        result = _format_recent([msg], max_recent=5)
        assert result == [{"role": "user", "content": ""}]


class TestBuildSummary:
    def test_empty(self):
        assert _build_summary([]) == ""

    def test_summarizes_messages(self):
        messages = [
            _make_message("What are your hours?", MessageDirection.INBOUND),
            _make_message("We're open 9-5.", MessageDirection.OUTBOUND),
            _make_message("Do you ship to Canada?", MessageDirection.INBOUND),
        ]
        result = _build_summary(messages)
        assert "Earlier in this conversation" in result
        assert "What are your hours?" in result
        assert "Do you ship to Canada?" in result


# ── ConversationMemory ───────────────────────────────────────────────


class TestConversationMemory:
    def test_customer_snapshot_defaults(self):
        cs = CustomerSnapshot(phone="+1234567890")
        assert cs.phone == "+1234567890"
        assert cs.name is None

    def test_conversation_memory_no_summary_when_short(self):
        mem = ConversationMemory(
            summary=None,
            recent_messages=[{"role": "user", "content": "Hi"}],
            customer=CustomerSnapshot(phone="+123"),
            total_messages=1,
        )
        assert mem.summary is None
        assert len(mem.recent_messages) == 1


# ── Helpers ──────────────────────────────────────────────────────────


def _make_agent(**overrides) -> Agent:
    defaults = {
        "id": uuid.uuid4(),
        "tenant_id": uuid.uuid4(),
        "name": "TestBot",
        "status": AgentStatus.ACTIVE,
        "is_default": True,
        "tone": "friendly",
        "business_description": None,
        "fallback_message": "I cannot help with that.",
        "handoff_message": "Transferring to a human.",
        "response_style": ResponseStyle.FRIENDLY,
        "escalation_keywords": ["refund"],
        "allowed_topics": ["support"],
        "blocked_topics": [],
        "business_hours_start": None,
        "business_hours_end": None,
        "business_hours_timezone": "UTC",
        "model": "gpt-4o-mini",
        "temperature": 0.3,
        "max_tokens": 1024,
        "auto_reply_enabled": True,
        "created_at": None,
        "updated_at": None,
    }
    defaults.update(overrides)
    return Agent(**defaults)


def _make_message(
    text: str | None, direction: MessageDirection
) -> Message:
    return Message(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        conversation_id=uuid.uuid4(),
        channel="whatsapp",  # type: ignore[arg-type]
        direction=direction,
        status=MessageStatus.RECEIVED,
        message_type=MessageType.TEXT,
        channel_message_id=None,
        from_phone="+123",
        to_phone="+456",
        text_body=text,
    )


def _make_memory(**overrides) -> ConversationMemory:
    defaults = {
        "summary": None,
        "recent_messages": [
            {"role": "user", "content": "Hi there"},
            {"role": "assistant", "content": "Hello! How can I help?"},
        ],
        "customer": CustomerSnapshot(phone="+1234567890"),
        "total_messages": 2,
    }
    defaults.update(overrides)
    return ConversationMemory(**defaults)
