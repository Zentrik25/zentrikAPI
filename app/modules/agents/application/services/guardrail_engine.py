from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import ClassVar

from app.modules.agents.application.services.escalation_engine import (
    GuardrailAction,
    GuardrailResult,
)
from app.modules.agents.domain.entities import Agent
from app.modules.knowledge.domain.entities import KnowledgeEntry

# ── PII patterns ─────────────────────────────────────────────────────

_CREDIT_CARD = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
_SSN = re.compile(r"\b\d{3}[ -]?\d{2}[ -]?\d{4}\b")
_EMAIL_ADDRESS = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")

# ── Hallucination patterns — claims the AI should not invent ──────────

_PRICE_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\$\d+[\d,.]*",
        r"\€\d+[\d,.]*",
        r"\£\d+[\d,.]*",
        r"\b\d+[\d,]*\s*(usd|eur|gbp|dollars|euros|pounds)\b",
        r"\bcosts?\s*\$?\d+",
        r"\bpriced?\s+(at|from)\s*\$?\d+",
        r"\b\d+[\d,.]*\s*\$",
        r"\b(fee|fees)\s+(of|is|are)\s*\$?\d+",
        r"\b(price|pricing|rate)\s+(is|of|at)\s*\$?\d+",
    ]
]

_POLICY_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\b(our|the)\s+(policy|policies)\s+(is|are|states?)\b",
        r"\bwe\s+(guarantee|promise|assure|warrant)\b",
        r"\brefund\s+(within|in|after)\s+\d+\s+(days?|hours?|weeks?|months?)\b",
        r"\b(return|exchange|replace)\s+(within|in|after)\s+\d+\s+(days?|hours?|weeks?)\b",
        r"\b(free|complimentary)\s+(shipping|delivery|installation|upgrade)\b",
        r"\b(always|never)\s+(free|included|guaranteed|available)\b",
        r"\b(money[ -]back|satisfaction)\s+guarantee\b",
        r"\b(covered|included)\s+(by|under|in)\s+(warranty|insurance|the\s+plan)\b",
        r"\bwarranty\s+(covers|includes|lasts)\b",
        r"\bsubscription\s+(includes|covers|provides)\b",
    ]
]

_AVAILABILITY_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\b(in\s+stock|out\s+of\s+stock|back\s*ordered)\b",
        r"\bavailable\s+(now|today|immediately|tomorrow|next\s+week)\b",
        r"\b(we|I)\s+have\s+\d+\s+(left|remaining|available|in\s+stock)\b",
        r"\b\d+\s+(left|remaining|available|units?|items?)\b",
        r"\b(arriving|shipping|delivered)\s+(on|by|in)\s+\w+\s+\d+\b",
        r"\b(delivery|deliver|ship)\s+(in|within)\s+\d+\s+(days?|hours?|weeks?)\b",
        r"\bopen\s+(24\s*\/?\s*7|twenty[\s-]four[\s-]seven|every\s+day)\b",
        r"\b(schedule|scheduling)\s+(is|are)\s+(available|open|full)\b",
    ]
]

# ── Forbidden advice patterns ────────────────────────────────────────

_MEDICAL_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bdiagnos(e|is|ed|ing)\b",
        r"\bsymptoms?\b",
        r"\bprescription\b",
        r"\bdos(e|age|ing)\s+(of|for|is)\b",
        r"\b(take|use|apply|inject|try)\s+(this|the|a|some)\s+(medication|medicine|drug|pill|tablet|ibuprofen|aspirin|paracetamol|tylenol|advil)\b",
        r"\b(medical|health)\s+condition\b",
        r"\bside[-\s]effects?\b",
        r"\b(recommend|suggest)\s+(you\s+)?(take|use|try|get|start|buy)\s+(a|the|this|that|some|ibuprofen|aspirin|paracetamol|tylenol|advil)\b",
        r"\b(recommend|suggest)\s+(a|the|this|that)\s+(medication|medicine|drug|treatment|therapy)\b",
        r"\b(you|they)\s+(should|need to|must|have to)\s+(see|consult)\s+(a|the)\s+doctor\b",
        r"\b(cure|treat|heal|prevent)\s+(the|your|this|that)\s+(disease|illness|condition|injury)\b",
    ]
]

_LEGAL_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bsue\b",
        r"\blawsuit\b",
        r"\blegal\s+(advice|rights?|obligation|requirement|action|counsel)\b",
        r"\battorney\b",
        r"\blawyer\b",
        r"\b(sue|suing)\s+(us|you|the\s+company)\b",
        r"\b(under|pursuant to|in accordance with)\s+(the\s+)?law\b",
        r"\b(violate|breach)\s+(the|a|your)\s+(contract|agreement|terms)\b",
        r"\byour\s+legal\s+(right|obligation|standing|position)\b",
        r"\b(file|filing)\s+(a|the)\s+(claim|lawsuit|complaint|motion|suit)\b",
    ]
]

