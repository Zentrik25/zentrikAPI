# Auth Conventions

## JWT

- Access token: 15 min, short-lived
- Refresh token: 7 days, rotated on use, stored hashed
- Token payload: `{sub: user_id, tid: tenant_id, role: role_name}`
- Blacklist on logout via Redis (TTL = token expiry)
- Encode/decode via `app/shared/kernel/security.py`

## Password

- bcrypt via `passlib`, work factor 12
- Min 8 chars, at least 1 uppercase, 1 digit
- Reset tokens: 1 hour TTL, single-use, stored hashed

## Dependencies

From `app/shared/api/deps.py`:

| Dependency | Returns | Use When |
|---|---|---|
| `get_db` | `AsyncSession` | Any DB endpoint |
| `get_current_user` | `User` | Authenticated only |
| `get_current_tenant` | `Tenant` | Tenant-scoped endpoints |
| `require_role(role)` | `User` | Role-gated endpoints |

## Middleware

- Auth middleware in `app/bootstrap/middleware.py`
- Validates JWT on every request (except public routes)
- Injects `request.state.user`, `request.state.tenant`

## Rules

- Never trust client-provided user_id — always from JWT
- Tenant scope enforced at the dependency level, not manually
- Admin-only endpoints explicitly checked via `require_role(ADMIN)`
- All auth errors return 401, not 403 (don't reveal existence)
- Rate limit login/register: 5/min per IP
