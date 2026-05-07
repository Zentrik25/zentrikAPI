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
from app.shared.kernel.config import settings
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


# TODO: This rate limiter is not distributed. In a multi-instance deployment,
# each instance maintains its own counter. Replace with Redis-backed rate
# limiting (e.g., slowapi with Redis backend) before scaling beyond a single
# instance.

class InMemoryRateLimiter(RateLimiter):
    """Sliding-window rate limiter using an in-process dict with async locking.

    Shared across all requests via a module-level singleton so rate limits
    are enforced globally even when Redis is unavailable.
    """

    _CLEANUP_INTERVAL = 300  # seconds
    _STALE_TTL = 3600  # remove entries with no recent timestamps after 1 hour

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._buckets: dict[str, list[float]] = defaultdict(list)
        self._last_cleanup: float = 0.0

    async def is_allowed(
        self, key: str, max_requests: int, window_seconds: int
    ) -> bool:
        now = time.time()
        window_start = now - window_seconds

        async with self._lock:
            self._cleanup_stale_entries(now)

            bucket = self._buckets[key]
            self._buckets[key] = [t for t in bucket if t > window_start]
            count = len(self._buckets[key])

            if count >= max_requests:
                return False

            self._buckets[key].append(now)
            return True

    def _cleanup_stale_entries(self, now: float) -> None:
        if now - self._last_cleanup < self._CLEANUP_INTERVAL:
            return
        cutoff = now - self._STALE_TTL
        stale_keys = [
            k for k, v in self._buckets.items()
            if not v or max(v) < cutoff
        ]
        for k in stale_keys:
            del self._buckets[k]
        self._last_cleanup = now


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
    """Return the real client IP.

    Only trusts X-Forwarded-For when the immediate connection comes from a
    known trusted proxy (configured via TRUSTED_PROXY_IPS). Otherwise the
    direct connection IP is used so callers cannot spoof their address by
    injecting an arbitrary X-Forwarded-For header.
    """
    direct_ip = request.client.host if request.client else "unknown"
    if direct_ip in settings.trusted_proxy_ips:
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
    return direct_ip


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