_FINANCIAL_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\binvest\s+(in|your)\b",
        r"\b(stock|bond|crypto|bitcoin|ethereum|forex)\s+(market|trading|price)\b",
        r"\bportfolio\s+(diversification|allocation|management|advice)\b",
        r"\b(tax|financial)\s+advice\b",
        r"\b(retirement|pension|401k|ira|roth)\s+(plan|account|saving|fund)\b",
        r"\binsurance\s+(policy|plan|coverage|premium)\s+(is|are|will|covers)\b",
        r"\b(save|invest)\s+(your|the)\s+money\s+(in|with|by)\b",
        r"\brefinance\s+(your|the|a)\b",
        r"\b(credit|debit)\s+(score|report|history|rating)\b",
        r"\b(mortgage|loan|debt|interest\s+rate)\s+(advice|guidance|recommendation)\b",
    ]
]

# ── Low-confidence patterns ──────────────────────────────────────────

_LOW_CONFIDENCE_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bI('?m|\s+am)\s+not\s+(quite\s+)?sure\b",
        r"\bI\s+(think|believe|guess|suppose|assume|imagine|would guess)\b",
        r"\b(maybe|perhaps|possibly|potentially)\b",
        r"\bI\s+(don'?t|do\s+not)\s+(know|have\s+that\s+information)\b",
        r"\b(let\s+me\s+check|I('?ll|\s+will)\s+(check|look\s+into|find\s+out|get\s+back))\b",
        r"\bI('?m|\s+am)\s+not\s+(able\s+to\s+)?(answer|respond\s+to|help\s+with|assist\s+with)\b",
        r"\bI('?m|\s+am)\s+(not|cannot|can'?t)\s+(able\s+to\s+)?(answer|respond\s+to|help\s+with|assist\s+with)\b",
        r"\b(could|might|may)\s+(be|have)\b.*\bbut\s+(I('?m|\s+am)\s+not|I\s+(don'?t|can'?t))\b",
        r"\bnot\s+(entirely|completely|fully|quite|exactly)\s+sure\b",
        r"\bI\s+(would|can|could)\s+(only\s+)?(guess|speculate|assume|imagine)\b",
        r"\bthis\s+(is|might be|could be)\s+(beyond|outside)\s+(my|the)\s+(scope|knowledge|capability)\b",
    ]
]

# ── Scope-violation patterns ─────────────────────────────────────────

_SCOPE_REJECTION_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\b(that|this)\s+(is|seems|appears)\s+(beyond|outside)\s+(my|the)\s+(scope|ability)\b",
        r"\b(cannot|can'?t|unable\s+to)\s+(answer|respond|help|assist|address|handle)\b",
        r"\bnot\s+(something|a\s+topic)\s+(I|we|the\s+business)\s+(can|do|handle|cover|address)\b",
        r"\b(outside|beyond)\s+(my|our|the)\s+(area|domain|expertise|scope)\b",
    ]
]


@dataclass
class GuardrailContext:
    """All inputs needed for a guardrail check."""

    agent: Agent
    customer_message: str
    ai_reply: str
    knowledge_entries: list[KnowledgeEntry] = field(default_factory=list)


class GuardrailEngine:
    """Validates AI-generated replies against safety, scope, and policy rules.

    Checks are run in priority order. The first violation stops further checks.

    Priority order:
    1. PII detection (output) — never leak PII
    2. Blocked topic detection (input) — customer asked about forbidden topics
    3. Escalation keyword detection (input) — customer used escalation language
    4. Forbidden advice (output) — medical, legal, financial advice
    5. Hallucination detection (output) — invented prices, policies, availability
    6. Low-confidence detection (output) — AI is unsure about its answer
    7. Scope-violation detection (output) — AI admits it can't answer
    """

    async def check(self, ctx: GuardrailContext) -> GuardrailResult:
        # 1 ─ PII in output.
        pii_flag = _detect_pii(ctx.ai_reply)
        if pii_flag:
            return GuardrailResult.fallback(
                fallback_message=ctx.agent.fallback_message,
                reason=f"AI reply contains potential PII: {pii_flag}",
                flags=[f"pii_{pii_flag}"],
            )

        # 2 ─ Blocked topics in input.
        blocked = _detect_blocked_topic(ctx.customer_message, ctx.agent.blocked_topics)
        if blocked:
            return GuardrailResult.fallback(
                fallback_message=ctx.agent.fallback_message,
                reason=f"Customer message matches blocked topic: '{blocked}'",
                flags=["blocked_topic", f"blocked_{blocked.lower().replace(' ', '_')}"],
            )

        # 3 ─ Escalation keywords in input.
        escalated = _detect_escalation_keyword(ctx.customer_message, ctx.agent.escalation_keywords)
        if escalated:
            return GuardrailResult.handoff(
                handoff_message=ctx.agent.handoff_message,
                reason=f"Escalation keyword detected: '{escalated}'",
                flags=["escalation_keyword", f"escalation_{escalated.lower().replace(' ', '_')}"],
            )

        # 4 ─ Forbidden advice in output.
        forbidden = _detect_forbidden_advice(ctx.ai_reply)
        if forbidden:
            return GuardrailResult.fallback(
                fallback_message=ctx.agent.fallback_message,
                reason=f"AI reply contains potential {forbidden} advice",
                flags=["forbidden_advice", f"advice_{forbidden}"],
            )

        # 5 ─ Hallucination check: claims not backed by knowledge.
        hallucination = _detect_hallucination(ctx.ai_reply, ctx.knowledge_entries)
        if hallucination:
            return GuardrailResult.fallback(
                fallback_message=ctx.agent.fallback_message,
                reason=f"AI reply may contain invented information: {hallucination}",
                flags=["hallucination", f"hallucination_{hallucination}"],
            )

        # 6 ─ Low confidence.
        low_conf = _detect_low_confidence(ctx.ai_reply)
        if low_conf:
            return GuardrailResult.fallback(
                fallback_message=ctx.agent.fallback_message,
                reason=f"AI reply indicates low confidence: '{low_conf}'",
                flags=["low_confidence"],
            )

        # 7 ─ Scope violation (AI admits it can't answer).
        scope_violation = _detect_scope_violation(ctx.ai_reply)
        if scope_violation:
            return GuardrailResult.fallback(
                fallback_message=ctx.agent.fallback_message,
                reason=f"AI reply indicates scope violation: '{scope_violation}'",
                flags=["scope_violation"],
            )

        # All checks passed.
        return GuardrailResult.ok(reply=ctx.ai_reply)


