from __future__ import annotations

from collections.abc import AsyncGenerator

import redis.asyncio as aioredis
from fastapi import Request

from app.shared.kernel.config import settings
from app.shared.kernel.exceptions import ServiceUnavailableException

_pool: aioredis.ConnectionPool | None = None


async def init_redis() -> None:
    global _pool
    _pool = aioredis.ConnectionPool.from_url(
        settings.redis_url,
        max_connections=10,
        decode_responses=True,
    )


async def close_redis() -> None:
    global _pool
    if _pool is not None:
        await _pool.disconnect()
        _pool = None


def _get_pool() -> aioredis.ConnectionPool:
    if _pool is None:
        raise ServiceUnavailableException("Redis is not available")
    return _pool


async def get_redis(request: Request) -> AsyncGenerator[aioredis.Redis, None]:
    """FastAPI dependency that yields a Redis connection from the pool."""
    pool = _get_pool()
    client = aioredis.Redis(connection_pool=pool)
    try:
        yield client
    finally:
        await client.aclose()


async def get_redis_client_or_fail() -> aioredis.Redis:
    """Return a Redis client or raise ServiceUnavailableException.

    Used for security-sensitive operations (token blacklist) that must fail-closed
    when Redis is unavailable rather than silently skipping the check.
    """
    pool = _get_pool()
    try:
        client = aioredis.Redis(connection_pool=pool)
        await client.ping()
        return client
    except Exception as exc:
        raise ServiceUnavailableException("Redis is unavailable") from exc


async def get_redis_optional() -> aioredis.Redis | None:
    """Return a Redis client if the pool is available and responsive.

    Returns None if Redis is not configured or unreachable.
    The caller MUST close the returned client via ``await client.aclose()``.
    """
    if _pool is None:
        return None
    try:
        client = aioredis.Redis(connection_pool=_pool)
        await client.ping()
        return client
    except Exception:
        return None


async def is_redis_available() -> bool:
    if _pool is None:
        return False
    try:
        client = aioredis.Redis(connection_pool=_pool)
        await client.ping()
        await client.aclose()
        return True
    except Exception:
        return False
