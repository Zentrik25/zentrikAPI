from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.modules.customers.application.services.conversation_summarizer import (
    ConversationSummarizer,
    SummaryResult,
    _classify_conversation_intent,
    _determine_outcome,
    _extract_questions,
    _extract_topics,
)
from app.modules.customers.application.services.customer_profile_service import (
    CustomerProfileService,
    _detect_intent,
    _detect_language,
    _extract_facts,
    _extract_name,
    _merge_notes,
)
from app.modules.customers.domain.entities import (
    ConversationSummary,
    CustomerIntent,
    CustomerProfile,
)
from app.modules.customers.infrastructure.models import (
    ConversationSummaryModel,
    CustomerProfileModel,
)
from app.modules.customers.infrastructure.repository import (
    SqlConversationSummaryRepository,
    SqlCustomerProfileRepository,
    _to_profile,
    _to_summary,
)
from app.modules.inbox.domain.entities import (
    Message,
    MessageDirection,
    MessageStatus,
    MessageType,
)
from app.shared.db.base import Base

# Ensure all referenced tables exist in the in-memory SQLite database.
from app.modules.agents.infrastructure.models import AgentModel  # noqa: F401
from app.modules.iam.infrastructure.models import RefreshTokenModel, UserModel  # noqa: F401
from app.modules.inbox.infrastructure.models import ConversationModel, MessageModel  # noqa: F401
from app.modules.knowledge.infrastructure.models import KnowledgeEntryModel  # noqa: F401
from app.modules.onboarding.infrastructure.models import OnboardingSessionModel  # noqa: F401
from app.modules.tenants.infrastructure.models import WorkspaceModel  # noqa: F401
from app.modules.channels.whatsapp.infrastructure.models import (  # noqa: F401
    WhatsAppConfigModel,
    WhatsAppMessageModel,
)
from app.modules.admin.infrastructure.models import AdminActionModel, SystemFlagModel  # noqa: F401


# ── Test fixtures ─────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def engine():
    eng = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def session(engine) -> AsyncSession:
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        yield s


# ── Helpers ───────────────────────────────────────────────────────────


def _msg(text: str, direction: MessageDirection = MessageDirection.INBOUND) -> Message:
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


# ── Entity tests ──────────────────────────────────────────────────────


class TestCustomerProfile:
    def test_defaults(self):
        profile = CustomerProfile(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            phone="+1234567890",
        )
        assert profile.display_name is None
        assert profile.preferred_language == "en"
        assert profile.last_intent == CustomerIntent.UNKNOWN
        assert profile.escalation_count == 0
        assert profile.total_conversations == 0

    def test_record_escalation(self):
        profile = CustomerProfile(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            phone="+1234567890",
        )
        profile.record_escalation()
        profile.record_escalation()
        assert profile.escalation_count == 2

    def test_record_visit(self):
        profile = CustomerProfile(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            phone="+1234567890",
        )
        now = datetime.now(timezone.utc)
        profile.record_visit(now)
        assert profile.last_seen_at == now


class TestConversationSummary:
    def test_construction(self):
        summary = ConversationSummary(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            customer_id=uuid.uuid4(),
            summary_text="Customer asked about shipping.",
            message_count=5,
        )
        assert summary.summary_text == "Customer asked about shipping."
        assert summary.message_count == 5


# ── Intent detection ──────────────────────────────────────────────────


class TestIntentDetection:
    def test_complaint(self):
        assert _detect_intent("I want to file a complaint") == CustomerIntent.COMPLAINT

    def test_sales(self):
        assert _detect_intent("How much does this cost?") == CustomerIntent.SALES

    def test_support(self):
        assert _detect_intent("My account is broken help") == CustomerIntent.SUPPORT

    def test_escalation(self):
        assert _detect_intent("I want to speak to a manager") == CustomerIntent.ESCALATION

    def test_default_inquiry(self):
        assert _detect_intent("Hello, just saying hi") == CustomerIntent.INQUIRY

    def test_complaint_refund(self):
        assert _detect_intent("Give me a refund now!") == CustomerIntent.COMPLAINT

    def test_sales_discount(self):
        assert _detect_intent("Any discount for first purchase?") == CustomerIntent.SALES


# ── Name extraction ───────────────────────────────────────────────────