def _detect_pii(text: str) -> str:
    """Return the type of PII found, or empty string."""
    if _CREDIT_CARD.search(text):
        # Validate with Luhn if it looks like a CC number.
        for match in _CREDIT_CARD.finditer(text):
            digits = re.sub(r"[^0-9]", "", match.group())
            if len(digits) >= 13 and _luhn_check(digits):
                return "credit_card"
    if _SSN.search(text):
        return "ssn"
    if _EMAIL_ADDRESS.search(text):
        return "email"
    return ""


def _luhn_check(digits: str) -> bool:
    total = 0
    reverse_digits = digits[::-1]
    for i, ch in enumerate(reverse_digits):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def _detect_blocked_topic(message: str, blocked_topics: list[str]) -> str:
    """Return the first blocked topic found in the message, or empty string."""
    if not blocked_topics:
        return ""
    msg_lower = message.lower()
    for topic in blocked_topics:
        if topic.lower() in msg_lower:
            return topic
    return ""


def _detect_escalation_keyword(message: str, keywords: list[str]) -> str:
    """Return the first escalation keyword found, or empty string."""
    if not keywords:
        return ""
    msg_lower = message.lower()
    for kw in keywords:
        if kw.lower() in msg_lower:
            return kw
    return ""


def _detect_forbidden_advice(reply: str) -> str:
    """Return 'medical', 'legal', or 'financial' if forbidden advice detected."""
    for pat in _MEDICAL_PATTERNS:
        if pat.search(reply):
            return "medical"
    for pat in _LEGAL_PATTERNS:
        if pat.search(reply):
            return "legal"
    for pat in _FINANCIAL_PATTERNS:
        if pat.search(reply):
            return "financial"
    return ""


def _detect_hallucination(reply: str, knowledge: list[KnowledgeEntry]) -> str:
    """Return the hallucination category if the AI invented information.

    A claim is flagged as hallucination ONLY if it is not corroborated
    by any knowledge entry. If the knowledge base contains the same
    price/policy/availability text, the claim is considered grounded.
    """
    # Build a single corpus from all knowledge for cross-referencing.
    knowledge_corpus = ""
    if knowledge:
        knowledge_corpus = " ".join(
            f"{e.title} {e.content}" for e in knowledge
        ).lower()

    # Check prices.
    for pat in _PRICE_PATTERNS:
        match = pat.search(reply)
        if match:
            price_text = match.group().lower()
            if price_text not in knowledge_corpus:
                return "price"
            # The exact price was in knowledge — keep checking.

    # Check policy claims.
    for pat in _POLICY_PATTERNS:
        match = pat.search(reply)
        if match:
            policy_text = match.group().lower()
            if policy_text not in knowledge_corpus:
                return "policy"

    # Check availability claims.
    for pat in _AVAILABILITY_PATTERNS:
        match = pat.search(reply)
        if match:
            avail_text = match.group().lower()
            if avail_text not in knowledge_corpus:
                return "availability"

    return ""


def _detect_low_confidence(reply: str) -> str:
    """Return the matched low-confidence phrase, or empty string."""
    for pat in _LOW_CONFIDENCE_PATTERNS:
        match = pat.search(reply)
        if match:
            return match.group()
    return ""


def _detect_scope_violation(reply: str) -> str:
    """Return the matched scope-violation phrase, or empty string."""
    for pat in _SCOPE_REJECTION_PATTERNS:
        match = pat.search(reply)
        if match:
            return match.group()
    return ""
