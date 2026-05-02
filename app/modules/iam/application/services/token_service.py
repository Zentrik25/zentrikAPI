from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from app.modules.iam.domain.entities import RefreshToken
from app.modules.iam.domain.repository import RefreshTokenRepository
from app.shared.kernel.config import settings
from app.shared.kernel.exceptions import UnauthorizedException
from app.shared.kernel.logging import get_logger
from app.shared.kernel.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_token,
)

logger = get_logger(__name__)


class TokenService:
    def __init__(self, refresh_repo: RefreshTokenRepository) -> None:
        self._refresh_repo = refresh_repo

    # -- Verification / password-reset tokens (stateless JWT) ----------

    def create_verification_token(self, user_id: uuid.UUID) -> str:
        return create_access_token(
            subject=str(user_id),
            extra_claims={"type": "email_verify"},
            expires_delta=timedelta(
                minutes=settings.email_verification_token_expire_minutes
            ),
        )

    @staticmethod
    def decode_verification_token(token: str) -> uuid.UUID:
        claims = decode_token(token)
        if claims.get("type") != "email_verify":
            raise UnauthorizedException("Invalid token type")
        return uuid.UUID(claims["sub"])

    def create_password_reset_token(self, user_id: uuid.UUID) -> str:
        return create_access_token(
            subject=str(user_id),
            extra_claims={"type": "password_reset"},
            expires_delta=timedelta(
                minutes=settings.password_reset_token_expire_minutes
            ),
        )

    @staticmethod
    def decode_password_reset_token(token: str) -> uuid.UUID:
        claims = decode_token(token)
        if claims.get("type") != "password_reset":
            raise UnauthorizedException("Invalid token type")
        return uuid.UUID(claims["sub"])

    # -- Access / refresh token management -----------------------------

    async def issue_tokens(self, user_id: uuid.UUID) -> dict:
        """Issue access + refresh token pair. Creates a new token family."""
        await self._refresh_repo.find_by_user_id_and_revoke_all(user_id)

        family_id = uuid.uuid4()
        access_token = create_access_token(subject=str(user_id))
        raw_refresh = create_refresh_token(
            subject=str(user_id), family_id=str(family_id)
        )

        refresh_token = RefreshToken(
            id=uuid.uuid4(),
            user_id=user_id,
            token_hash=hash_token(raw_refresh),
            family_id=family_id,
            expires_at=datetime.now(UTC)
            + timedelta(days=settings.refresh_token_expire_days),
            created_at=datetime.now(UTC),
        )
        await self._refresh_repo.save(refresh_token)

        return {"access_token": access_token, "refresh_token": raw_refresh}

    async def _issue_rotation(
        self, user_id: uuid.UUID, family_id: uuid.UUID
    ) -> dict:
        """Issue a new token pair inheriting an existing family_id (rotation)."""
        access_token = create_access_token(subject=str(user_id))
        raw_refresh = create_refresh_token(
            subject=str(user_id), family_id=str(family_id)
        )

        refresh_token = RefreshToken(
            id=uuid.uuid4(),
            user_id=user_id,
            token_hash=hash_token(raw_refresh),
            family_id=family_id,
            expires_at=datetime.now(UTC)
            + timedelta(days=settings.refresh_token_expire_days),
            created_at=datetime.now(UTC),
        )
        await self._refresh_repo.save(refresh_token)

        return {"access_token": access_token, "refresh_token": raw_refresh}

    async def revoke_all_user_tokens(self, user_id: uuid.UUID) -> None:
        """Revoke all refresh tokens for a user (force re-login everywhere)."""
        await self._refresh_repo.find_by_user_id_and_revoke_all(user_id)

    async def revoke_refresh_token(self, raw_refresh: str) -> None:
        """Revoke a specific refresh token without issuing a new pair."""
        claims = decode_token(raw_refresh)
        if claims.get("type") != "refresh":
            raise UnauthorizedException("Token type mismatch")
        hashed = hash_token(raw_refresh)
        stored = await self._refresh_repo.find_by_token_hash(hashed)
        if stored is not None:
            await self._refresh_repo.revoke(stored)

    async def rotate_refresh_token(self, raw_refresh: str) -> dict:
        """Validate the refresh token, revoke it, issue a new pair.

        Implements RFC 6819 token family tracking. When a token from a
        rotation chain is reused (already revoked), the entire family is
        revoked -- detecting token theft on first reuse rather than second.
        """
        claims = decode_token(raw_refresh)

        if claims.get("type") != "refresh":
            raise UnauthorizedException("Token type mismatch")

        user_id = uuid.UUID(claims["sub"])
        hashed = hash_token(raw_refresh)

        stored = await self._refresh_repo.find_by_token_hash(hashed)
        if stored is None:
            raw_family = claims.get("family_id")
            if raw_family:
                family_id = uuid.UUID(raw_family)
                await self._refresh_repo.find_by_family_id_and_revoke_all(family_id)
                logger.warning(
                    "Refresh token reuse detected -- possible token theft",
                    user_id=str(user_id),
                    family_id=str(family_id),
                )
            else:
                await self._refresh_repo.find_by_user_id_and_revoke_all(user_id)
            raise UnauthorizedException("Refresh token reuse detected")

        await self._refresh_repo.revoke(stored)
        return await self._issue_rotation(user_id, stored.family_id)
