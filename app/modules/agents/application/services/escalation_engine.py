from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import StrEnum


class GuardrailAction(StrEnum):
    """The action the pipeline must take after a guardrail check."""

    SEND_REPLY = "send_reply"
    FALLBACK = "fallback"
    HANDOFF = "handoff"
    IGNORE = "ignore"


@dataclass
class GuardrailResult:
    allowed: bool
    action: GuardrailAction
    final_reply: str | None
    reason: str
    flags: list[str] = field(default_factory=list)

    @classmethod
    def ok(cls, reply: str) -> GuardrailResult:
        return cls(
            allowed=True,
            action=GuardrailAction.SEND_REPLY,
            final_reply=reply,
            reason="All guardrail checks passed",
        )

    @classmethod
    def fallback(cls, fallback_message: str, *, reason: str, flags: list[str] | None = None) -> GuardrailResult:
        return cls(
            allowed=False,
            action=GuardrailAction.FALLBACK,
            final_reply=fallback_message,
            reason=reason,
            flags=flags or [],
        )

    @classmethod
    def handoff(cls, handoff_message: str, *, reason: str, flags: list[str] | None = None) -> GuardrailResult:
        return cls(
            allowed=False,
            action=GuardrailAction.HANDOFF,
            final_reply=handoff_message,
            reason=reason,
            flags=flags or [],
        )

    @classmethod
    def ignore(cls, *, reason: str, flags: list[str] | None = None) -> GuardrailResult:
        return cls(
            allowed=False,
            action=GuardrailAction.IGNORE,
            final_reply=None,
            reason=reason,
            flags=flags or [],
        )


@dataclass
class ConversationState:
    """Accumulated state for a conversation used by the escalation engine."""

    consecutive_fallbacks: int = 0
    consecutive_handoffs: int = 0
    total_messages: int = 0
    customer_frustration_count: int = 0
    last_action: GuardrailAction | None = None

    def record_result(self, result: GuardrailResult) -> None:
        self.total_messages += 1
        if result.action == GuardrailAction.FALLBACK:
            self.consecutive_fallbacks += 1
            self.consecutive_handoffs = 0
        elif result.action == GuardrailAction.HANDOFF:
            self.consecutive_handoffs += 1
            self.consecutive_fallbacks = 0
        else:
            self.consecutive_fallbacks = 0
            self.consecutive_handoffs = 0
        self.last_action = result.action


class EscalationEngine:
    """Determines whether a conversation should be escalated to a human.

    Escalation triggers (any one fires):
    - Customer explicitly requests a human ("talk to agent", "speak to human", etc.)
    - Escalation keywords matched in the customer message
    - Three or more consecutive fallbacks (bot can't answer)
    - Customer appears frustrated (all-caps, multiple ?!, etc.)
    - The guardrail already returned HANDOFF action

    This engine is called *after* the guardrail check — it can upgrade a
    FALLBACK to a HANDOFF if the conversation context warrants it.
    """

    # Patterns that indicate an explicit human request.
    _HUMAN_REQUEST_PATTERNS: list[str] = [
        r"\btalk\s+(to|with)\s+(an?\s+)?(agent|human|person|representative|real\s+person|someone|manager)\b",
        r"\bspeak\s+(to|with)\s+(an?\s+)?(agent|human|person|representative|real\s+person|someone|manager)\b",
        r"\bconnect\s+(me\s+)?(to|with)\s+(an?\s+)?(agent|human|person|representative|manager)\b",
        r"\btransfer\s+(me\s+)?(to|with)\s+(an?\s+)?(agent|human|person|representative|manager)\b",
        r"\b(i\s+)?(want|need)\s+(a|an)\s+(human|agent|representative|real\s+person|manager)\b",
        r"\b(get|put|patch)\s+(me\s+)?(through\s+)?(to|with)?\s*(an?\s+)?(agent|human|person|manager)\b",
        r"\bnot\s+(a\s+)?(robot|bot|ai|chatbot|automated)\b",
        r"\b(real|live|actual)\s+(human|person|agent|chat)\b",
        r"\bescalat(e|ion)\b",
    ]

    # Patterns that indicate customer frustration.
    _FRUSTRATION_PATTERNS: list[str] = [
        r"[A-Z]{4,}",                          # ALL CAPS shouting
        r"[?!]{2,}",                            # multiple ?! marks
        r"\b(frustrat|annoy|angry|pissed|furious|ridiculous|useless|terrible|awful|horrible|stupid)\w*\b",
        r"\b(not\s+helping|waste\s+of\s+time|going\s+in\s+circles)\b",
        r"\b(fuck|shit|damn|hell)\b",           # profanity
        r"\b(again\?|seriously\?|really\?)\b",
    ]

    def __init__(self, state: ConversationState | None = None) -> None:
        self._state = state or ConversationState()

    @property
    def state(self) -> ConversationState:
        return self._state

    def evaluate(
        self,
        *,
        customer_message: str,
        guardrail_result: GuardrailResult,
        agent_fallback_message: str,
        agent_handoff_message: str,
    ) -> GuardrailResult:
        """Evaluate escalation after the guardrail check.

        Returns an updated GuardrailResult — may upgrade FALLBACK → HANDOFF
        or leave the original result unchanged.
        """
        self._state.record_result(guardrail_result)

        msg_lower = customer_message.lower().strip()

        # If the guardrail already said handoff, preserve it.
        if guardrail_result.action == GuardrailAction.HANDOFF:
            return guardrail_result

        # Explicit human request → immediate handoff.
        if self._detect_human_request(msg_lower):
            return GuardrailResult.handoff(
                handoff_message=agent_handoff_message,
                reason="Customer explicitly requested a human agent",
                flags=["human_request"],
            )

        # Escalation keywords → handoff.
        has_escalation = guardrail_result.flags and "escalation_keyword" in guardrail_result.flags

        # Customer frustration → handoff (even if guardrail said fallback).
        if self._detect_frustration(msg_lower):
            return GuardrailResult.handoff(
                handoff_message=agent_handoff_message,
                reason="Customer appears frustrated",
                flags=["customer_frustration"],
            )

        # Too many consecutive fallbacks → handoff.
        if self._state.consecutive_fallbacks >= 3:
            return GuardrailResult.handoff(
                handoff_message=agent_handoff_message,
                reason=f"Too many consecutive fallbacks ({self._state.consecutive_fallbacks})",
                flags=["fallback_loop"],
            )

        # Escalation keyword in the guardrail flags → escalate.
        if has_escalation:
            return GuardrailResult.handoff(
                handoff_message=agent_handoff_message,
                reason="Escalation keyword detected in customer message",
                flags=["escalation_keyword"],
            )

        return guardrail_result

    def _detect_human_request(self, message_lower: str) -> bool:
        import re
        for pattern in self._HUMAN_REQUEST_PATTERNS:
            if re.search(pattern, message_lower):
                return True
        return False

    @staticmethod
    def _detect_frustration(message_lower: str) -> bool:
        import re
        for pattern in EscalationEngine._FRUSTRATION_PATTERNS:
            if re.search(pattern, message_lower):
                return True
        return False
