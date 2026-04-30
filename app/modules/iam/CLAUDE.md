# IAM Module

Identity and access management: registration, login, JWT issuance/refresh, password reset, email verification.

## Boundaries

- Owns: `users` table, `refresh_tokens` table, `password_resets` table
- Does NOT own: tenant memberships (→ tenants module), roles (→ tenants module)
- Depends on: `app/shared/kernel/security.py` for hashing, `app/shared/kernel/config.py` for JWT settings

## Files to Inspect First

1. `app/modules/iam/api/router.py` — endpoint wiring
2. `app/modules/iam/api/schemas.py` — request/response models
3. `app/modules/iam/domain/models.py` — User ORM model
4. `app/modules/iam/domain/services.py` — auth logic (hash, verify, issue token)
5. `app/modules/iam/infrastructure/repository.py` — DB queries
6. `app/shared/kernel/security.py` — JWT encode/decode, password hashing

## Local Rules

- Never store plaintext passwords. Use `passlib` bcrypt via `shared/kernel/security.py`.
- Access tokens: 15 min. Refresh tokens: 7 days, rotated on use.
- Token blacklisting via Redis on logout.
- Rate limit login/register endpoints.

## Test Commands

```bash
pytest app/modules/iam/tests/ -v
pytest --cov=app/modules/iam --cov-report=term
```

## Do Not Touch

- `app/shared/kernel/security.py` — shared across all modules, change carefully
- `app/bootstrap/` — app wiring, not IAM-specific
- Other modules' auth checks — use `app/shared/api/deps.py` dependencies
