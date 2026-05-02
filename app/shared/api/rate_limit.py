from __future__ import annotations

import asyncio
import time
import uuid
from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import AsyncGenerator
from typing import Callable

import redis.asyncio as aioredis
from fastapi import Depends, Request

from app.shared.api.errors import too_many_requests
from app.shared.cache.redis import get_redis_optional
from app.shared.kernel.logging import get_logger

logger = get_logger(__name__)


class RateLimiter(ABC):
    @abstractmethod
    async def is_allowed(
        self, key: str, max_requests: int, window_seconds: int
    ) -> bool: ...


class RedisRateLimiter(RateLimiter):
    """Sliding-window rate limiter backed by a Redis sorted set."""

    def __init__(self, redis: aioredis.Redis) -> None:
        self._redis = redis

    async def is_allowed(
        self, key: str, max_requests: int, window_seconds: int
    ) -> bool:
        now = time.time()
        window_start = now - window_seconds
        member = f"{now}:{uuid.uuid4().hex[:8]}"

        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.zremrangebyscore(key, 0, window_start)
            pipe.zadd(key, {member: now})
            pipe.zcard(key)
            pipe.expire(key, window_seconds + 1)
            _, _, count, _ = await pipe.execute()

        return count <= max_requests


class InMemoryRateLimiter(RateLimiter):
    """Sliding-window rate limiter using an in-process dict with async locking.

    Shared across all requests via a module-level singleton so rate limits
    are enforced globally even when Redis is unavailable.
    """

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._buckets: dict[str, list[float]] = defaultdict(list)

    async def is_allowed(
        self, key: str, max_requests: int, window_seconds: int
    ) -> bool:
        now = time.time()
        window_start = now - window_seconds

        async with self._lock:
            bucket = self._buckets[key]
            self._buckets[key] = [t for t in bucket if t > window_start]
            count = len(self._buckets[key])

            if count >= max_requests:
                return False

            self._buckets[key].append(now)
            return True


_in_memory_limiter: InMemoryRateLimiter | None = None


def _get_in_memory_limiter() -> InMemoryRateLimiter:
    global _in_memory_limiter
    if _in_memory_limiter is None:
        _in_memory_limiter = InMemoryRateLimiter()
    return _in_memory_limiter


def reset_in_memory_limiter() -> None:
    """Clear all rate-limit buckets (use between tests to avoid cross-test pollution)."""
    global _in_memory_limiter
    if _in_memory_limiter is not None:
        _in_memory_limiter._buckets.clear()


async def get_rate_limiter() -> AsyncGenerator[RateLimiter, None]:
    """FastAPI dependency that returns a rate limiter.

    Tries Redis first. Falls back to an in-memory limiter if Redis is
    unavailable, logging a warning so operators know to restore Redis.
    """
    redis = await get_redis_optional()
    if redis is not None:
        try:
            yield RedisRateLimiter(redis)
        finally:
            await redis.aclose()
    else:
        logger.warning("rate_limiter_fallback", reason="Redis unavailable, using in-memory")
        yield _get_in_memory_limiter()


def get_client_ip(request: Request) -> str:
    """Return the real client IP from X-Forwarded-For, falling back to request.client.host."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(
    max_requests: int,
    window_seconds: int,
) -> Callable:
    """FastAPI dependency factory that rate-limits by client IP + path.

    Usage:
        @router.post("/login", dependencies=[Depends(rate_limit(5, 60))])
    """

    async def _limiter(
        request: Request,
        limiter: RateLimiter = Depends(get_rate_limiter),
    ) -> None:
        client_ip = get_client_ip(request)
        key = f"rl:{request.url.path}:{client_ip}"
        if not await limiter.is_allowed(key, max_requests, window_seconds):
            raise too_many_requests(
                f"Rate limit exceeded. {max_requests} requests per {window_seconds}s allowed."
            )

    return _limiter
