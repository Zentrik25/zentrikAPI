from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.onboarding.domain.entities import OnboardingSession, OnboardingState
from app.modules.onboarding.domain.meta_gateway import (
    MetaGateway,
    MetaIntegrationError,
    MetaPhoneNumberInfo,
)
from app.modules.onboarding.domain.repository import OnboardingSessionRepository
from app.modules.onboarding.domain.state_machine import validate_transition
from app.shared.kernel.exceptions import (
    AppException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)


@dataclass
class CompleteOnboardingCommand:
    state_token: str
    code: str
    redirect_uri: str
    actor_user_id: uuid.UUID


class CompleteOnboardingHandler:
    def __init__(
        self,
        sessions: OnboardingSessionRepository,
        meta: MetaGateway,
    ) -> None:
        self._sessions = sessions
        self._meta = meta

    async def handle(
        self, cmd: CompleteOnboardingCommand
    ) -> OnboardingSession:
        session = await self._sessions.find_by_state_token(cmd.state_token)
        if session is None:
            raise NotFoundException("Onboarding session not found")

        if session.initiated_by_user_id != cmd.actor_user_id:
            raise ForbiddenException(
                "Only the user who started onboarding can complete it"
            )

        if session.is_terminal():
            raise ValidationException(
                f"Onboarding session is already in terminal state: {session.state.value}"
            )

        if session.is_expired():
            session.mark_failed(
                error_code="expired",
                error_message="State token expired before callback",
            )
            await self._sessions.update(session)
            raise ValidationException("Onboarding session has expired")

        if session.state is not OnboardingState.STARTED:
            raise ValidationException(
                f"Onboarding session must be in 'started' state, "
                f"currently '{session.state.value}'"
            )

        try:
            return await self._advance(session, cmd)
        except MetaIntegrationError as exc:
            session.mark_failed(error_code=exc.code, error_message=exc.message)
            await self._sessions.update(session)
            raise AppException(
                exc.message,
                status_code=502,
                error_code=exc.code,
            ) from exc

    async def _advance(
        self,
        session: OnboardingSession,
        cmd: CompleteOnboardingCommand,
    ) -> OnboardingSession:
        # 1. STARTED → META_CONNECTED
        token = await self._meta.exchange_code(
            code=cmd.code, redirect_uri=cmd.redirect_uri
        )
        validate_transition(session.state, OnboardingState.META_CONNECTED)
        session.state = OnboardingState.META_CONNECTED
        session.business_id = token.business_id
        session.waba_id = token.waba_id
        # TODO: encrypt before persisting once a real KMS/symmetric key is wired.
        session.access_token_encrypted = token.access_token

        # 2. META_CONNECTED → NUMBER_LINKED
        # Phone numbers are already linked to the WABA by the user during embedded signup.
        # We discover them from the WABA rather than requiring the client to supply an ID.
        numbers: list[MetaPhoneNumberInfo] = await self._meta.get_phone_numbers(
            access_token=token.access_token,
            waba_id=token.waba_id,
        )
        if not numbers:
            raise MetaIntegrationError(
                code="no_phone_numbers",
                message="No phone numbers found in this WhatsApp Business Account. "
                        "Complete the embedded signup flow and add a phone number first.",
            )
        validate_transition(session.state, OnboardingState.NUMBER_LINKED)
        session.state = OnboardingState.NUMBER_LINKED
        session.phone_number_id = numbers[0].phone_number_id

        # 3. NUMBER_LINKED → WEBHOOK_SUBSCRIBED
        await self._meta.subscribe_webhook(
            access_token=token.access_token, waba_id=token.waba_id
        )
        validate_transition(session.state, OnboardingState.WEBHOOK_SUBSCRIBED)
        session.state = OnboardingState.WEBHOOK_SUBSCRIBED

        # 4. WEBHOOK_SUBSCRIBED → COMPLETED
        validate_transition(session.state, OnboardingState.COMPLETED)
        session.state = OnboardingState.COMPLETED

        return await self._sessions.update(session)
