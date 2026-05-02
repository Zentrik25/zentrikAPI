"""Deterministic customer profile management.

The AI agent NEVER mutates profiles directly. Only this service writes to
the customer_profiles table. Updates are derived from deterministic pattern
matching on message text, not from LLM output.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.customers.domain.entities import CustomerIntent, CustomerProfile
from app.modules.customers.infrastructure.repository import SqlCustomerProfileRepository
from app.shared.kernel.logging import get_logger

logger = get_logger(__name__)

# ── Intent detection patterns ─────────────────────────────────────────

_INTENT_PATTERNS: list[tuple[CustomerIntent, re.Pattern]] = [
    (CustomerIntent.COMPLAINT, re.compile(
        r"\b(complaint|unhappy|not\s+satisfied|terrible|awful|refund|chargeback|dispute)\b",
        re.IGNORECASE,
    )),
    (CustomerIntent.SALES, re.compile(
        r"\b(buy|purchase|order|price|cost|how\s+much|discount|plan|subscription|upgrade)\b",
        re.IGNORECASE,
    )),
    (CustomerIntent.SUPPORT, re.compile(
        r"\b(help|issue|problem|broken|not\s+working|error|bug|fix|stuck|how\s+(do|can)\s+I)\b",
        re.IGNORECASE,
    )),
    (CustomerIntent.ESCALATION, re.compile(
        r"\b(manager|supervisor|escalate|speak\s+to|talk\s+to|human|real\s+person)\b",
        re.IGNORECASE,
    )),
]

# Patterns to extract a display name from messages like "my name is X" or "I'm X".
# The name capture group uses (?-i:...) to enforce proper capitalisation.
_NAME_INTRO = re.compile(
    r"\b(my\s+name\s+is|i'?m|this\s+is)\s+((?-i:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?))",
    re.IGNORECASE,
)

# Words that look like names but aren't.
_NAME_STOP_WORDS: frozenset[str] = frozenset({
    "not", "here", "just", "the", "your", "there", "this", "that",
    "sure", "good", "fine", "ok", "okay", "well", "yes", "no",
    "hi", "hey", "hello", "help", "thanks", "thank", "please",
    "sorry", "really", "actually", "maybe", "still", "already",
})

# Patterns to detect language preference.
_LANG_HINTS: list[tuple[str, re.Pattern]] = [
    ("es", re.compile(r"\b(habla|español|espanol|hola|gracias|por\s+favor)\b", re.IGNORECASE)),
    ("fr", re.compile(r"\b(bonjour|merci|parlez|français|francais|s'il\s+vous)\b", re.IGNORECASE)),
    ("pt", re.compile(r"\b(olá|obrigad|português|portugues|fala|ajuda)\b", re.IGNORECASE)),
    ("ar", re.compile(r"\b(مرحبا|شكرا|عربي|مساعدة|السلام)\b", re.IGNORECASE)),
]

# Patterns to extract key facts for notes_summary.
_FACT_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("location", re.compile(
        r"\b(i'?m\s+(in|from|at|located\s+in)|my\s+(location|city|address)\s+is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
        re.IGNORECASE,
    )),
    ("account_ref", re.compile(
        r"\b(my\s+)?(order\s+(number|id|#|ref)|reference|invoice|ticket)"
        r"[\s:]*(is\s+)?(#|number|id)?[\s:]*"
        r"([A-Z0-9\-]{4,20})\b",
        re.IGNORECASE,
    )),
    ("business_name", re.compile(
        r"\b(i\s+(work\s+(at|for)|represent|own)|my\s+(company|business|store))\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)",
        re.IGNORECASE,
    )),
]


class CustomerProfileService:
    """Manages deterministic customer profiles.

    Rules:
    - Never stores raw chat noise.
    - Only persists useful, stable customer context.
    - All updates are derived from deterministic regex patterns.
    - The AI never mutates profiles — only this service writes.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._repo = SqlCustomerProfileRepository(session)

    async def get_or_create(
        self, *, tenant_id: uuid.UUID, phone: str
    ) -> CustomerProfile:
        existing = await self._repo.find_by_phone(tenant_id, phone)
        if existing is not None:
            return existing
        profile = CustomerProfile(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            phone=phone,
        )
        return await self._repo.upsert(profile)

    async def record_inbound_message(
        self,
        *,
        tenant_id: uuid.UUID,
        phone: str,
        message_text: str,
    ) -> CustomerProfile:
        """Update the customer profile based on an inbound message.

        Extracts: display name, language preference, intent, and key facts.
        All extraction is deterministic — no LLM calls.
        """
        profile = await self.get_or_create(tenant_id=tenant_id, phone=phone)
        now = datetime.now(timezone.utc)
        changed = False

        # Record visit.
        profile.record_visit(now)
        changed = True

        # Detect intent.
        detected_intent = _detect_intent(message_text)
        if detected_intent != CustomerIntent.UNKNOWN and detected_intent != profile.last_intent:
            profile.last_intent = detected_intent
            changed = True

        # Extract display name if not already set.
        if profile.display_name is None:
            name = _extract_name(message_text)
            if name is not None:
                profile.display_name = name
                changed = True

        # Detect language preference.
        lang = _detect_language(message_text)
        if lang is not None and lang != profile.preferred_language:
            profile.preferred_language = lang
            changed = True

        # Extract key facts for notes.
        facts = _extract_facts(message_text)
        if facts:
            profile.notes_summary = _merge_notes(profile.notes_summary, facts)
            changed = True

        if changed:
            return await self._repo.upsert(profile)
        return profile

    async def record_escalation(
        self,
        *,
        tenant_id: uuid.UUID,
        phone: str,
    ) -> CustomerProfile:
        profile = await self.get_or_create(tenant_id=tenant_id, phone=phone)
        profile.record_escalation()
        return await self._repo.upsert(profile)

    async def update_display_name(
        self,
        *,
        tenant_id: uuid.UUID,
        phone: str,
        display_name: str,
    ) -> CustomerProfile:
        profile = await self.get_or_create(tenant_id=tenant_id, phone=phone)
        profile.display_name = display_name.strip()
        return await self._repo.upsert(profile)


# ── Detection helpers ──────────────────────────────────────────────────


def _detect_intent(text: str) -> CustomerIntent:
    for intent, pattern in _INTENT_PATTERNS:
        if pattern.search(text):
            return intent
    return CustomerIntent.INQUIRY


def _extract_name(text: str) -> str | None:
    match = _NAME_INTRO.search(text)
    if match:
        name = match.group(2).strip()
        if len(name) >= 2 and name.lower() not in _NAME_STOP_WORDS:
            return name
    return None


def _detect_language(text: str) -> str | None:
    for lang, pattern in _LANG_HINTS:
        if pattern.search(text):
            return lang
    return None


def _extract_facts(text: str) -> list[str]:
    facts: list[str] = []
    for category, pattern in _FACT_PATTERNS:
        match = pattern.search(text)
        if match:
            facts.append(f"{category}:{match.group(0).strip()}")
    return facts


def _merge_notes(existing: str | None, new_facts: list[str]) -> str:
    if not existing:
        return "; ".join(new_facts)
    existing_facts = set(existing.split("; "))
    for f in new_facts:
        # Fact keys (category:...) — replace existing fact with same category.
        key = f.split(":", 1)[0]
        existing_facts = {ef for ef in existing_facts if not ef.startswith(f"{key}:")}
        existing_facts.add(f)
    return "; ".join(sorted(existing_facts))
