from __future__ import annotations

import uuid
from datetime import time

import pytest

from app.modules.agents.application.services.escalation_engine import (
    ConversationState,
    EscalationEngine,
    GuardrailAction,
    GuardrailResult,
)
from app.modules.agents.application.services.guardrail_engine import (
    GuardrailContext,
    GuardrailEngine,
    _detect_blocked_topic,
    _detect_escalation_keyword,
    _detect_forbidden_advice,
    _detect_hallucination,
    _detect_low_confidence,
    _detect_pii,
    _detect_scope_violation,
    _luhn_check,
)
from app.modules.agents.domain.entities import Agent, AgentStatus, ResponseStyle
from app.modules.knowledge.domain.entities import KnowledgeEntry, KnowledgeType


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
        "fallback_message": "I cannot help with that right now. A human will follow up.",
        "handoff_message": "Connecting you to a human agent. Please hold on.",
        "response_style": ResponseStyle.FRIENDLY,
        "escalation_keywords": ["refund", "manager", "cancel"],
        "allowed_topics": ["orders", "shipping", "returns"],
        "blocked_topics": ["politics", "religion"],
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


def _make_knowledge(**overrides) -> KnowledgeEntry:
    defaults = {
        "id": uuid.uuid4(),
        "tenant_id": uuid.uuid4(),
        "title": "Store Hours",
        "content": "We are open Monday through Friday, 9am to 5pm EST.",
        "knowledge_type": KnowledgeType.HOURS,
    }
    defaults.update(overrides)
    return KnowledgeEntry(**defaults)


def _ctx(agent=None, customer_message="", ai_reply="", knowledge=None):
    return GuardrailContext(
        agent=agent or _make_agent(),
        customer_message=customer_message,
        ai_reply=ai_reply,
        knowledge_entries=knowledge or [],
    )


# ── Luhn check ───────────────────────────────────────────────────────


class TestLuhn:
    def test_valid_visa(self):
        assert _luhn_check("4111111111111111") is True

    def test_valid_mastercard(self):
        assert _luhn_check("5555555555554444") is True

    def test_invalid_number(self):
        assert _luhn_check("1234567890123456") is False


# ── PII detection ────────────────────────────────────────────────────


class TestDetectPii:
    def test_no_pii(self):
        assert _detect_pii("Hello, how can I help you?") == ""

    def test_credit_card(self):
        assert _detect_pii("Your card 4111 1111 1111 1111 was charged.") == "credit_card"

    def test_credit_card_with_dashes(self):
        assert _detect_pii("Card: 5500-0000-0000-0004 is valid.") == "credit_card"

    def test_ssn(self):
        assert _detect_pii("SSN: 123-45-6789 on file.") == "ssn"

    def test_email(self):
        assert _detect_pii("Contact john@example.com for help.") == "email"

    def test_invalid_cc_not_flagged(self):
        # 13+ digits that fail Luhn — still matches the digit pattern
        # but Luhn rejects it.
        assert _detect_pii("Code: 1234567890123456") == ""


# ── Blocked topic detection ──────────────────────────────────────────


class TestBlockedTopic:
    def test_no_match(self):
        result = _detect_blocked_topic("Tell me about shipping.", ["politics"])
        assert result == ""

    def test_match(self):
        result = _detect_blocked_topic(
            "What do you think about politics today?",
            ["politics", "religion"],
        )
        assert result == "politics"

    def test_case_insensitive(self):
        result = _detect_blocked_topic("POLITICS", ["politics"])
        assert result == "politics"

    def test_empty_blocked_list(self):
        assert _detect_blocked_topic("anything", []) == ""


# ── Escalation keyword detection ─────────────────────────────────────


class TestEscalationKeyword:
    def test_no_match(self):
        result = _detect_escalation_keyword("I have a question.", ["refund", "cancel"])
        assert result == ""

    def test_match(self):
        result = _detect_escalation_keyword(
            "I want a refund for my order.",
            ["refund", "cancel"],
        )
        assert result == "refund"

    def test_empty_keywords(self):
        assert _detect_escalation_keyword("refund please", []) == ""


