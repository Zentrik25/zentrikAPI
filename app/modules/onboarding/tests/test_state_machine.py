from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.modules.onboarding.domain.entities import OnboardingSession, OnboardingState
from app.modules.onboarding.domain.state_machine import (
    can_advance,
    is_terminal,
    validate_transition,
)


def _session(
    *,
    state: OnboardingState = OnboardingState.STARTED,
    expires_at: datetime | None = None,
) -> OnboardingSession:
    now = datetime.now(timezone.utc)
    return OnboardingSession(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        initiated_by_user_id=uuid.uuid4(),
        state=state,
        state_token="t" * 32,
        expires_at=expires_at or (now + timedelta(minutes=30)),
    )


@pytest.mark.unit
class TestForwardTransitions:
    @pytest.mark.parametrize(
        "current,target",
        [
            (OnboardingState.DRAFT, OnboardingState.STARTED),
            (OnboardingState.STARTED, OnboardingState.META_CONNECTED),
            (OnboardingState.META_CONNECTED, OnboardingState.NUMBER_LINKED),
            (OnboardingState.NUMBER_LINKED, OnboardingState.WEBHOOK_SUBSCRIBED),
            (OnboardingState.WEBHOOK_SUBSCRIBED, OnboardingState.COMPLETED),
        ],
    )
    def test_each_step_is_allowed(
        self, current: OnboardingState, target: OnboardingState
    ) -> None:
        validate_transition(current, target)
        assert can_advance(current, target)

    @pytest.mark.parametrize(
        "current,target",
        [
            (OnboardingState.DRAFT, OnboardingState.META_CONNECTED),
            (OnboardingState.STARTED, OnboardingState.COMPLETED),
            (OnboardingState.NUMBER_LINKED, OnboardingState.STARTED),
            (OnboardingState.COMPLETED, OnboardingState.STARTED),
        ],
    )
    def test_skipping_or_reversing_is_blocked(
        self, current: OnboardingState, target: OnboardingState
    ) -> None:
        with pytest.raises(ValueError):
            validate_transition(current, target)


@pytest.mark.unit
class TestFailedTransitions:
    @pytest.mark.parametrize(
        "current",
        [
            OnboardingState.DRAFT,
            OnboardingState.STARTED,
            OnboardingState.META_CONNECTED,
            OnboardingState.NUMBER_LINKED,
            OnboardingState.WEBHOOK_SUBSCRIBED,
        ],
    )
    def test_can_fail_from_any_non_terminal_state(
        self, current: OnboardingState
    ) -> None:
        validate_transition(current, OnboardingState.FAILED)

    @pytest.mark.parametrize(
        "current",
        [OnboardingState.COMPLETED, OnboardingState.FAILED],
    )
    def test_terminal_states_cannot_transition(
        self, current: OnboardingState
    ) -> None:
        with pytest.raises(ValueError):
            validate_transition(current, OnboardingState.FAILED)
        assert is_terminal(current)


@pytest.mark.unit
class TestSessionEntity:
    def test_terminal_detection(self) -> None:
        assert _session(state=OnboardingState.COMPLETED).is_terminal()
        assert _session(state=OnboardingState.FAILED).is_terminal()
        assert not _session(state=OnboardingState.STARTED).is_terminal()

    def test_expiry(self) -> None:
        future = datetime.now(timezone.utc) + timedelta(minutes=10)
        past = datetime.now(timezone.utc) - timedelta(minutes=1)
        assert _session(expires_at=future).is_expired() is False
        assert _session(expires_at=past).is_expired() is True

    def test_naive_expires_at_is_treated_as_utc(self) -> None:
        # SQLite stores tz-naive timestamps; the entity must still compare safely.
        naive_past = datetime.utcnow() - timedelta(minutes=1)
        assert _session(expires_at=naive_past).is_expired() is True

    def test_mark_failed_records_error(self) -> None:
        s = _session()
        s.mark_failed(error_code="meta_not_configured", error_message="boom")
        assert s.state is OnboardingState.FAILED
        assert s.error_code == "meta_not_configured"
        assert s.error_message == "boom"
