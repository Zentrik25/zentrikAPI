from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.domain.entities import OnboardingSession, OnboardingState
from app.modules.onboarding.infrastructure.models import OnboardingSessionModel


def _to_entity(model: OnboardingSessionModel) -> OnboardingSession:
    return OnboardingSession(
        id=model.id,
        tenant_id=model.tenant_id,
        initiated_by_user_id=model.initiated_by_user_id,
        state=OnboardingState(model.state),
        state_token=model.state_token,
        expires_at=model.expires_at,
        waba_id=model.waba_id,
        business_id=model.business_id,
        phone_number_id=model.phone_number_id,
        access_token_encrypted=model.access_token_encrypted,
        error_code=model.error_code,
        error_message=model.error_message,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


_ACTIVE_STATES = (
    OnboardingState.DRAFT.value,
    OnboardingState.STARTED.value,
    OnboardingState.META_CONNECTED.value,
    OnboardingState.NUMBER_LINKED.value,
    OnboardingState.WEBHOOK_SUBSCRIBED.value,
)


class SqlOnboardingSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_id(
        self, session_id: uuid.UUID
    ) -> OnboardingSession | None:
        result = await self._session.execute(
            select(OnboardingSessionModel).where(
                OnboardingSessionModel.id == session_id
            )
        )
        model = result.scalar_one_or_none()
        return _to_entity(model) if model else None

    async def find_by_state_token(
        self, state_token: str
    ) -> OnboardingSession | None:
        result = await self._session.execute(
            select(OnboardingSessionModel).where(
                OnboardingSessionModel.state_token == state_token
            )
        )
        model = result.scalar_one_or_none()
        return _to_entity(model) if model else None

    async def find_active_for_workspace(
        self, workspace_id: uuid.UUID
    ) -> OnboardingSession | None:
        result = await self._session.execute(
            select(OnboardingSessionModel)
            .where(
                OnboardingSessionModel.tenant_id == workspace_id,
                OnboardingSessionModel.state.in_(_ACTIVE_STATES),
            )
            .order_by(OnboardingSessionModel.created_at.desc())
        )
        model = result.scalars().first()
        return _to_entity(model) if model else None

    async def find_latest_for_workspace(
        self, workspace_id: uuid.UUID
    ) -> OnboardingSession | None:
        result = await self._session.execute(
            select(OnboardingSessionModel)
            .where(OnboardingSessionModel.tenant_id == workspace_id)
            .order_by(OnboardingSessionModel.created_at.desc())
        )
        model = result.scalars().first()
        return _to_entity(model) if model else None

    async def save(self, session: OnboardingSession) -> OnboardingSession:
        model = OnboardingSessionModel(
            id=session.id,
            tenant_id=session.tenant_id,
            initiated_by_user_id=session.initiated_by_user_id,
            state=session.state.value,
            state_token=session.state_token,
            expires_at=session.expires_at,
            waba_id=session.waba_id,
            business_id=session.business_id,
            phone_number_id=session.phone_number_id,
            access_token_encrypted=session.access_token_encrypted,
            error_code=session.error_code,
            error_message=session.error_message,
        )
        self._session.add(model)
        await self._session.flush()
        await self._session.refresh(model)
        return _to_entity(model)

    async def update(
        self, session: OnboardingSession
    ) -> OnboardingSession:
        await self._session.execute(
            update(OnboardingSessionModel)
            .where(OnboardingSessionModel.id == session.id)
            .values(
                state=session.state.value,
                waba_id=session.waba_id,
                business_id=session.business_id,
                phone_number_id=session.phone_number_id,
                access_token_encrypted=session.access_token_encrypted,
                error_code=session.error_code,
                error_message=session.error_message,
            )
        )
        await self._session.flush()
        result = await self._session.execute(
            select(OnboardingSessionModel).where(
                OnboardingSessionModel.id == session.id
            )
        )
        return _to_entity(result.scalar_one())
