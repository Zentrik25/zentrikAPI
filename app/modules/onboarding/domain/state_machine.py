from __future__ import annotations

from app.modules.onboarding.domain.entities import OnboardingState

# Forward-only happy path. FAILED is reachable from every non-terminal state.
_FORWARD_TRANSITIONS: dict[OnboardingState, frozenset[OnboardingState]] = {
    OnboardingState.DRAFT: frozenset({OnboardingState.STARTED}),
    OnboardingState.STARTED: frozenset({OnboardingState.META_CONNECTED}),
    OnboardingState.META_CONNECTED: frozenset({OnboardingState.NUMBER_LINKED}),
    OnboardingState.NUMBER_LINKED: frozenset({OnboardingState.WEBHOOK_SUBSCRIBED}),
    OnboardingState.WEBHOOK_SUBSCRIBED: frozenset({OnboardingState.COMPLETED}),
    OnboardingState.COMPLETED: frozenset(),
    OnboardingState.FAILED: frozenset(),
}


def is_terminal(state: OnboardingState) -> bool:
    return state in (OnboardingState.COMPLETED, OnboardingState.FAILED)


def can_advance(current: OnboardingState, target: OnboardingState) -> bool:
    if target is OnboardingState.FAILED:
        return not is_terminal(current)
    return target in _FORWARD_TRANSITIONS[current]


def validate_transition(current: OnboardingState, target: OnboardingState) -> None:
    """Raise ValueError if `current → target` is not permitted."""
    if not can_advance(current, target):
        raise ValueError(
            f"Cannot transition onboarding session from {current.value} "
            f"to {target.value}"
        )
