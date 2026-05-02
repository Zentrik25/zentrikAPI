from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.agents.application.services.escalation_engine import (
    GuardrailAction,
    GuardrailResult,
)
from app.modules.agents.application.services.reply_pipeline import (
    AutoReplyPipeline,
    PipelineResult,
)
from app.modules.agents.domain.entities import Agent, AgentStatus, ResponseStyle
from app.modules.inbox.domain.entities import (
    Conversation,
    ConversationChannel,
    ConversationStatus,
    Message,
    MessageDirection,
    MessageStatus,
    MessageType,
)
from app.modules.knowledge.domain.entities import KnowledgeEntry, KnowledgeType
from app.shared.clients.llm_client import LLMRequest, LLMResponse, TokenUsage


# ── Mock LLM Client ───────────────────────────────────────────────────


class MockLLMClient:
    """Configurable mock that returns a canned reply or raises.

    Pass ``reply=None`` to get the default reply; pass ``reply=""`` for an
    empty-string (low-confidence) reply.
    """

    _DEFAULT = "Sure, I can help with that."

    def __init__(self, reply: str | None = None, should_fail: bool = False) -> None:
        self.reply = self._DEFAULT if reply is None else reply
        self.should_fail = should_fail
        self.calls: list[LLMRequest] = []

    async def complete(self, request: LLMRequest) -> LLMResponse:
        self.calls.append(request)
        if self.should_fail:
            raise RuntimeError("LLM connection refused")
        return LLMResponse(
            text=self.reply,
            usage=TokenUsage(prompt_tokens=50, completion_tokens=20, total_tokens=70),
            model=request.model,
            provider="mock",
        )


# ── Helpers ───────────────────────────────────────────────────────────


