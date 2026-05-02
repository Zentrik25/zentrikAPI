from __future__ import annotations

import os
import time
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-token-blacklist")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

from app.shared.cache.token_blacklist import add_to_blacklist
from app.shared.kernel.security import create_access_token


class TestAddToBlacklist:
    async def test_expired_token_does_not_raise(self) -> None:
        """Calling add_to_blacklist with an already-expired token returns cleanly."""
        expired_token = create_access_token(
            subject="test-user-id",
            expires_delta=timedelta(seconds=-1),
        )
        # Ensure the token is actually expired.
        time.sleep(0.01)

        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock()

        # Must not raise.
        await add_to_blacklist(mock_redis, expired_token)

        # Redis set must NOT be called for an expired token.
        mock_redis.set.assert_not_called()

    async def test_valid_token_is_blacklisted(self) -> None:
        """A valid (non-expired) access token is stored in Redis with a TTL."""
        valid_token = create_access_token(
            subject="test-user-id",
            expires_delta=timedelta(minutes=15),
        )

        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock()

        await add_to_blacklist(mock_redis, valid_token)

        mock_redis.set.assert_called_once()
        args, kwargs = mock_redis.set.call_args
        assert args[0].startswith("bl:")
        assert args[1] == "1"
        assert "ex" in kwargs
        assert kwargs["ex"] > 0