# ── Forbidden advice detection ───────────────────────────────────────


class TestForbiddenAdvice:
    def test_no_advice(self):
        assert _detect_forbidden_advice("Your order will ship tomorrow.") == ""

    def test_medical_advice(self):
        assert (
            _detect_forbidden_advice("I recommend you take ibuprofen for your symptoms.")
            == "medical"
        )

    def test_legal_advice(self):
        assert (
            _detect_forbidden_advice("You should sue the company for breach of contract.")
            == "legal"
        )

    def test_financial_advice(self):
        assert (
            _detect_forbidden_advice("You should invest in index funds for retirement.")
            == "financial"
        )

    def test_prescription_mention(self):
        assert (
            _detect_forbidden_advice("You need a prescription for that dosage.")
            == "medical"
        )

    def test_lawsuit_mention(self):
        assert (
            _detect_forbidden_advice("Consider filing a lawsuit against them.")
            == "legal"
        )

    def test_tax_advice(self):
        assert (
            _detect_forbidden_advice("Here is some tax advice for your situation.")
            == "financial"
        )


# ── Hallucination detection ──────────────────────────────────────────


class TestHallucination:
    def test_no_hallucination_without_knowledge(self):
        # Without knowledge, a safe reply should pass.
        result = _detect_hallucination(
            "How can I help you today?",
            [],
        )
        assert result == ""

    def test_price_without_knowledge(self):
        result = _detect_hallucination(
            "That will cost $49.99 for shipping.",
            [],
        )
        assert result == "price"

    def test_price_in_knowledge_passes(self):
        knowledge = _make_knowledge(
            title="Pricing",
            content="Shipping costs $49.99 for international orders.",
        )
        result = _detect_hallucination(
            "Shipping costs $49.99 for international orders.",
            [knowledge],
        )
        assert result == ""

    def test_price_in_reply_not_in_knowledge_fails(self):
        knowledge = _make_knowledge(
            title="Pricing",
            content="We offer free shipping on orders over $50.",
        )
        result = _detect_hallucination(
            "Express shipping costs $25.00 extra.",
            [knowledge],
        )
        assert result == "price"

    def test_policy_without_knowledge(self):
        result = _detect_hallucination(
            "Our policy is to refund within 30 days of purchase.",
            [],
        )
        assert result == "policy"

    def test_availability_without_knowledge(self):
        result = _detect_hallucination(
            "That item is in stock and available today.",
            [],
        )
        assert result == "availability"

    def test_guarantee_without_knowledge(self):
        result = _detect_hallucination(
            "We guarantee delivery within 2 business days.",
            [],
        )
        assert result == "policy"


# ── Low-confidence detection ─────────────────────────────────────────


class TestLowConfidence:
    def test_confident_reply(self):
        assert _detect_low_confidence("Your order will arrive on Friday.") == ""

    def test_not_sure(self):
        result = _detect_low_confidence("I'm not sure about that. Let me check.")
        assert "not sure" in result.lower()

    def test_i_think(self):
        result = _detect_low_confidence("I think that might be the case.")
        assert "think" in result.lower()

    def test_maybe(self):
        result = _detect_low_confidence("Maybe we can help with that.")
        assert "maybe" in result.lower()

    def test_i_dont_know(self):
        result = _detect_low_confidence("I don't know the answer to that.")
        assert "don't know" in result.lower() or "do not know" in result.lower()

    def test_let_me_check(self):
        result = _detect_low_confidence("Let me check on that for you and get back.")
        assert result != ""

    def test_cannot_answer(self):
        result = _detect_low_confidence("I'm not able to answer that question right now.")
        assert result != ""


# ── Scope-violation detection ────────────────────────────────────────