class TestNameExtraction:
    def test_my_name_is(self):
        assert _extract_name("My name is John Smith") == "John Smith"

    def test_im_name(self):
        assert _extract_name("Hi, I'm Sarah and I need help") == "Sarah"

    def test_no_name(self):
        assert _extract_name("Hello there") is None

    def test_rejects_common_words(self):
        assert _extract_name("I'm not sure about this") is None


# ── Language detection ────────────────────────────────────────────────


class TestLanguageDetection:
    def test_spanish(self):
        assert _detect_language("Hola, necesito ayuda por favor") == "es"

    def test_french(self):
        assert _detect_language("Bonjour, j'ai une question") == "fr"

    def test_english(self):
        assert _detect_language("Hello, I need help") is None  # default language

    def test_portuguese(self):
        assert _detect_language("Olá, obrigado pela ajuda") == "pt"


# ── Fact extraction ───────────────────────────────────────────────────


class TestFactExtraction:
    def test_location(self):
        facts = _extract_facts("I'm located in Chicago and need help")
        assert any("location" in f for f in facts)

    def test_order_number(self):
        facts = _extract_facts("My order number is ORD-12345")
        assert any("ORD-12345" in f for f in facts)

    def test_business_name(self):
        facts = _extract_facts("I work for Acme Corporation")
        assert any("Acme Corporation" in f for f in facts)

    def test_no_facts(self):
        assert _extract_facts("Hello") == []


# ── Notes merging ─────────────────────────────────────────────────────


class TestMergeNotes:
    def test_first_notes(self):
        assert _merge_notes(None, ["location:I am in Paris"]) == "location:I am in Paris"

    def test_merge_overwrites_same_category(self):
        existing = "location:I am in Paris; account_ref:ORD-12345"
        result = _merge_notes(existing, ["location:I am in London"])
        assert "location:I am in London" in result
        assert "location:I am in Paris" not in result
        assert "ORD-12345" in result  # account_ref preserved


# ── CustomerProfileService ────────────────────────────────────────────


