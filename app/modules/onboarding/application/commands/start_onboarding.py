from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.modules.onboarding.domain.entities import OnboardingSession, OnboardingState
from app.modules.onboarding.domain.repository import OnboardingSessionRepository
from app.modules.onboarding.domain.state_machine import validate_transition
from app.modules.onboarding.domain.workspace_lookup import WorkspaceLookup
from app.shared.kernel.exceptions import (
    ForbiddenException,
    NotFoundException,
    ValidationException,
)

DEFAULT_TTL_MINUTES = 30


@dataclass
class StartOnboardingCommand:
    workspace_id: uuid.UUID
    actor_user_id: uuid.UUID


class StartOnboardingHandler:
    def __init__(
        self,
        sessions: OnboardingSessionRepository,
        workspaces: WorkspaceLookup,
        ttl_minutes: int = DEFAULT_TTL_MINUTES,
    ) -> None:
        self._sessions = sessions
        self._workspaces = workspaces
        self._ttl_minutes = ttl_minutes

    async def handle(self, cmd: StartOnboardingCommand) -> OnboardingSession:
        workspace = await self._workspaces.find(cmd.workspace_id)
        if workspace is None:
            raise NotFoundException("Workspace not found")
        if workspace.is_archived:
            raise ValidationException(
                "Cannot start onboarding for an archived workspace"
            )
        if workspace.owner_user_id != cmd.actor_user_id:
            raise ForbiddenException(
                "Only the workspace owner can start onboarding"
            )

        # If a previous non-terminal session is hanging around, mark it failed
        # so the latest start always wins. This is the simplest "one active
        # session per workspace" enforcement.
        existing = await self._sessions.find_active_for_workspace(
            cmd.workspace_id
        )
        if existing is not None:
            existing.mark_failed(
                error_code="superseded",
                error_message="Replaced by a newer onboarding attempt",
            )
            await self._sessions.update(existing)

        now = datetime.now(timezone.utc)
        session = OnboardingSession(
            id=uuid.uuid4(),
            tenant_id=cmd.workspace_id,
            initiated_by_user_id=cmd.actor_user_id,
            state=OnboardingState.DRAFT,
            state_token=secrets.token_urlsafe(32),
            expires_at=now + timedelta(minutes=self._ttl_minutes),
        )

        # DRAFT → STARTED happens inline so the frontend always sees a live
        # state token immediately.
        validate_transition(session.state, OnboardingState.STARTED)
        session.state = OnboardingState.STARTED

        return await self._sessions.save(session)
