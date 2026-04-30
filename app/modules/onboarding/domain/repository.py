from __future__ import annotations

import uuid
from typing import Protocol

from app.modules.onboarding.domain.entities import OnboardingSession


class OnboardingSessionRepository(Protocol):
    async def find_by_id(
        self, session_id: uuid.UUID
    ) -> OnboardingSession | None: ...

    async def find_by_state_token(
        self, state_token: str
    ) -> OnboardingSession | None: ...

    async def find_active_for_workspace(
        self, workspace_id: uuid.UUID
    ) -> OnboardingSession | None: ...

    async def find_latest_for_workspace(
        self, workspace_id: uuid.UUID
    ) -> OnboardingSession | None: ...

    async def save(self, session: OnboardingSession) -> OnboardingSession: ...

    async def update(self, session: OnboardingSession) -> OnboardingSession: ...