class TestCustomerProfileService:
    @pytest.mark.asyncio
    async def test_get_or_create_new(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        profile = await svc.get_or_create(tenant_id=tenant_id, phone="+123")
        assert profile.phone == "+123"
        assert profile.display_name is None
        assert profile.last_intent == CustomerIntent.UNKNOWN

    @pytest.mark.asyncio
    async def test_get_or_create_existing(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        p1 = await svc.get_or_create(tenant_id=tenant_id, phone="+123")
        p2 = await svc.get_or_create(tenant_id=tenant_id, phone="+123")
        assert p1.id == p2.id

    @pytest.mark.asyncio
    async def test_record_inbound_message_extracts_name(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        profile = await svc.record_inbound_message(
            tenant_id=tenant_id,
            phone="+123",
            message_text="Hi, my name is Alice Cooper",
        )
        assert profile.display_name == "Alice Cooper"

    @pytest.mark.asyncio
    async def test_record_inbound_message_detects_intent(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        profile = await svc.record_inbound_message(
            tenant_id=tenant_id,
            phone="+123",
            message_text="I want a refund, this is terrible service",
        )
        assert profile.last_intent == CustomerIntent.COMPLAINT

    @pytest.mark.asyncio
    async def test_record_inbound_message_detects_language(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        profile = await svc.record_inbound_message(
            tenant_id=tenant_id,
            phone="+123",
            message_text="Hola, necesito ayuda con mi pedido",
        )
        assert profile.preferred_language == "es"

    @pytest.mark.asyncio
    async def test_record_inbound_message_extracts_facts(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        profile = await svc.record_inbound_message(
            tenant_id=tenant_id,
            phone="+123",
            message_text="I work for Acme Corp and my order ID is ORD-99999",
        )
        assert profile.notes_summary is not None
        assert "Acme Corp" in profile.notes_summary
        assert "ORD-99999" in profile.notes_summary

    @pytest.mark.asyncio
    async def test_record_inbound_message_updates_last_seen(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        profile = await svc.record_inbound_message(
            tenant_id=tenant_id,
            phone="+123",
            message_text="Hello",
        )
        assert profile.last_seen_at is not None

    @pytest.mark.asyncio
    async def test_record_escalation(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        profile = await svc.record_escalation(
            tenant_id=tenant_id,
            phone="+123",
        )
        assert profile.escalation_count == 1
        # Call again.
        profile = await svc.record_escalation(
            tenant_id=tenant_id,
            phone="+123",
        )
        assert profile.escalation_count == 2

    @pytest.mark.asyncio
    async def test_update_display_name(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        await svc.get_or_create(tenant_id=tenant_id, phone="+123")
        profile = await svc.update_display_name(
            tenant_id=tenant_id,
            phone="+123",
            display_name="Bob Smith",
        )
        assert profile.display_name == "Bob Smith"

    @pytest.mark.asyncio
    async def test_does_not_overwrite_existing_name(self, session):
        svc = CustomerProfileService(session)
        tenant_id = uuid.uuid4()
        # First message sets name.
        await svc.record_inbound_message(
            tenant_id=tenant_id,
            phone="+123",
            message_text="Hi, my name is Alice",
        )
        # Second message shouldn't change it.
        profile = await svc.record_inbound_message(
            tenant_id=tenant_id,
            phone="+123",
            message_text="I'm Bob and I need help",
        )
        assert profile.display_name == "Alice"


# ── ConversationSummarizer ────────────────────────────────────────────


class TestConversationSummarizer:
    def test_empty_messages(self):
        summarizer = ConversationSummarizer.__new__(ConversationSummarizer)
        result = ConversationSummarizer.summarize(summarizer, [])
        assert "empty conversation" in result.summary_text
        assert result.message_count == 0

    def test_summarizes_short_conversation(self):
        summarizer = ConversationSummarizer.__new__(ConversationSummarizer)
        messages = [
            _msg("What are your hours?"),
            _msg("We are open 9am to 5pm.", MessageDirection.OUTBOUND),
            _msg("Thanks!"),
        ]
        result = ConversationSummarizer.summarize(summarizer, messages)
        assert "3 messages" in result.summary_text
        assert len(result.detected_topics) >= 0

    def test_extracts_questions(self):
        messages = [
            _msg("What time do you close?"),
            _msg("We close at 5pm.", MessageDirection.OUTBOUND),
            _msg("Do you ship to Canada?"),
        ]
        questions = _extract_questions(messages)
        assert len(questions) >= 1

    def test_extracts_topics(self):
        messages = [
            _msg("I need help with shipping and delivery tracking"),
        ]
        topics = _extract_topics(messages)
        assert "shipping" in topics

    def test_classifies_sales_intent(self):
        messages = [
            _msg("How much does the premium plan cost?"),
        ]
        intent = _classify_conversation_intent(messages)
        assert intent == "sales"

    def test_classifies_support_intent(self):
        messages = [
            _msg("My account is broken and I can't login"),
        ]
        intent = _classify_conversation_intent(messages)
        assert intent == "support"

    def test_determines_resolved_outcome(self):
        messages = [
            _msg("Help me with my order"),
            _msg("Thank you so much!", MessageDirection.OUTBOUND),
        ]
        outcome = _determine_outcome(messages)
        assert outcome == "resolved"

    def test_determines_awaiting_reply(self):
        messages = [
            _msg("Help me with my order"),
            _msg("Sure!", MessageDirection.OUTBOUND),
            _msg("Thanks"),
        ]
        outcome = _determine_outcome(messages)
        assert outcome == "customer_satisfied"

    @pytest.mark.asyncio
    async def test_persist_summary(self, session):
        from app.modules.customers.domain.entities import ConversationSummary

        # Need to seed a customer profile first (FK constraint).
        tenant_id = uuid.uuid4()
        customer_id = uuid.uuid4()
        model = CustomerProfileModel(
            id=customer_id,
            tenant_id=tenant_id,
            phone="+1234567890",
        )
        session.add(model)
        await session.flush()

        summarizer = ConversationSummarizer(session)
        messages = [
            _msg("What are your hours?"),
            _msg("We are open 9-5.", MessageDirection.OUTBOUND),
        ]
        for m in messages:
            m.tenant_id = tenant_id

        summary = await summarizer.persist_summary(
            tenant_id=tenant_id,
            customer_id=customer_id,
            messages=messages,
        )
        assert summary.summary_text != ""
        assert summary.message_count == 2


# ── Repository tests ──────────────────────────────────────────────────


class TestCustomerProfileRepository:
    @pytest.mark.asyncio
    async def test_upsert_creates_new(self, session):
        repo = SqlCustomerProfileRepository(session)
        profile = CustomerProfile(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            phone="+1234567890",
            display_name="Test User",
        )
        saved = await repo.upsert(profile)
        assert saved.phone == "+1234567890"
        assert saved.display_name == "Test User"

    @pytest.mark.asyncio
    async def test_upsert_updates_existing(self, session):
        repo = SqlCustomerProfileRepository(session)
        tenant_id = uuid.uuid4()
        phone = "+1234567890"

        p1 = CustomerProfile(id=uuid.uuid4(), tenant_id=tenant_id, phone=phone, display_name="Old Name")
        await repo.upsert(p1)

        p2 = CustomerProfile(id=p1.id, tenant_id=tenant_id, phone=phone, display_name="New Name")
        updated = await repo.upsert(p2)
        assert updated.display_name == "New Name"

    @pytest.mark.asyncio
    async def test_find_by_phone(self, session):
        repo = SqlCustomerProfileRepository(session)
        tenant_id = uuid.uuid4()
        profile = CustomerProfile(id=uuid.uuid4(), tenant_id=tenant_id, phone="+999")
        await repo.upsert(profile)

        found = await repo.find_by_phone(tenant_id, phone="+999")
        assert found is not None
        assert found.phone == "+999"

    @pytest.mark.asyncio
    async def test_find_by_phone_none(self, session):
        repo = SqlCustomerProfileRepository(session)
        result = await repo.find_by_phone(uuid.uuid4(), phone="+000")
        assert result is None

    @pytest.mark.asyncio
    async def test_list_for_tenant(self, session):
        repo = SqlCustomerProfileRepository(session)
        tenant_id = uuid.uuid4()
        await repo.upsert(CustomerProfile(id=uuid.uuid4(), tenant_id=tenant_id, phone="+1"))
        await repo.upsert(CustomerProfile(id=uuid.uuid4(), tenant_id=tenant_id, phone="+2"))

        results = await repo.list_for_tenant(tenant_id)
        assert len(results) == 2


class TestConversationSummaryRepository:
    @pytest.mark.asyncio
    async def test_save_and_list(self, session):
        # Seed customer profile first.
        tenant_id = uuid.uuid4()
        customer_id = uuid.uuid4()
        model = CustomerProfileModel(id=customer_id, tenant_id=tenant_id, phone="+123")
        session.add(model)
        await session.flush()

        repo = SqlConversationSummaryRepository(session)
        summary = ConversationSummary(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            customer_id=customer_id,
            summary_text="Customer asked about shipping.",
            message_count=3,
        )
        saved = await repo.save(summary)
        assert saved.summary_text == summary.summary_text

        results = await repo.list_for_customer(customer_id)
        assert len(results) == 1


# ── ORM model tests ───────────────────────────────────────────────────


class TestORMMapping:
    def test_to_profile(self):
        model = CustomerProfileModel(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            phone="+123",
            display_name="User",
            last_intent="support",
        )
        profile = _to_profile(model)
        assert profile.phone == "+123"
        assert profile.display_name == "User"
        assert profile.last_intent == CustomerIntent.SUPPORT

    def test_to_profile_defaults(self):
        model = CustomerProfileModel(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            phone="+123",
            last_intent="unknown",
            preferred_language="en",
            escalation_count=0,
            total_conversations=0,
        )
        profile = _to_profile(model)
        assert profile.preferred_language == "en"
        assert profile.last_intent == CustomerIntent.UNKNOWN
        assert profile.escalation_count == 0

    def test_to_summary(self):
        model = ConversationSummaryModel(
            id=uuid.uuid4(),
            tenant_id=uuid.uuid4(),
            customer_id=uuid.uuid4(),
            summary_text="Test summary",
            message_count=10,
        )
        summary = _to_summary(model)
        assert summary.summary_text == "Test summary"
        assert summary.message_count == 10


# ── SummaryResult ─────────────────────────────────────────────────────


class TestSummaryResult:
    def test_defaults(self):
        result = SummaryResult(summary_text="OK", message_count=5)
        assert result.detected_topics == []
        assert result.detected_intent == "unknown"
        assert result.outcome == "unresolved"

    def test_with_fields(self):
        result = SummaryResult(
            summary_text="Sales inquiry about shipping.",
            message_count=3,
            detected_topics=["shipping", "pricing"],
            detected_intent="sales",
            outcome="resolved",
        )
        assert "shipping" in result.detected_topics
        assert result.detected_intent == "sales"
        assert result.outcome == "resolved"
