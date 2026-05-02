from __future__ import annotations

NAME_MIN_LENGTH = 1
NAME_MAX_LENGTH = 100
TONE_MAX_LENGTH = 64
TIMEZONE_MAX_LENGTH = 64
DESCRIPTION_MAX_LENGTH = 2000
MESSAGE_MAX_LENGTH = 1000
MODEL_MAX_LENGTH = 64
KEYWORD_MAX_LENGTH = 64
TOPIC_MAX_LENGTH = 128
KEYWORDS_MAX_COUNT = 50
TOPICS_MAX_COUNT = 50

TEMPERATURE_MIN = 0.0
TEMPERATURE_MAX = 1.0
MAX_TOKENS_MIN = 1
MAX_TOKENS_MAX = 8192


def validate_name(name: str) -> None:
    cleaned = name.strip()
    if len(cleaned) < NAME_MIN_LENGTH or len(cleaned) > NAME_MAX_LENGTH:
        raise ValueError(
            f"Name must be between {NAME_MIN_LENGTH} and {NAME_MAX_LENGTH} characters"
        )


def validate_temperature(value: float) -> None:
    if value < TEMPERATURE_MIN or value > TEMPERATURE_MAX:
        raise ValueError(
            f"Temperature must be between {TEMPERATURE_MIN} and {TEMPERATURE_MAX}"
        )


def validate_max_tokens(value: int) -> None:
    if value < MAX_TOKENS_MIN or value > MAX_TOKENS_MAX:
        raise ValueError(
            f"max_tokens must be between {MAX_TOKENS_MIN} and {MAX_TOKENS_MAX}"
        )


def normalize_keywords(values: list[str]) -> list[str]:
    """Trim, drop empties, dedupe (case-insensitive), preserve order."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in values:
        cleaned = raw.strip()
        if not cleaned:
            continue
        if len(cleaned) > KEYWORD_MAX_LENGTH:
            raise ValueError(
                f"Keyword '{cleaned[:20]}...' exceeds {KEYWORD_MAX_LENGTH} characters"
            )
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(cleaned)
    if len(out) > KEYWORDS_MAX_COUNT:
        raise ValueError(f"At most {KEYWORDS_MAX_COUNT} keywords allowed")
    return out


def normalize_topics(values: list[str]) -> list[str]:
    """Trim, drop empties, dedupe (case-insensitive), preserve order."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in values:
        cleaned = raw.strip()
        if not cleaned:
            continue
        if len(cleaned) > TOPIC_MAX_LENGTH:
            raise ValueError(
                f"Topic '{cleaned[:20]}...' exceeds {TOPIC_MAX_LENGTH} characters"
            )
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(cleaned)
    if len(out) > TOPICS_MAX_COUNT:
        raise ValueError(f"At most {TOPICS_MAX_COUNT} topics allowed")
    return out
