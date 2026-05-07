from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.channels.whatsapp.domain.entities import (
    WhatsAppConfig,
    WhatsAppConfigStatus,
)
from app.modules.channels.whatsapp.infrastructure.repository import (
    SqlWhatsAppConfigRepository,
)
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
from app.modules.onboarding.domain.entities import OnboardingSession, OnboardingState
from app.modules.onboarding.domain.meta_gateway import MetaGateway
from app.modules.onboarding.infrastructure.repository import (
    SqlOnboardingSessionRepository,
)
from app.modules.onboarding.infrastructure.stub_meta_gateway import StubMetaGateway
from app.modules.onboarding.infrastructure.workspace_lookup import SqlWorkspaceLookup


class OnboardingAppService:
    """Composition root for onboarding use cases."""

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
        self._wa_configs = SqlWhatsAppConfigRepository(session)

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
        actor_user_id: uuid.UUID,
    ) -> OnboardingSession:
        session = await self._complete_handler.handle(
            CompleteOnboardingCommand(
                state_token=state_token,
                code=code,
                redirect_uri=redirect_uri,
                actor_user_id=actor_user_id,
            )
        )
        if session.state is OnboardingState.COMPLETED:
            await self._provision_whatsapp_config(session)
        return session

    async def status(
        self, *, workspace_id: uuid.UUID, actor_user_id: uuid.UUID
    ) -> OnboardingSession | None:
        return await self._status_query.execute(
            workspace_id=workspace_id, actor_user_id=actor_user_id
        )

    async def _provision_whatsapp_config(self, session: OnboardingSession) -> None:
        existing = await self._wa_configs.find_by_workspace(session.tenant_id)
        if existing is not None:
            return
        config = WhatsAppConfig(
            id=uuid.uuid4(),
            tenant_id=session.tenant_id,
            waba_id=session.waba_id or "",
            phone_number_id=session.phone_number_id,
            display_phone_number=None,
            business_id=session.business_id,
            access_token_encrypted=session.access_token_encrypted,
            status=WhatsAppConfigStatus.ACTIVE,
        )
        await self._wa_configs.save(config)
