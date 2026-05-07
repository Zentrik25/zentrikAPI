from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.iam.domain.entities import User
from app.modules.iam.domain.policies import (
    normalize_email,
    validate_email_format,
    validate_password_strength,
)
from app.modules.iam.domain.repository import RefreshTokenRepository, UserRepository
from app.modules.iam.infrastructure.password_hasher import PasswordHasher
from app.shared.kernel.exceptions import (
    ConflictException,
    UnauthorizedException,
    ValidationException,
)


@dataclass
class UpdateProfileCommand:
    user_id: uuid.UUID
    full_name: str | None = None
    email: str | None = None
    current_password: str | None = None
    new_password: str | None = None


class UpdateProfileHandler:
    def __init__(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
        refresh_repo: RefreshTokenRepository,
    ) -> None:
        self._user_repo = user_repo
        self._hasher = password_hasher
        self._refresh_repo = refresh_repo

    async def handle(self, cmd: UpdateProfileCommand) -> User:
        user = await self._user_repo.find_by_id(cmd.user_id)
        if user is None or not user.is_active:
            raise ValidationException("User not found")

        sensitive_change = cmd.email is not None or cmd.new_password is not None

        if sensitive_change:
            if not cmd.current_password:
                raise ValidationException(
                    "Current password is required to change email or password"
                )
            if not self._hasher.verify(cmd.current_password, user.password_hash):
                raise UnauthorizedException("Current password is incorrect")

        if cmd.email is not None:
            email = normalize_email(cmd.email)
            try:
                validate_email_format(email)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc
            existing = await self._user_repo.find_by_email(email)
            if existing is not None and existing.id != cmd.user_id:
                raise ConflictException("A user with this email already exists")
        else:
            email = None

        if cmd.new_password is not None:
            try:
                validate_password_strength(cmd.new_password)
            except ValueError as exc:
                raise ValidationException(str(exc)) from exc
            password_hash = self._hasher.hash(cmd.new_password)
        else:
            password_hash = None

        full_name = cmd.full_name.strip() if cmd.full_name is not None else None

        user.update_profile(
            full_name=full_name,
            email=email,
            password_hash=password_hash,
        )

        updated = await self._user_repo.update(user)

        if sensitive_change:
            await self._refresh_repo.find_by_user_id_and_revoke_all(cmd.user_id)

        return updated
