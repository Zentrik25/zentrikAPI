# Zentrik API

AI-powered WhatsApp automation SaaS. Businesses register, create workspaces, connect WhatsApp via Meta embedded signup, configure AI agents, store business knowledge, receive WhatsApp messages, generate AI replies with guardrails, support human handoff, and track usage.

## Stack

- FastAPI (async), Python 3.12+
- PostgreSQL + SQLAlchemy 2.0 async + Alembic
- Redis
- Celery (default) or Dramatiq
- JWT auth (access + refresh tokens)
- Meta WhatsApp Cloud API
- OpenAI / Anthropic LLM providers
- Stripe (future billing)

## Repo Map

```
app/
  bootstrap/          # App factory, middleware, lifespan, routing
  modules/
    iam/              # Registration, login, JWT, password reset
    tenants/          # Workspaces, memberships
    onboarding/       # Meta embedded signup state machine
    channels/whatsapp/# WhatsApp webhook, message send/receive
    agents/           # AI agent configuration, personality, settings
    knowledge/        # Business knowledge base, documents, FAQs
    inbox/            # Human handoff, conversation assignment
    customers/        # Contact profiles, conversation history
    billing/          # Stripe subscriptions, usage metering
    analytics/        # Message volume, agent performance
    audit/            # Audit logs for compliance
  shared/
    kernel/           # Config, exceptions, enums, security utils
    db/               # Base model, session, unit of work
    api/              # Error responses, deps, middleware
    cache/            # Redis helpers
    clients/          # External API clients (Meta, OpenAI, Stripe)
    tasks/            # Celery/Dramatiq task definitions
    utils/            # General helpers
alembic/              # Migration scripts
docs/                 # Detailed documentation (not auto-loaded)
tests/                # Integration + e2e tests
```

## Coding Rules (non-negotiable)

1. One module = one bounded context. Never import across modules directly — use shared/kernel only.
2. Async SQLAlchemy 2.0 style. No sync sessions.
3. Pydantic v2 models for all request/response schemas.
4. All endpoints return `app/shared/api/responses.py` envelope format.
5. Environment via `app/shared/kernel/config.py` — never `os.getenv` directly.
6. DB migrations via Alembic. Never modify tables without a migration.
7. RLS-ready: every tenant-owned row has `tenant_id`.
8. No hardcoded secrets. Use env vars or secret manager.
9. Type hints on all function signatures.

## Testing

```bash
# All tests
pytest

# Single module
pytest app/modules/iam/tests/

# With coverage
pytest --cov=app/modules/iam --cov-report=term

# Single file
pytest app/modules/iam/tests/test_auth.py -v
```

Coverage target: 80%+ per module.

## Token-Efficient Usage

- **Do not scan the whole repo.** Start from the nearest CLAUDE.md.
- **Inspect only relevant files.** Use Grep/Glob scoped to one module.
- **Prefer small diffs.** One module, one concern, one PR.
- **Never guess; read the specific file.** Before editing, Read the file.
- **Never load all docs.** Docs are for human reference. Read them only if explicitly asked.
- **Never duplicate instructions.** Module CLAUDE.md files are authoritative within their scope.
- **Use .claude/commands/** for structured workflows.
- **Use .claude/rules/** for domain-specific conventions.
- Full architecture details → `docs/system-design.md`.
