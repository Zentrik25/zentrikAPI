from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.application.commands.complete_onboarding import (
    CompleteOnboardingCommand,
    CompleteOnboardingHandler,
)
from app.modules.onboarding.application.commands.start_onboarding import (
    StartOnboardingCommand,
    StartOnboardingHandler,
)
from app.modules.onboarding.application.queries.get_onboarding_status import (
    GetOnboardingStatusQuery,
)
from app.modules.onboarding.domain.entities import OnboardingSession
from app.modules.onboarding.domain.meta_gateway import MetaGateway
from app.modules.onboarding.infrastructure.repository import (
    SqlOnboardingSessionRepository,
)
from app.modules.onboarding.infrastructure.stub_meta_gateway import (
    StubMetaGateway,
)
from app.modules.onboarding.infrastructure.workspace_lookup import (
    SqlWorkspaceLookup,
)


class OnboardingAppService:
    """Composition root for onboarding use cases.

    The Meta gateway is injectable so tests (and a future production adapter)
    can swap in a different implementation without touching this class.
    """

    def __init__(
        self,
        session: AsyncSession,
        meta_gateway: MetaGateway | None = None,
    ) -> None:
        sessions = SqlOnboardingSessionRepository(session)
        workspaces = SqlWorkspaceLookup(session)
        gateway: MetaGateway = meta_gateway or StubMetaGateway()

        self._start_handler = StartOnboardingHandler(sessions, workspaces)
        self._complete_handler = CompleteOnboardingHandler(sessions, gateway)
        self._status_query = GetOnboardingStatusQuery(sessions, workspaces)

    async def start(
        self, *, workspace_id: uuid.UUID, actor_user_id: uuid.UUID
    ) -> OnboardingSession:
        return await self._start_handler.handle(
            StartOnboardingCommand(
                workspace_id=workspace_id, actor_user_id=actor_user_id
            )
        )

    async def complete(
        self,
        *,
        state_token: str,
        code: str,
        redirect_uri: str,
        phone_number_id: str,
        actor_user_id: uuid.UUID,
    ) -> OnboardingSession:
        return await self._complete_handler.handle(
            CompleteOnboardingCommand(
                state_token=state_token,
                code=code,
                redirect_uri=redirect_uri,
                phone_number_id=phone_number_id,
                actor_user_id=actor_user_id,
            )
        )

    async def status(
        self, *, workspace_id: uuid.UUID, actor_user_id: uuid.UUID
    ) -> OnboardingSession | None:
        return await self._status_query.execute(
            workspace_id=workspace_id, actor_user_id=actor_user_id
        )
