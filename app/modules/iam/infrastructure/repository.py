from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import select

from app.modules.iam.domain.entities import RefreshToken, User
from app.modules.iam.infrastructure.models import RefreshTokenModel, UserModel


def _to_user(model: UserModel) -> User:
    return User(
        id=model.id,
        email=model.email,
        password_hash=model.password_hash,
        full_name=model.full_name,
        email_verified=model.email_verified,
        is_active=model.is_active,
        is_platform_admin=model.is_platform_admin,
        is_super_admin=model.is_super_admin,
        is_banned=model.is_banned,
        banned_at=model.banned_at,
        banned_reason=model.banned_reason,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def _to_refresh_token(model: RefreshTokenModel) -> RefreshToken:
    return RefreshToken(
        id=model.id,
        user_id=model.user_id,
        token_hash=model.token_hash,
        expires_at=model.expires_at,
        created_at=model.created_at,
        revoked_at=model.revoked_at,
    )


class SqlUserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_id(self, user_id: uuid.UUID) -> User | None:
        result = await self._session.execute(
            select(UserModel).where(UserModel.id == user_id)
        )
        model = result.scalar_one_or_none()
        return _to_user(model) if model else None

    async def find_by_email(self, email: str) -> User | None:
        result = await self._session.execute(
            select(UserModel).where(UserModel.email == email.lower())
        )
        model = result.scalar_one_or_none()
        return _to_user(model) if model else None

    async def save(self, user: User) -> User:
        model = UserModel(
            id=user.id,
            email=user.email.lower(),
            password_hash=user.password_hash,
            full_name=user.full_name,
            email_verified=user.email_verified,
            is_active=user.is_active,
            is_platform_admin=user.is_platform_admin,
            is_super_admin=user.is_super_admin,
            is_banned=user.is_banned,
            banned_at=user.banned_at,
            banned_reason=user.banned_reason,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_user(model)


class SqlRefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, token: RefreshToken) -> RefreshToken:
        model = RefreshTokenModel(
            id=token.id,
            user_id=token.user_id,
            token_hash=token.token_hash,
            expires_at=token.expires_at,
            created_at=token.created_at,
            revoked_at=token.revoked_at,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_refresh_token(model)

    async def find_by_token_hash(
        self, token_hash: str
    ) -> RefreshToken | None:
        result = await self._session.execute(
            select(RefreshTokenModel).where(
                RefreshTokenModel.token_hash == token_hash,
                RefreshTokenModel.revoked_at.is_(None),
            )
        )
        model = result.scalar_one_or_none()
        return _to_refresh_token(model) if model else None

    async def find_by_user_id_and_revoke_all(
        self, user_id: uuid.UUID
    ) -> None:
        await self._session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.user_id == user_id,
                RefreshTokenModel.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )
        await self._session.flush()

    async def revoke(self, token: RefreshToken) -> None:
        await self._session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.id == token.id)
            .values(revoked_at=datetime.now(UTC))
        )
        await self._session.flush()
