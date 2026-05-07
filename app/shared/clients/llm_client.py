from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from anthropic import AsyncAnthropic
from openai import AsyncOpenAI

from app.shared.kernel.config import settings
from app.shared.kernel.exceptions import ServiceUnavailableException

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Available models per provider — used by admin UI for model selection
# ---------------------------------------------------------------------------
PROVIDER_MODELS: dict[str, list[str]] = {
    "openai": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"],
    "anthropic": ["claude-opus-4-7", "claude-sonnet-4-6", "claude-haiku-4-5-20251001"],
    "deepseek": ["deepseek-chat", "deepseek-reasoner"],
}

_RETRY_ATTEMPTS = 3
_RETRY_BASE_DELAY = 1.0  # seconds


# ---------------------------------------------------------------------------
# Data transfer objects
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TokenUsage:
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


@dataclass(frozen=True)
class LLMRequest:
    system: str
    messages: list[dict[str, str]]
    model: str
    temperature: float
    max_tokens: int


@dataclass(frozen=True)
class LLMResponse:
    text: str
    usage: TokenUsage
    model: str
    provider: str


# ---------------------------------------------------------------------------
# Provider protocol
# ---------------------------------------------------------------------------


@runtime_checkable
class LLMProviderClient(Protocol):
    async def complete(self, request: LLMRequest) -> LLMResponse: ...


# ---------------------------------------------------------------------------
# Retry helper
# ---------------------------------------------------------------------------


async def _with_retry(coro_factory, *, attempts: int = _RETRY_ATTEMPTS) -> LLMResponse:
    last_exc: Exception | None = None
    for attempt in range(attempts):
        try:
            return await coro_factory()
        except ServiceUnavailableException:
            raise
        except Exception as exc:
            last_exc = exc
            if attempt < attempts - 1:
                delay = _RETRY_BASE_DELAY * (2**attempt)
                logger.warning("LLM call failed (attempt %d/%d): %s — retrying in %.1fs", attempt + 1, attempts, exc, delay)
                await asyncio.sleep(delay)
    raise ServiceUnavailableException(f"LLM call failed after {attempts} attempts: {last_exc}") from last_exc


# ---------------------------------------------------------------------------
# OpenAI provider
# ---------------------------------------------------------------------------


class OpenAILLMClient:
    def __init__(self) -> None:
        if not settings.openai_api_key:
            raise ServiceUnavailableException("OpenAI API key is not configured (OPENAI_API_KEY)")
        self._client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            organization=settings.openai_org_id,
            timeout=30.0,
        )

    async def complete(self, request: LLMRequest) -> LLMResponse:
        messages: list[dict[str, str]] = [{"role": "system", "content": request.system}] + request.messages

        async def _call() -> LLMResponse:
            response = await self._client.chat.completions.create(
                model=request.model,
                messages=messages,  # type: ignore[arg-type]
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )
            choice = response.choices[0]
            usage = response.usage
            return LLMResponse(
                text=choice.message.content or "",
                usage=TokenUsage(
                    prompt_tokens=usage.prompt_tokens if usage else 0,
                    completion_tokens=usage.completion_tokens if usage else 0,
                    total_tokens=usage.total_tokens if usage else 0,
                ),
                model=response.model,
                provider="openai",
            )

        return await _with_retry(_call)


# ---------------------------------------------------------------------------
# Anthropic provider
# ---------------------------------------------------------------------------