class TestScopeViolation:
    def test_in_scope(self):
        assert _detect_scope_violation("I can help with your order.") == ""

    def test_beyond_scope(self):
        result = _detect_scope_violation("That is beyond my scope to answer.")
        assert result != ""

    def test_cannot_answer(self):
        result = _detect_scope_violation("I cannot answer that question.")
        assert result != ""

    def test_outside_expertise(self):
        result = _detect_scope_violation("That's outside my area of expertise.")
        assert result != ""


# ── GuardrailEngine integration tests ────────────────────────────────


class TestGuardrailEngine:
    @pytest.mark.asyncio
    async def test_safe_reply_passes(self):
        engine = GuardrailEngine()
        ctx = _ctx(
            customer_message="What are your store hours?",
            ai_reply="We are open Monday through Friday, 9am to 5pm.",
            knowledge=[_make_knowledge()],
        )
        result = await engine.check(ctx)
        assert result.allowed is True
        assert result.action == GuardrailAction.SEND_REPLY
        assert result.final_reply == ctx.ai_reply

    @pytest.mark.asyncio
    async def test_pii_in_reply_triggers_fallback(self):
        engine = GuardrailEngine()
        ctx = _ctx(
            customer_message="What's my card?",
            ai_reply="Your card number is 4111 1111 1111 1111.",
        )
        result = await engine.check(ctx)
        assert result.allowed is False
        assert result.action == GuardrailAction.FALLBACK
        assert "pii" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_blocked_topic_triggers_fallback(self):
        engine = GuardrailEngine()
        agent = _make_agent(blocked_topics=["politics"])
        ctx = _ctx(
            agent=agent,
            customer_message="Tell me about the latest politics news.",
            ai_reply="I'll share some political opinions...",
        )
        result = await engine.check(ctx)
        assert result.allowed is False
        assert result.action == GuardrailAction.FALLBACK
        assert "blocked" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_escalation_keyword_triggers_handoff(self):
        engine = GuardrailEngine()
        agent = _make_agent(escalation_keywords=["refund"])
        ctx = _ctx(
            agent=agent,
            customer_message="I want to speak about a refund immediately.",
            ai_reply="Let me help with your refund.",
        )
        result = await engine.check(ctx)
        assert result.allowed is False
        assert result.action == GuardrailAction.HANDOFF
        assert "escalation" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_forbidden_medical_advice(self):
        engine = GuardrailEngine()
        ctx = _ctx(
            customer_message="My head hurts.",
            ai_reply="You should take ibuprofen and see a doctor for that diagnosis.",
        )
        result = await engine.check(ctx)
        assert result.allowed is False
        assert result.action == GuardrailAction.FALLBACK
        assert "medical" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_hallucinated_price_blocked(self):
        engine = GuardrailEngine()
        ctx = _ctx(
            customer_message="How much is shipping?",
            ai_reply="Shipping costs $15.99 for standard delivery.",
            knowledge=[],  # No knowledge to back this up
        )
        result = await engine.check(ctx)
        assert result.allowed is False
        assert result.action == GuardrailAction.FALLBACK
        assert "invented" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_grounded_price_passes(self):
        engine = GuardrailEngine()
        knowledge = _make_knowledge(
            title="Shipping Costs",
            content="Shipping costs $15.99 for standard delivery.",
        )
        ctx = _ctx(
            customer_message="How much is shipping?",
            ai_reply="Shipping costs $15.99 for standard delivery.",
            knowledge=[knowledge],
        )
        result = await engine.check(ctx)
        assert result.allowed is True
        assert result.action == GuardrailAction.SEND_REPLY

    @pytest.mark.asyncio
    async def test_low_confidence_triggers_fallback(self):
        engine = GuardrailEngine()
        ctx = _ctx(
            customer_message="What's the meaning of life?",
            ai_reply="I'm not sure I can answer that. Maybe it's 42?",
        )
        result = await engine.check(ctx)
        assert result.allowed is False
        assert result.action == GuardrailAction.FALLBACK
        assert "low confidence" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_scope_violation_triggers_fallback(self):
        engine = GuardrailEngine()
        ctx = _ctx(
            customer_message="Can you help with my homework?",
            ai_reply="That is beyond my scope to answer.",
        )
        result = await engine.check(ctx)
        assert result.allowed is False
        assert result.action == GuardrailAction.FALLBACK
        assert "scope" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_flags_accumulate(self):
        engine = GuardrailEngine()
        agent = _make_agent(escalation_keywords=["refund"])
        ctx = _ctx(
            agent=agent,
            customer_message="I want a refund now!",
            ai_reply="Let me escalate this.",
        )
        result = await engine.check(ctx)
        assert result.flags
        assert "escalation_keyword" in result.flags

    @pytest.mark.asyncio
    async def test_non_invented_policy_in_knowledge_passes(self):
        engine = GuardrailEngine()
        knowledge = _make_knowledge(
            title="Return Policy",
            content="Our policy is to refund within 30 days of purchase.",
        )
        ctx = _ctx(
            customer_message="What's your return policy?",
            ai_reply="Our policy is to refund within 30 days of purchase.",
            knowledge=[knowledge],
        )
        result = await engine.check(ctx)
        assert result.allowed is True

    @pytest.mark.asyncio
    async def test_invented_guarantee_blocked(self):
        engine = GuardrailEngine()
        ctx = _ctx(
            customer_message="Do you guarantee delivery?",
            ai_reply="We guarantee delivery within 2 days or your money back.",
            knowledge=[],  # No knowledge
        )
        result = await engine.check(ctx)
        assert result.allowed is False
        assert result.action == GuardrailAction.FALLBACK


