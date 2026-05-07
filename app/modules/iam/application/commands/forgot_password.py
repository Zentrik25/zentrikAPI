from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.modules.iam.domain.entities import PasswordReset
from app.modules.iam.domain.policies import normalize_email, validate_email_format
from app.modules.iam.domain.repository import PasswordResetRepository, UserRepository
from app.modules.iam.application.services.token_service import TokenService
from app.shared.clients.sendgrid import send_password_reset_email
from app.shared.kernel.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ForgotPasswordCommand:
    email: str


class ForgotPasswordHandler:
    def __init__(
        self,
        user_repo: UserRepository,
        reset_repo: PasswordResetRepository,
        token_service: TokenService,
    ) -> None:
        self._user_repo = user_repo
        self._reset_repo = reset_repo
        self._token_service = token_service

    async def handle(self, cmd: ForgotPasswordCommand) -> None:
        email = normalize_email(cmd.email)
        try:
            validate_email_format(email)
        except ValueError:
            return

        user = await self._user_repo.find_by_email(email)
        if user is None:
            return

        if not user.is_active or user.is_banned:
            return

        await self._reset_repo.invalidate_all_for_user(user.id)

        raw_token = self._token_service.create_password_reset_token(user.id)
        token_hash = self._token_service.hash_token(raw_token)

        reset = PasswordReset(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + timedelta(minutes=60),
            created_at=datetime.now(UTC),
        )
        await self._reset_repo.save(reset)

        try:
            await send_password_reset_email(to=user.email, token=raw_token)
        except Exception:
            logger.exception("password_reset_email_failed", user_id=str(user.id))
        else:
            logger.info("password_reset_email_sent", user_id=str(user.id))
