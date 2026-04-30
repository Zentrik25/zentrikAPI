from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum


class OnboardingState(StrEnum):
    """Lifecycle of a Meta embedded-signup onboarding session.

    Forward path:
        DRAFT → STARTED → META_CONNECTED → NUMBER_LINKED →
        WEBHOOK_SUBSCRIBED → COMPLETED

    Any non-terminal state can transition to FAILED on error.
    COMPLETED and FAILED are terminal.
    """

    DRAFT = "draft"
    STARTED = "started"
    META_CONNECTED = "meta_connected"
    NUMBER_LINKED = "number_linked"
    WEBHOOK_SUBSCRIBED = "webhook_subscribed"
    COMPLETED = "completed"
    FAILED = "failed"


TERMINAL_STATES: frozenset[OnboardingState] = frozenset(
    {OnboardingState.COMPLETED, OnboardingState.FAILED}
)


@dataclass
class OnboardingSession:
    id: uuid.UUID
    tenant_id: uuid.UUID
    initiated_by_user_id: uuid.UUID
    state: OnboardingState
    state_token: str
    expires_at: datetime
    waba_id: str | None = None
    business_id: str | None = None
    phone_number_id: str | None = None
    access_token_encrypted: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def is_terminal(self) -> bool:
        return self.state in TERMINAL_STATES

    def is_expired(self, now: datetime | None = None) -> bool:
        ref = now or datetime.now(timezone.utc)
        # Sessions stored without tz info (older SQLite rows) — treat as UTC.
        expires = self.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        return ref >= expires

    def mark_failed(self, error_code: str, error_message: str) -> None:
        self.state = OnboardingState.FAILED
        self.error_code = error_code
        self.error_message = error_message
