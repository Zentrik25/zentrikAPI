from __future__ import annotations

import logging
import sys

import structlog

from app.shared.kernel.config import settings


class _Utf8Printer:
    """File-like wrapper around sys.stdout that survives non-UTF-8 characters.

    structlog's PrintLoggerFactory expects a stream with `write` and `flush`,
    not a callable. On Windows consoles where stdout's encoding can't render
    a character, we fall back to ASCII with replacement.
    """

    def write(self, message: str) -> None:
        try:
            sys.stdout.write(message)
        except UnicodeEncodeError:
            sys.stdout.write(
                message.encode("ascii", errors="replace").decode("ascii")
            )

    def flush(self) -> None:
        sys.stdout.flush()


def configure_logging() -> None:
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
    ]

    if settings.is_development:
        renderer: structlog.types.Processor = structlog.dev.ConsoleRenderer(
            colors=False,
        )
    else:
        renderer = structlog.processors.JSONRenderer(serializer=_json_serializer)

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, settings.log_level.upper(), logging.INFO)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(_Utf8Printer()),
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        force=True,
    )

    if settings.is_development:
        logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)


def _json_serializer(data: object, **kwargs: object) -> bytes:
    import orjson
    return orjson.dumps(data, default=_json_fallback)


def _json_fallback(obj: object) -> str:
    return repr(obj)
