# Security Conventions

## Secrets

- All secrets via `app/shared/kernel/config.py` (reads env vars)
- Never `os.getenv()` outside config
- Never commit `.env` files
- `.env.example` shows required vars with placeholder values only

## Authentication

- JWT access + refresh token flow (see `rules/auth.md`)
- All non-public endpoints require valid JWT
- Token in `Authorization: Bearer <token>` header

## Authorization

- Tenant scoping: every tenant-owned query filters by `tenant_id` from JWT
- Role-based: ADMIN, EDITOR, AUTHOR, MODERATOR
- Dependency injection enforces at route level, not manually in handlers

## Input Validation

- Every request body validated via Pydantic v2 schemas
- Path/query params validated by FastAPI type hints
- SQL injection prevented by parameterized queries (SQLAlchemy ORM)
- XSS: never render raw user input as HTML

## Webhook Security

- WhatsApp: verify `x-hub-signature-256` on every inbound
- Stripe: verify webhook signature using `STRIPE_WEBHOOK_SECRET`

## Data Protection

- Passwords: bcrypt hashed, never logged
- Meta tokens: encrypted at rest (AES-256 via `shared/kernel/security.py`)
- PII: customer phone numbers — treat as sensitive, log masked
- GDPR: support data export and deletion requests

## Rate Limiting

- Login: 5 attempts/min per IP
- Register: 3/min per IP
- General API: configurable per endpoint via middleware
- Use Redis sliding window or token bucket

## Audit

- All security-relevant actions logged to `app/modules/audit/`
- Include: actor_id, tenant_id, action, resource, timestamp, IP
