from __future__ import annotations

import time

import redis.asyncio as aioredis

from app.shared.kernel.exceptions import UnauthorizedException
from app.shared.kernel.security import decode_token, hash_token


async def add_to_blacklist(redis: aioredis.Redis, token: str) -> None:
    """Blacklist an access token in Redis with TTL = remaining validity."""
    try:
        claims = decode_token(token)
        exp = claims.get("exp", 0)
        ttl = max(0, int(exp - time.time()))
    except (UnauthorizedException, Exception):
        return
    if ttl > 0:
        key = f"bl:{hash_token(token)}"
        await redis.set(key, "1", ex=ttl)


async def is_blacklisted(redis: aioredis.Redis, token: str) -> bool:
    """Return True if the access token has been blacklisted."""
    key = f"bl:{hash_token(token)}"
    return await redis.exists(key) == 1
