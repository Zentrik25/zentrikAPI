# Zentrik API — Staging Deployment Checklist

## Pre-Deploy Verification

- [ ] **All tests pass**: `pytest app/ --tb=short`
- [ ] **Coverage >= 80%**: `pytest app/ --cov=app --cov-fail-under=80 --cov-report=term`
- [ ] **Type check passes**: `mypy app/`
- [ ] **Lint passes**: `ruff check . && ruff format --check .`
- [ ] **Security scan clean**: `bandit -r app/ -ll`
- [ ] **Dependencies audited**: `pip-audit`
- [ ] **All migrations are committed**: `alembic heads` shows a single head
- [ ] **No uncommitted changes**: `git status` is clean
- [ ] **`.env.example` is up to date** with all required environment variables
- [ ] **Feature flags are correct** (check `app/modules/admin/infrastructure/kill_switch.py`)

## Environment Variables

Verify the following are set in the deployment environment:

### Required
| Variable | Purpose |
|----------|---------|
| `JWT_SECRET_KEY` | JWT signing key (min 32 chars, random) |
| `DATABASE_URL` | PostgreSQL connection string (`postgresql+asyncpg://...`) |
| `REDIS_URL` | Redis connection string (`redis://...`) |
| `APP_ENV` | Must be `staging` or `production` |

### Optional (feature-dependent)
| Variable | Required When |
|----------|--------------|
| `OPENAI_API_KEY` | AI auto-reply is enabled |
| `ANTHROPIC_API_KEY` | Using Anthropic models |
| `META_APP_SECRET` | WhatsApp webhook is active |
| `WHATSAPP_WEBHOOK_VERIFY_TOKEN` | WhatsApp webhook is active |
| `SENDGRID_API_KEY` | Sending transactional emails |
| `STRIPE_SECRET_KEY` | Billing is active |
| `STRIPE_WEBHOOK_SECRET` | Billing is active |
| `SENTRY_DSN` | Error monitoring is configured |

## Database

- [ ] **PostgreSQL 16+** is running and accessible
- [ ] **Migrations have been applied**: `alembic upgrade head`
- [ ] **Only required indexes exist** (no migration drift)
- [ ] **Connection pool** is sized appropriately (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`)
- [ ] **RLS-ready**: all tenant-scoped tables have `tenant_id` with FK to `tenants`

## Redis

- [ ] **Redis 7+** is running and accessible
- [ ] **Rate limiting** is configured (per-endpoint via `rate_limit()` dependency)
- [ ] **Token blacklist** Redis instance is separate or same (config-driven)

## Security

- [ ] **CORS origins** are set to the production frontend URL (not `*`)
- [ ] **Trusted hosts** are configured (`TRUSTED_HOSTS`)
- [ ] **HSTS** is enabled in production (via `SecurityHeadersMiddleware`)
- [ ] **JWT secret** is rotated from any development value
- [ ] **All API keys** are rotated from development values
- [ ] **Rate limiting** is applied to auth endpoints (login: 5/min, register: 3/min)
- [ ] **API documentation** is disabled in production (`debug=false`)
- [ ] **Meta webhook signature verification** is enabled (`META_APP_SECRET` set)
- [ ] **Stripe webhook signature verification** is enabled (`STRIPE_WEBHOOK_SECRET` set)

## Post-Deploy Verification

### Smoke Tests
- [ ] `GET /health` → 200
- [ ] `GET /ready` → 200
- [ ] `GET /api/v1/health` → 200
- [ ] `POST /api/v1/auth/register` → 201
- [ ] `POST /api/v1/auth/login` → 200
- [ ] `GET /api/v1/auth/me` → 200 (with Bearer token)
- [ ] `POST /api/v1/workspaces` → 201
- [ ] `GET /openapi.json` → 200 (or 404 if docs disabled)

### WhatsApp Flow
- [ ] WhatsApp webhook verification challenge returns `hub.challenge`
- [ ] Inbound message webhook returns 200 (even without valid signature in staging)
- [ ] Outbound send attempts are queued/recorded

### AI Pipeline
- [ ] Agent can be created via API
- [ ] Knowledge entries can be created
- [ ] Prompt builder produces non-empty output
- [ ] Guardrail engine catches blocked topics / PII / forbidden advice

### Billing
- [ ] Subscribe endpoint works (with or without Stripe depending on config)
- [ ] Usage counters increment correctly
- [ ] Plan limits are enforced

## Rollback Plan

1. If migrations introduced breaking schema changes: `alembic downgrade -1`
2. If app crashes after deploy: revert to previous git commit
3. If Redis is unreachable: app falls back to in-memory rate limiter (degraded but functional)

## Monitoring

- [ ] **Sentry** is receiving events (if configured)
- [ ] **Structured logs** are being shipped to your log aggregator
- [ ] **Health check** endpoint is being pinged by your load balancer / orchestrator
- [ ] **Request latency** is within acceptable range (p95 < 500ms for webhook, p95 < 2s for AI replies)

## Definition of Production Ready

A module is **production ready** when:

1. All tests pass with ≥80% coverage
2. Type checking passes (`mypy strict`)
3. Linting passes (`ruff check`)
4. Security scan passes (`bandit`)
5. Migrations are committed and reversible (`downgrade()` works)
6. Tenant isolation is tested (cross-tenant access returns 404/403)
7. Auth is enforced on all non-public endpoints
8. Rate limiting is applied to all auth endpoints
9. Structured logging is in place (no `print()`)
10. Error responses use the standard envelope
11. Request IDs are propagated in all responses
12. Webhook signatures are verified
13. Stripe webhook idempotency is handled
14. Kill switches exist for critical features
