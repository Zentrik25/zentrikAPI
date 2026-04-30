from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from app.modules.iam.domain.entities import RefreshToken
from app.modules.iam.domain.repository import RefreshTokenRepository
from app.shared.kernel.config import settings
from app.shared.kernel.exceptions import UnauthorizedException
from app.shared.kernel.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_token,
)


class TokenService:
    def __init__(self, refresh_repo: RefreshTokenRepository) -> None:
        self._refresh_repo = refresh_repo

    async def issue_tokens(self, user_id: uuid.UUID) -> dict:
        """Issue access + refresh token pair. Revokes all prior refresh tokens for the user."""
        await self._refresh_repo.find_by_user_id_and_revoke_all(user_id)

        access_token = create_access_token(subject=str(user_id))
        raw_refresh = create_refresh_token(subject=str(user_id))

        refresh_token = RefreshToken(
            id=uuid.uuid4(),
            user_id=user_id,
            token_hash=hash_token(raw_refresh),
            expires_at=datetime.now(UTC)
            + timedelta(days=settings.refresh_token_expire_days),
            created_at=datetime.now(UTC),
        )
        await self._refresh_repo.save(refresh_token)

        return {"access_token": access_token, "refresh_token": raw_refresh}

    async def rotate_refresh_token(self, raw_refresh: str) -> dict:
        """Validate the refresh token, revoke it, issue a new pair."""
        claims = decode_token(raw_refresh)

        if claims.get("type") != "refresh":
            raise UnauthorizedException("Token type mismatch")

        user_id = uuid.UUID(claims["sub"])
        hashed = hash_token(raw_refresh)

        stored = await self._refresh_repo.find_by_token_hash(hashed)
        if stored is None:
            await self._refresh_repo.find_by_user_id_and_revoke_all(user_id)
            raise UnauthorizedException("Refresh token reuse detected")

        await self._refresh_repo.revoke(stored)
        return await self.issue_tokens(user_id)
