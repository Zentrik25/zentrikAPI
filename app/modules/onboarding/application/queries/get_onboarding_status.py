from __future__ import annotations

import uuid

from app.modules.onboarding.domain.entities import OnboardingSession
from app.modules.onboarding.domain.repository import OnboardingSessionRepository
from app.modules.onboarding.domain.workspace_lookup import WorkspaceLookup
from app.shared.kernel.exceptions import (
    ForbiddenException,
    NotFoundException,
)


class GetOnboardingStatusQuery:
    """Returns the most recent onboarding session for a workspace.

    Returns None if the workspace has never started onboarding (caller
    decides whether that should be a 404 or an empty response).
    """

    def __init__(
        self,
        sessions: OnboardingSessionRepository,
        workspaces: WorkspaceLookup,
    ) -> None:
        self._sessions = sessions
        self._workspaces = workspaces

    async def execute(
        self, *, workspace_id: uuid.UUID, actor_user_id: uuid.UUID
    ) -> OnboardingSession | None:
        workspace = await self._workspaces.find(workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")
        if workspace.owner_user_id != actor_user_id:
            raise ForbiddenException(
                "Only the workspace owner can read onboarding status"
            )
        return await self._sessions.find_latest_for_workspace(workspace_id)