def _make_agent(**overrides) -> Agent:
    defaults = {
        "id": uuid.uuid4(),
        "tenant_id": uuid.uuid4(),
        "name": "TestBot",
        "status": AgentStatus.ACTIVE,
        "is_default": True,
        "tone": "friendly",
        "business_description": "We sell widgets.",
        "fallback_message": "I cannot help with that. A human will follow up.",
        "handoff_message": "Connecting you to a human agent.",
        "response_style": ResponseStyle.FRIENDLY,
        "escalation_keywords": ["refund", "manager"],
        "allowed_topics": ["orders", "shipping"],
        "blocked_topics": ["politics"],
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


def _make_conversation(**overrides) -> Conversation:
    defaults = {
        "id": uuid.uuid4(),
        "tenant_id": uuid.uuid4(),
        "channel": ConversationChannel.WHATSAPP,
        "customer_phone": "+1234567890",
        "business_phone": "+0987654321",
        "status": ConversationStatus.OPEN,
        "bot_paused": False,
        "last_message_at": None,
        "last_message_preview": None,
        "last_message_direction": None,
    }
    defaults.update(overrides)
    return Conversation(**defaults)


def _make_knowledge(**overrides) -> KnowledgeEntry:
    defaults = {
        "id": uuid.uuid4(),
        "tenant_id": uuid.uuid4(),
        "title": "Store Hours",
        "content": "We are open Mon-Fri 9am-5pm.",
        "knowledge_type": KnowledgeType.HOURS,
    }
    defaults.update(overrides)
    return KnowledgeEntry(**defaults)


# ── PipelineResult ────────────────────────────────────────────────────


class TestPipelineResult:
    def test_skipped(self):
        r = PipelineResult.skipped("No agent")
        assert r.action == "skipped"
        assert r.outbound_text is None

    def test_sent(self):
        r = PipelineResult.sent("Hello!", "wamid_123")
        assert r.action == "sent_reply"
        assert r.outbound_text == "Hello!"
        assert r.outbound_wamid == "wamid_123"

    def test_fallback(self):
        r = PipelineResult.fallback("Fallback text", "Blocked topic", flags=["blocked"])
        assert r.action == "fallback"
        assert r.outbound_text == "Fallback text"
        assert "blocked" in r.flags

    def test_handoff(self):
        r = PipelineResult.handoff("Handoff text", "Escalation", flags=["human_request"])
        assert r.action == "handoff"
        assert r.outbound_text == "Handoff text"

    def test_error(self):
        r = PipelineResult.error("Something broke")
        assert r.action == "error"
        assert r.outbound_text is None


# ── AutoReplyPipeline ─────────────────────────────────────────────────


class TestAutoReplyPipeline:
    @pytest.mark.asyncio
    async def test_skips_when_agent_disabled(self, db_session):
        agent = _make_agent(status=AgentStatus.DISABLED)
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        pipeline = AutoReplyPipeline(db_session, llm_client=MockLLMClient())
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hello?",
        )
        assert result.action == "skipped"
        assert "disabled" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_skips_when_auto_reply_disabled(self, db_session):
        agent = _make_agent(auto_reply_enabled=False)
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        pipeline = AutoReplyPipeline(db_session, llm_client=MockLLMClient())
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hello?",
        )
        assert result.action == "skipped"
        assert "auto_reply_enabled" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_skips_when_no_agent(self, db_session):
        pipeline = AutoReplyPipeline(db_session, llm_client=MockLLMClient())
        result = await pipeline.run(
            tenant_id=uuid.uuid4(),
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hello?",
        )
        assert result.action == "skipped"

    @pytest.mark.asyncio
    async def test_skips_when_conversation_closed(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            status=ConversationStatus.CLOSED,
        )
        _seed_conversation(db_session, conv)

        pipeline = AutoReplyPipeline(db_session, llm_client=MockLLMClient())
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hello?",
        )
        assert result.action == "skipped"

    @pytest.mark.asyncio
    async def test_skips_when_bot_paused(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            bot_paused=True,
        )
        _seed_conversation(db_session, conv)

        pipeline = AutoReplyPipeline(db_session, llm_client=MockLLMClient())
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hello?",
        )
        assert result.action == "skipped"

    @pytest.mark.asyncio
    async def test_skips_when_conversation_needs_human(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            status=ConversationStatus.NEEDS_HUMAN,
        )
        _seed_conversation(db_session, conv)

        pipeline = AutoReplyPipeline(db_session, llm_client=MockLLMClient())
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hello?",
        )
        assert result.action == "skipped"

    @pytest.mark.asyncio
    async def test_skips_empty_message(self, db_session):
        pipeline = AutoReplyPipeline(db_session, llm_client=MockLLMClient())
        result = await pipeline.run(
            tenant_id=uuid.uuid4(),
            customer_phone="+123",
            business_phone="+456",
            inbound_text="   ",
        )
        assert result.action == "skipped"
        assert "empty" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_sends_reply_on_clean_input(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        outbound_calls: list[tuple] = []

        async def fake_send(tid, to_phone, text):
            outbound_calls.append((tid, to_phone, text))
            return "wamid_test_001"

        llm = MockLLMClient(reply="We are open Monday through Friday, 9am to 5pm EST.")
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="What are your hours?",
        )
        assert result.action == "sent_reply"
        assert result.outbound_text is not None
        assert "Monday" in result.outbound_text
        assert result.outbound_wamid == "wamid_test_001"
        assert len(outbound_calls) == 1

    @pytest.mark.asyncio
    async def test_falls_back_on_blocked_topic(self, db_session):
        agent = _make_agent(blocked_topics=["politics"])
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        outbound_calls: list[tuple] = []

        async def fake_send(tid, to_phone, text):
            outbound_calls.append((tid, to_phone, text))
            return "wamid_test"

        # LLM generates a reply about politics → guardrail should block it
        llm = MockLLMClient(reply="Here are my political opinions about the election...")
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Tell me about politics.",
        )
        assert result.action == "fallback"
        assert "blocked" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_hands_off_on_escalation_keyword(self, db_session):
        agent = _make_agent(escalation_keywords=["refund"])
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        outbound_calls: list[tuple] = []

        async def fake_send(tid, to_phone, text):
            outbound_calls.append((tid, to_phone, text))
            return "wamid_test"

        llm = MockLLMClient(reply="I understand you want a refund. Let me help.")
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="I want a refund immediately!",
        )
        assert result.action == "handoff"
        assert "escalation" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_falls_back_when_llm_fails(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        outbound_calls: list[tuple] = []

        async def fake_send(tid, to_phone, text):
            outbound_calls.append((tid, to_phone, text))
            return "wamid_test"

        llm = MockLLMClient(should_fail=True)
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="What are your hours?",
        )
        assert result.action == "fallback"
        assert "llm" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_falls_back_when_llm_returns_empty(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        async def fake_send(tid, to_phone, text):
            return "wamid_test"

        llm = MockLLMClient(reply="")  # empty reply
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hi",
        )
        assert result.action == "fallback"

    @pytest.mark.asyncio
    async def test_falls_back_on_hallucinated_claims(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        async def fake_send(tid, to_phone, text):
            return "wamid_test"

        # LLM invents a price not in knowledge.
        llm = MockLLMClient(reply="Shipping costs $49.99 for express delivery.")
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="How much for shipping?",
        )
        assert result.action == "fallback"
        assert "invented" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_reply_passes_with_grounded_knowledge(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        knowledge = _make_knowledge(
            tenant_id=agent.tenant_id,
            title="Shipping Costs",
            content="Shipping costs $49.99 for express delivery.",
        )
        _seed_knowledge(db_session, knowledge)
        await db_session.flush()

        async def fake_send(tid, to_phone, text):
            return "wamid_test"

        llm = MockLLMClient(reply="Shipping costs $49.99 for express delivery.")
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="shipping costs",
        )
        # Price is backed by knowledge → passes guardrail.
        assert result.action == "sent_reply"

    @pytest.mark.asyncio
    async def test_updates_conversation_after_reply(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        async def fake_send(tid, to_phone, text):
            return "wamid_test"

        llm = MockLLMClient(reply="Our hours are 9am to 5pm, Monday through Friday.")
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="What are your hours?",
        )

        # Verify conversation was updated.
        from app.modules.inbox.infrastructure.repository import SqlConversationRepository
        repo = SqlConversationRepository(db_session)
        updated = await repo.find_by_id(
            tenant_id=agent.tenant_id, conversation_id=conv.id
        )
        assert updated is not None
        assert updated.last_message_at is not None
        assert updated.last_message_direction == MessageDirection.OUTBOUND

    @pytest.mark.asyncio
    async def test_pauses_bot_on_handoff(self, db_session):
        agent = _make_agent(escalation_keywords=["refund"])
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        async def fake_send(tid, to_phone, text):
            return "wamid_test"

        llm = MockLLMClient(reply="Let me help with your refund.")
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="I want a refund now!",
        )

        from app.modules.inbox.infrastructure.repository import SqlConversationRepository
        repo = SqlConversationRepository(db_session)
        updated = await repo.find_by_id(
            tenant_id=agent.tenant_id, conversation_id=conv.id
        )
        assert updated is not None
        assert updated.bot_paused is True
        assert updated.status == ConversationStatus.NEEDS_HUMAN

    @pytest.mark.asyncio
    async def test_handles_missing_conversation(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        # No conversation seeded.

        pipeline = AutoReplyPipeline(db_session, llm_client=MockLLMClient())
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hello?",
        )
        assert result.action == "skipped"

    @pytest.mark.asyncio
    async def test_no_llm_client_still_falls_back(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        async def fake_send(tid, to_phone, text):
            return "wamid_test"

        # No LLM client provided.
        pipeline = AutoReplyPipeline(db_session, send_outbound=fake_send)
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hello?",
        )
        assert result.action == "fallback"

    @pytest.mark.asyncio
    async def test_no_outbound_sender_still_completes(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        llm = MockLLMClient(reply="We are open 9-5.")
        # No send_outbound provided.
        pipeline = AutoReplyPipeline(db_session, llm_client=llm)
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="What time do you open?",
        )
        assert result.action == "sent_reply"
        assert result.outbound_wamid is None  # No sender, no wamid.

    @pytest.mark.asyncio
    async def test_pipeline_result_includes_usage(self, db_session):
        agent = _make_agent()
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        async def fake_send(tid, to_phone, text):
            return "wamid_test"

        llm = MockLLMClient(reply="We are open Monday through Friday.")
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        result = await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hours?",
        )
        assert result.action == "sent_reply"
        assert result.usage is not None
        assert result.usage.total_tokens == 70

    @pytest.mark.asyncio
    async def test_llm_request_uses_agent_settings(self, db_session):
        agent = _make_agent(model="gpt-4o", temperature=0.7, max_tokens=512)
        _seed_agent(db_session, agent)
        conv = _make_conversation(tenant_id=agent.tenant_id, customer_phone="+123")
        _seed_conversation(db_session, conv)

        async def fake_send(tid, to_phone, text):
            return "wamid_test"

        llm = MockLLMClient(reply="Hello!")
        pipeline = AutoReplyPipeline(
            db_session, llm_client=llm, send_outbound=fake_send
        )
        await pipeline.run(
            tenant_id=agent.tenant_id,
            customer_phone="+123",
            business_phone="+456",
            inbound_text="Hello",
        )
        assert len(llm.calls) == 1
        req = llm.calls[0]
        assert req.model == "gpt-4o"
        assert req.temperature == 0.7
        assert req.max_tokens == 512


