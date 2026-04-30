# Shared Code

Cross-cutting concerns: kernel, DB layer, API utilities, cache, external clients, background tasks, general utilities.

## Boundaries

- `shared/kernel/` — config, exceptions, enums, security (JWT, hashing), logging, constants
- `shared/db/` — SQLAlchemy base model, async session factory, unit of work pattern
- `shared/api/` — error response envelope, Pydantic response models, dependency injection, middleware
- `shared/cache/` — Redis connection pool, cache decorators, key generation
- `shared/clients/` — HTTP clients for Meta, OpenAI, Anthropic, Stripe, etc.
- `shared/tasks/` — Celery/Dramatiq app instance, task base classes, result backends
- `shared/utils/` — date helpers, string utils, validators, file handling

## Files to Inspect First

1. `app/shared/kernel/config.py` — all env vars, settings classes
2. `app/shared/kernel/exceptions.py` — exception hierarchy
3. `app/shared/kernel/security.py` — JWT encode/decode, password hashing
4. `app/shared/db/session.py` — async session factory
5. `app/shared/db/base.py` — declarative base, mixins (TimestampMixin, TenantMixin)
6. `app/shared/api/responses.py` — API response envelope
7. `app/shared/api/errors.py` — error response helpers
8. `app/shared/api/deps.py` — FastAPI dependency injection (get_db, get_current_user, etc.)

## Local Rules

- Config is the single source of truth for all settings. No `os.getenv` anywhere else.
- All exceptions extend `AppException` from `kernel/exceptions.py`.
- All API responses use the standard envelope: `{success, data, error, meta}`.
- DB operations use the unit of work pattern for transactions.
- Client wrappers handle retries, timeouts, and error mapping.

## Test Commands

```bash
pytest tests/shared/ -v
```

## Do Not Touch

- Module-specific logic — keep shared code generic
- Business rules — those belong in domain modules