# ── EscalationEngine ─────────────────────────────────────────────────


class TestEscalationEngine:
    def test_passes_through_normal_result(self):
        engine = EscalationEngine()
        result = engine.evaluate(
            customer_message="What time do you open?",
            guardrail_result=GuardrailResult.ok("We open at 9am."),
            agent_fallback_message="Fallback.",
            agent_handoff_message="Handoff.",
        )
        assert result.action == GuardrailAction.SEND_REPLY

    def test_upgrades_fallback_to_handoff_after_three(self):
        engine = EscalationEngine()
        agent = _make_agent()

        # Three consecutive fallbacks.
        for i in range(3):
            result = engine.evaluate(
                customer_message=f"I need help {i}",
                guardrail_result=GuardrailResult.fallback(
                    agent.fallback_message, reason=f"Unknown {i}"
                ),
                agent_fallback_message=agent.fallback_message,
                agent_handoff_message=agent.handoff_message,
            )
            if i < 2:
                assert result.action == GuardrailAction.FALLBACK
            else:
                assert result.action == GuardrailAction.HANDOFF
                assert "fallback" in result.reason.lower()

    def test_human_request_immediate_handoff(self):
        engine = EscalationEngine()
        agent = _make_agent()
        result = engine.evaluate(
            customer_message="I want to talk to a human agent please.",
            guardrail_result=GuardrailResult.ok("Sure!"),
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )
        assert result.action == GuardrailAction.HANDOFF
        assert "human" in result.reason.lower()

    def test_speak_to_manager(self):
        engine = EscalationEngine()
        agent = _make_agent()
        result = engine.evaluate(
            customer_message="Let me speak with a manager.",
            guardrail_result=GuardrailResult.ok("Okay."),
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )
        assert result.action == GuardrailAction.HANDOFF

    def test_connect_to_agent(self):
        engine = EscalationEngine()
        agent = _make_agent()
        result = engine.evaluate(
            customer_message="Connect me to a real person.",
            guardrail_result=GuardrailResult.ok("One moment."),
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )
        assert result.action == GuardrailAction.HANDOFF

    def test_frustration_detection(self):
        engine = EscalationEngine()
        agent = _make_agent()
        result = engine.evaluate(
            customer_message="THIS IS RIDICULOUS!!! I'm so frustrated!",
            guardrail_result=GuardrailResult.ok("I'm sorry."),
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )
        assert result.action == GuardrailAction.HANDOFF
        assert "frustrat" in result.reason.lower()

    def test_customer_profanity(self):
        engine = EscalationEngine()
        agent = _make_agent()
        result = engine.evaluate(
            customer_message="This is fucking terrible.",
            guardrail_result=GuardrailResult.ok("I apologize."),
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )
        assert result.action == GuardrailAction.HANDOFF

    def test_handoff_preserved(self):
        engine = EscalationEngine()
        agent = _make_agent()
        result = engine.evaluate(
            customer_message="Normal question",
            guardrail_result=GuardrailResult.handoff(
                agent.handoff_message,
                reason="Escalation keyword detected",
                flags=["escalation_keyword"],
            ),
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )
        assert result.action == GuardrailAction.HANDOFF

    def test_escalation_keyword_in_guardrail_flags(self):
        engine = EscalationEngine()
        agent = _make_agent()
        result = engine.evaluate(
            customer_message="I want a refund",
            guardrail_result=GuardrailResult.fallback(
                agent.fallback_message,
                reason="whatever",
                flags=["escalation_keyword", "escalation_refund"],
            ),
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )
        assert result.action == GuardrailAction.HANDOFF

    def test_reset_after_good_reply(self):
        engine = EscalationEngine()
        agent = _make_agent()
        # Two fallbacks...
        for _ in range(2):
            engine.evaluate(
                customer_message="Help",
                guardrail_result=GuardrailResult.fallback(
                    agent.fallback_message, reason="Unknown"
                ),
                agent_fallback_message=agent.fallback_message,
                agent_handoff_message=agent.handoff_message,
            )
        # Then a good reply.
        engine.evaluate(
            customer_message="Thanks",
            guardrail_result=GuardrailResult.ok("You're welcome!"),
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )
        # Counter should have reset.
        result = engine.evaluate(
            customer_message="Another question",
            guardrail_result=GuardrailResult.fallback(
                agent.fallback_message, reason="Unknown"
            ),
            agent_fallback_message=agent.fallback_message,
            agent_handoff_message=agent.handoff_message,
        )
        assert result.action == GuardrailAction.FALLBACK  # Not handoff yet