# ── DB seed helpers ───────────────────────────────────────────────────


def _seed_agent(session, agent: Agent) -> None:
    import asyncio
    from app.modules.agents.infrastructure.models import AgentModel
    model = AgentModel(
        id=agent.id,
        tenant_id=agent.tenant_id,
        name=agent.name,
        status=agent.status.value,
        is_default=agent.is_default,
        tone=agent.tone,
        business_description=agent.business_description,
        fallback_message=agent.fallback_message,
        handoff_message=agent.handoff_message,
        response_style=agent.response_style.value,
        escalation_keywords=list(agent.escalation_keywords),
        allowed_topics=list(agent.allowed_topics),
        blocked_topics=list(agent.blocked_topics),
        business_hours_start=agent.business_hours_start,
        business_hours_end=agent.business_hours_end,
        business_hours_timezone=agent.business_hours_timezone,
        model=agent.model,
        temperature=agent.temperature,
        max_tokens=agent.max_tokens,
        auto_reply_enabled=agent.auto_reply_enabled,
    )
    session.add(model)


def _seed_conversation(session, conv: Conversation) -> None:
    from app.modules.inbox.infrastructure.models import ConversationModel
    model = ConversationModel(
        id=conv.id,
        tenant_id=conv.tenant_id,
        channel=conv.channel.value,
        customer_phone=conv.customer_phone,
        business_phone=conv.business_phone,
        status=conv.status.value,
        bot_paused=conv.bot_paused,
        last_message_at=conv.last_message_at,
        last_message_preview=conv.last_message_preview,
        last_message_direction=(
            conv.last_message_direction.value if conv.last_message_direction else None
        ),
    )
    session.add(model)


def _seed_knowledge(session, entry: KnowledgeEntry) -> None:
    import asyncio
    from app.modules.knowledge.infrastructure.models import KnowledgeEntryModel
    model = KnowledgeEntryModel(
        id=entry.id,
        tenant_id=entry.tenant_id,
        title=entry.title,
        content=entry.content,
        knowledge_type=entry.knowledge_type.value,
        status="active",
    )
    session.add(model)