class AnthropicLLMClient:
    def __init__(self) -> None:
        if not settings.anthropic_api_key:
            raise ServiceUnavailableException("Anthropic API key is not configured (ANTHROPIC_API_KEY)")
        self._client = AsyncAnthropic(
            api_key=settings.anthropic_api_key,
            timeout=30.0,
        )

    async def complete(self, request: LLMRequest) -> LLMResponse:
        async def _call() -> LLMResponse:
            response = await self._client.messages.create(
                model=request.model,
                system=request.system,
                messages=request.messages,  # type: ignore[arg-type]
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )
            text = "".join(block.text for block in response.content if hasattr(block, "text"))
            return LLMResponse(
                text=text,
                usage=TokenUsage(
                    prompt_tokens=response.usage.input_tokens,
                    completion_tokens=response.usage.output_tokens,
                    total_tokens=response.usage.input_tokens + response.usage.output_tokens,
                ),
                model=response.model,
                provider="anthropic",
            )

        return await _with_retry(_call)


# ---------------------------------------------------------------------------
# DeepSeek provider (OpenAI-compatible API)
# ---------------------------------------------------------------------------


class DeepSeekLLMClient:
    _BASE_URL = "https://api.deepseek.com"

    def __init__(self) -> None:
        if not settings.deepseek_api_key:
            raise ServiceUnavailableException("DeepSeek API key is not configured (DEEPSEEK_API_KEY)")
        self._client = AsyncOpenAI(
            api_key=settings.deepseek_api_key,
            base_url=self._BASE_URL,
            timeout=30.0,
        )

    async def complete(self, request: LLMRequest) -> LLMResponse:
        messages: list[dict[str, str]] = [{"role": "system", "content": request.system}] + request.messages

        async def _call() -> LLMResponse:
            response = await self._client.chat.completions.create(
                model=request.model,
                messages=messages,  # type: ignore[arg-type]
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )
            choice = response.choices[0]
            usage = response.usage
            return LLMResponse(
                text=choice.message.content or "",
                usage=TokenUsage(
                    prompt_tokens=usage.prompt_tokens if usage else 0,
                    completion_tokens=usage.completion_tokens if usage else 0,
                    total_tokens=usage.total_tokens if usage else 0,
                ),
                model=response.model,
                provider="deepseek",
            )

        return await _with_retry(_call)


# ---------------------------------------------------------------------------
# Factory — lazily cached per provider type with TTL-based eviction
# ---------------------------------------------------------------------------

_CACHE_TTL = 3600  # seconds — clients are re-created after 1 hour

_client_cache: dict[str, LLMProviderClient] = {}
_cache_timestamps: dict[str, float] = {}
_cache_hits: int = 0
_cache_misses: int = 0


def _is_cache_valid(key: str) -> bool:
    if key not in _client_cache:
        return False
    inserted = _cache_timestamps.get(key, 0)
    return (time.time() - inserted) < _CACHE_TTL


def get_llm_client(provider: str) -> LLMProviderClient:
    """Return a cached LLM client for the given provider name."""
    global _cache_hits, _cache_misses

    if _is_cache_valid(provider):
        _cache_hits += 1
        return _client_cache[provider]

    _cache_misses += 1
    match provider:
        case "openai":
            client: LLMProviderClient = OpenAILLMClient()
        case "anthropic":
            client = AnthropicLLMClient()
        case "deepseek":
            client = DeepSeekLLMClient()
        case _:
            raise ServiceUnavailableException(
                f"Unknown LLM provider: '{provider}'. "
                f"Choose from: {list(PROVIDER_MODELS)}"
            )
    _client_cache[provider] = client
    _cache_timestamps[provider] = time.time()
    return client


def invalidate_client_cache() -> None:
    """Remove all cached LLM clients so the next call re-creates them.

    Call this whenever a workspace's LLM provider settings are updated
    (e.g., API key rotation).
    """
    global _cache_hits, _cache_misses
    _client_cache.clear()
    _cache_timestamps.clear()
    _cache_hits = 0
    _cache_misses = 0


def cache_info() -> dict:
    """Return cache statistics for monitoring (admin-only debug endpoint)."""
    return {
        "size": len(_client_cache),
        "hits": _cache_hits,
        "misses": _cache_misses,
        "ttl_seconds": _CACHE_TTL,
        "keys": list(_client_cache.keys()),
    }