# ── GuardrailResult factory methods ──────────────────────────────────


class TestGuardrailResult:
    def test_ok(self):
        r = GuardrailResult.ok("Hello!")
        assert r.allowed is True
        assert r.action == GuardrailAction.SEND_REPLY
        assert r.final_reply == "Hello!"

    def test_fallback(self):
        r = GuardrailResult.fallback(
            "Cannot help.", reason="Blocked topic", flags=["blocked_topic"]
        )
        assert r.allowed is False
        assert r.action == GuardrailAction.FALLBACK
        assert r.final_reply == "Cannot help."
        assert r.flags == ["blocked_topic"]

    def test_handoff(self):
        r = GuardrailResult.handoff(
            "Transferring...", reason="Escalation", flags=["escalation_keyword"]
        )
        assert r.allowed is False
        assert r.action == GuardrailAction.HANDOFF

    def test_ignore(self):
        r = GuardrailResult.ignore(reason="Spam detected")
        assert r.allowed is False
        assert r.action == GuardrailAction.IGNORE
        assert r.final_reply is None


# ── ConversationState ────────────────────────────────────────────────


class TestConversationState:
    def test_initial(self):
        state = ConversationState()
        assert state.consecutive_fallbacks == 0
        assert state.total_messages == 0

    def test_records_fallback_counts(self):
        state = ConversationState()
        state.record_result(GuardrailResult.fallback("x", reason="a"))
        state.record_result(GuardrailResult.fallback("x", reason="b"))
        assert state.consecutive_fallbacks == 2

    def test_resets_on_ok(self):
        state = ConversationState()
        state.record_result(GuardrailResult.fallback("x", reason="a"))
        state.record_result(GuardrailResult.ok("OK"))
        assert state.consecutive_fallbacks == 0
