from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.modules.iam.domain.entities import User
from app.modules.iam.domain.policies import (
    normalize_email,
    validate_email_format,
    validate_password_strength,
)
from app.modules.iam.domain.repository import UserRepository
from app.modules.iam.infrastructure.password_hasher import PasswordHasher
from app.shared.kernel.exceptions import ConflictException, ValidationException


@dataclass
class RegisterUserCommand:
    email: str
    password: str
    full_name: str


class RegisterUserHandler:
    def __init__(
        self,
        user_repo: UserRepository,
        password_hasher: PasswordHasher,
    ) -> None:
        self._user_repo = user_repo
        self._hasher = password_hasher

    async def handle(self, cmd: RegisterUserCommand) -> User:
        email = normalize_email(cmd.email)

        try:
            validate_email_format(email)
            validate_password_strength(cmd.password)
        except ValueError as exc:
            raise ValidationException(str(exc)) from exc

        existing = await self._user_repo.find_by_email(email)
        if existing is not None:
            raise ConflictException("A user with this email already exists")

        user = User(
            id=uuid.uuid4(),
            email=email,
            full_name=cmd.full_name.strip(),
            password_hash=self._hasher.hash(cmd.password),
            email_verified=False,
            is_active=True,
        )

        return await self._user_repo.save(user)
