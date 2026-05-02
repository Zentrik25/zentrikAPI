# Zentrik API — Security & Production Readiness Fix Prompts

Copy/paste each prompt into Claude Code. Ordered by priority.

---

## Critical

### FIX-01: Rotate leaked credentials and purge from git history
```
The .env file was committed to git in commit 07c6f67 containing real credentials:
DATABASE_URL with password and JWT_SECRET_KEY. 

1) Generate a new JWT secret: python -c "import secrets; print(secrets.token_urlsafe(32))" and update .env JWT_SECRET_KEY
2) Change the PostgreSQL password for the postgres user
3) Update .env DATABASE_URL with the new password
4) Use git filter-repo or git filter-branch to purge .env from all commits, or since this is an early-stage private repo with only 4 commits, consider just squashing history
5) Verify with: git log -- .env (should show nothing)
```

---

## High

### FIX-02: Fix JWT secret from "change-me" to a real generated secret
```
The JWT_SECRET_KEY in .env is set to "change-me", which is trivially guessable.
Generate a cryptographically random 256-bit secret and update .env:

python -c "import secrets; print(secrets.token_urlsafe(32))"

Update .env line 11: JWT_SECRET_KEY=<generated-value>
```

### FIX-03: Switch tokens from JSON body to HttpOnly cookies
```
In app/modules/iam/api/router.py, the /login endpoint (lines 105-119) and /refresh endpoint (lines 122-129)
return access_token and refresh_token in the JSON response body. This forces clients to store tokens in
localStorage, making them vulnerable to XSS.

Change to set tokens as HttpOnly cookies:
- Create a helper in app/shared/api/ that sets __Host-access-token and __Host-refresh-token cookies
  with HttpOnly, Secure, SameSite=Strict, Path=/api/v1/auth, Max-Age matching token expiry
- Update /login, /refresh to set cookies instead of returning tokens in body
- Update /logout to clear those cookies
- Update get_access_token dependency in app/shared/api/deps.py to read from cookie first, then
  fall back to Authorization header for backwards compatibility
- Keep the JSON body response for mobile/native clients (add a query param ?format=json or check Accept header)

Only do this if the frontend is a browser app. If mobile-only, skip this fix.
```

### FIX-04: Encrypt WhatsApp access tokens at rest
```
The WhatsApp config model in app/modules/channels/whatsapp/infrastructure/models.py has a column
named "access_token_encrypted" but the token is stored in plaintext. No encryption code references
WHATSAPP_TOKEN_ENCRYPTION_KEY from config.

1) Add encrypt/decrypt functions to app/shared/kernel/security.py:
   - encrypt_token(plain: str, key: str) -> str using AES-256-GCM via cryptography library
   - decrypt_token(ciphertext: str, key: str) -> str

2) In the WhatsApp config repository (app/modules/channels/whatsapp/infrastructure/repository.py),
   encrypt the token before storing and decrypt after reading

3) Add a migration to encrypt any existing plaintext tokens in the database (or add a script)

4) Add cryptography to pyproject.toml if not already present
```

### FIX-05: Fix alembic migration two-heads problem
```
Running "alembic heads" shows two heads: f5060708_0501 (inbox) and a1b2c3d4e501 (password_resets).
Both have down_revision = "e4f506070402".

Option A — rebase the password_resets migration:
1) Read alembic/versions/a1b2c3d4e501_iam_create_password_resets_table.py
2) Change down_revision from "e4f506070402" to "f5060708_0501"
3) Run "alembic upgrade heads" to verify the chain is now linear

Option B — create a merge migration:
1) Run "alembic merge heads -m 'merge_inbox_and_password_resets'"
2) Verify with "alembic history"

Pick option A since the two migrations are independent (inbox vs IAM) and ordering doesn't matter.
```

### FIX-06: Add Docker, docker-compose, and production config
```
This project has no containerization.

1) Create Dockerfile at repo root:
   - Base: python:3.12-slim
   - Install dependencies from pyproject.toml
   - Copy app code
   - Run with gunicorn + uvicorn workers (not uvicorn directly)
   - Non-root user for security
   - HEALTHCHECK instruction

2) Create docker-compose.yml:
   - api service (the Dockerfile)
   - postgres service (postgres:16)
   - redis service (redis:7-alpine)
   - celery-worker service
   - celery-beat service (if needed)
   - Networks, volumes, health checks

3) Add gunicorn to pyproject.toml dependencies

4) Create .env.production.example with production-appropriate defaults
```

### FIX-07: Add Sentry error tracking
```
There is no error tracking/aggregation in the app. Unhandled exceptions are only logged locally.

1) Add sentry-sdk to pyproject.toml
2) In app/bootstrap/lifespan.py startup, initialize Sentry:
   - Read SENTRY_DSN from config (add to config.py)
   - Set environment from APP_ENV
   - Configure traces_sample_rate (0.1 in production, 1.0 in dev)
   - Enable structured logging integration with structlog
3) Add SENTRY_DSN to .env and .env.example
4) Test by adding a temporary /sentry-debug endpoint that raises an exception
```

### FIX-08: Add CI/CD pipeline
```
There is no CI configuration anywhere.

Create .github/workflows/ci.yml:
- Trigger: push to main, PRs to main
- Jobs:
  1. Lint: ruff check + ruff format --check
  2. Type check: mypy app/
  3. Test: pytest with coverage (services: postgres + redis)
  4. Security: bandit -r app/ + pip-audit or safety check
- PostgreSQL and Redis service containers for the test job
- Coverage report uploaded as artifact
- Fail on coverage below 80%

Also create .github/workflows/deploy.yml (skeleton) for future deployment.
```

---

## Medium

### FIX-09: Token blacklist should fail-closed when Redis is down
```
In app/shared/api/deps.py lines 46-52, the token blacklist check uses get_redis_optional()
which returns None when Redis is unavailable, silently accepting any token including revoked ones.

Change the logic in get_current_user_id:
- Use get_redis (not optional) for the blacklist check
- If Redis is unavailable, return 503 Service Unavailable rather than silently allowing
  potentially revoked tokens
- Alternatively: require direct DB check of revoked tokens as fallback

In app/modules/iam/api/router.py /logout endpoint (line 186), do the same.
```

### FIX-10: Add in-memory rate limiter fallback when Redis is down
```
In app/shared/api/rate_limit.py, the rate limiter requires Redis via Depends(get_redis)
and crashes with ServiceUnavailableException when Redis is down. This makes login, register,
and forgot-password endpoints completely unavailable.

1) Add a RateLimiter protocol/ABC in app/shared/api/rate_limit.py
2) Implement RedisRateLimiter (the current one)
3) Implement InMemoryRateLimiter using a thread-safe dict with TTL cleanup
4) Create a get_rate_limiter dependency that:
   - Tries Redis first
   - Falls back to InMemoryRateLimiter if Redis is down
   - Logs a warning on fallback
5) Update all endpoints using Depends(rate_limit(...)) to use the new dependency
```

### FIX-11: Strengthen password policy
```
In app/modules/iam/domain/policies.py lines 6-16, password validation only requires:
- 8+ characters, 1 uppercase, 1 digit
This allows weak passwords like "Password1".

Enhance to require all of:
- Minimum 12 characters (change from 8)
- At least 1 uppercase letter
- At least 1 lowercase letter (new)
- At least 1 digit
- At least 1 special character from !@#$%^&*()_+-=[]{}|;':",./<>?
- Reject sequential characters (e.g., "abcd", "1234")
- Reject common passwords (check against a top-1000 list, or use the haveibeenpwned API/k-anonymity check)

Also update the error message to list all requirements clearly.
```

### FIX-12: Add security headers middleware
```
No security headers are set on responses.

Create app/shared/api/middleware/security_headers.py with a middleware that sets:
- X-Content-Type-Options: nosniff
- X-Frame-Options: DENY (or SAMEORIGIN if admin panel uses iframes)
- X-XSS-Protection: 1; mode=block
- Strict-Transport-Security: max-age=31536000; includeSubDomains; preload (production only)
- Referrer-Policy: strict-origin-when-cross-origin
- Permissions-Policy: camera=(), microphone=(), geolocation=()
- Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' (tighten per app needs)

Register it in app/bootstrap/middleware.py after CORSMiddleware.

Also add TrustedHostMiddleware from starlette:
- Set allowed_hosts to settings.allowed_origins (parsed domains)
- Add TRUSTED_HOSTS env var to config.py
```

### FIX-13: Tighten CORS for production
```
In app/bootstrap/middleware.py lines 26-32, CORS is configured with:
- allow_methods=["*"]
- allow_headers=["*"]
- allow_credentials=True

For production:
1) Restrict allow_methods to the actual methods used: ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
2) Restrict allow_headers to the actual headers needed, or at minimum remove the wildcard when
   allow_credentials=True (this is actually a CORS spec violation — credentials + wildcard headers
   are incompatible in some browsers)
3) Add a check: if allow_credentials is True, log a warning if allow_origins contains "*"
4) Add allowed_origins production values to .env.example
```

### FIX-14: Add readiness probe that checks dependencies
```
In app/modules/health/api/router.py, GET /health returns {"status": "ok"} without checking DB or Redis.

1) Add GET /ready (or GET /health/ready) endpoint that:
   - Pings the database (SELECT 1)
   - Pings Redis (PING)
   - Returns {"status": "ok", "database": "ok", "redis": "ok"} or
     {"status": "degraded", "database": "ok", "redis": "unavailable"} with 503
   - Timeout each check at 2 seconds

2) Keep GET /health as the simple liveness probe (it's fine for that)
```

### FIX-15: Write comprehensive IAM auth tests
```
The IAM module only has test_password_reset.py. Critical auth flows have zero tests.

Write tests in app/modules/iam/tests/:

test_auth_api.py:
- POST /login — valid credentials returns 200 + tokens
- POST /login — invalid password returns 401
- POST /login — non-existent user returns 401 (don't reveal which is wrong)
- POST /login — rate limited after 5 attempts
- POST /register — valid data returns 201
- POST /register — duplicate email returns 409
- POST /register — weak password returns 422
- POST /register — rate limited after 3 attempts
- POST /refresh — valid refresh token returns new pair
- POST /refresh — expired refresh token returns 401
- POST /refresh — reused refresh token revokes all user tokens
- POST /logout — valid token blacklists the access token
- POST /logout — without token returns 401

test_token_service.py:
- issue_tokens creates valid access + refresh tokens
- rotate_refresh_token rotates correctly
- rotate_refresh_token detects reuse and revokes all
- create_password_reset_token generates valid JWT
- decode_password_reset_token validates type claim

Use the existing conftest.py fixtures (test_db, test_client, auth_headers).
```

---

## Low

### FIX-16: Add aud and iss claims to JWT tokens
```
In app/shared/kernel/security.py, create_access_token and create_refresh_token don't include
aud (audience) or iss (issuer) claims. decode_token doesn't verify them.

1) Add to config.py / .env:
   - JWT_ISSUER (default: "zentrik-api")
   - JWT_AUDIENCE (default: "zentrik-client")

2) Add "iss": settings.jwt_issuer and "aud": settings.jwt_audience to both token payloads

3) In decode_token, pass audience=settings.jwt_audience and options={"verify_aud": True}

4) Add JWT_ISSUER and JWT_AUDIENCE to .env.example
```

### FIX-17: Enforce password reset token expiry at DB query level
```
In app/modules/iam/infrastructure/repository.py lines 193-203, find_by_token_hash only checks
used_at.is_(None), not expires_at > now(). The JWT library enforces expiry, but the DB should
be a second line of defense.

Update the query to also filter: PasswordReset.expires_at > func.now()
```

### FIX-18: Use passlib instead of raw bcrypt
```
In app/shared/kernel/security.py, bcrypt is imported directly instead of using passlib which
is listed as a dependency in pyproject.toml.

1) Replace "import bcrypt" with "from passlib.context import CryptContext"
2) Create: pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
3) Replace hash_password with: pwd_context.hash(plain)
4) Replace verify_password with: pwd_context.verify(plain, hashed)
5) Set explicit bcrypt__rounds=12 in the CryptContext constructor
```

### FIX-19: Document missing env vars in .env.example
```
.env.example is missing several environment variables that config.py reads:

Add documentation for:
- CELERY_BROKER_URL (default: redis://localhost:6379/1)
- CELERY_RESULT_BACKEND (default: redis://localhost:6379/2)
- SENDGRID_API_KEY
- APP_URL
- EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES (default: 1440)
- PASSWORD_RESET_TOKEN_EXPIRE_MINUTES (default: 60)

Match the existing format with comments explaining each var.
```

### FIX-20: Fix module boundary violation in IAM router
```
In app/modules/iam/api/router.py line 40, there's an import from the admin module:
from app.modules.admin.infrastructure.kill_switch import is_admin_module_enabled

This violates the rule "never import across modules directly." The kill switch should be
in shared/kernel or the check should be injected via dependency.

Move the kill_switch module to app/shared/kernel/kill_switch.py (or create a feature flag
system in shared/) and update both IAM and admin modules to import from there.
```

### FIX-21: Narrow exception handling in WhatsApp webhook
```
In app/modules/channels/whatsapp/api/router.py line 127, a bare "except Exception" catches
everything including asyncio.CancelledError, SystemExit, and KeyboardInterrupt.

Change to catch specific exceptions:
```python
except (WhatsAppProcessingError, ValidationError, ExceptionGroup) as exc:
    logger.exception("Failed to process WhatsApp webhook")
```

Or at minimum change to `except Exception` without catching BaseException subclasses by adding:
```python
except Exception as exc:
    if isinstance(exc, (asyncio.CancelledError, KeyboardInterrupt, SystemExit)):
        raise
    logger.exception("Failed to process WhatsApp webhook")
```
```

### FIX-22: Make bcrypt work factor explicit
```
In app/shared/kernel/security.py line 12, bcrypt.gensalt() is called without specifying rounds,
relying on the default (currently 12). This could change between bcrypt library versions.

Pass rounds explicitly: bcrypt.gensalt(rounds=12)

Or if using passlib (FIX-18): CryptContext(schemes=["bcrypt"], bcrypt__rounds=12)
```

### FIX-23: Add database migration auto-run on startup
```
Alembic migrations must be run manually before starting the app. If someone deploys without
running migrations, the app will crash or run against a stale schema.

In app/bootstrap/lifespan.py startup, add an optional auto-migration:
1) Read AUTO_MIGRATE from config (bool, default False)
2) If AUTO_MIGRATE is true, run: alembic.config.main(argv=["upgrade", "head"])
3) Log the result
4) Add AUTO_MIGRATE=false to .env.example with a note: "Set to true in single-instance
   deployments. For multi-instance, run migrations separately."

Alternatively: add a /admin/migrate endpoint (super-admin only) that triggers migrations,
but the startup approach is simpler and more common.
```

---

## Not in scope (future work prompts)

### ROADMAP-01: Implement the 6 skeleton modules
```
Six modules are empty skeletons with only __init__.py files: agents, analytics, audit,
billing, customers, knowledge. Also missing shared clients: openai.py, anthropic.py, stripe.py.

Create a phased implementation plan for each module. Priority order:
1. knowledge (needed for RAG in AI replies)
2. agents (AI agent configuration)
3. customers (contact profiles required for conversations)
4. billing (Stripe subscriptions)
5. analytics (dashboard data)
6. audit (compliance logging)
```

### ROADMAP-02: Set up production infrastructure
```
No deployment configuration exists yet. Plan for:
1) Cloud provider choice (AWS, GCP, Fly.io, Render — document the decision)
2) Managed PostgreSQL (RDS, Cloud SQL, or Supabase)
3) Managed Redis (ElastiCache, Memorystore, or Upstash)
4) Secrets management (AWS Secrets Manager, Doppler, or Infisical)
5) SSL termination (load balancer or Cloudflare)
6) Log aggregation (CloudWatch, Datadog, or Grafana Loki)
7) Monitoring and alerting (PagerDuty, Grafana, or similar)
```

### ROADMAP-03: Add OpenTelemetry distributed tracing
```
The RequestIDMiddleware generates UUIDv4 request IDs but there's no distributed tracing.

1) Add opentelemetry-api, opentelemetry-sdk, opentelemetry-instrumentation-fastapi
2) Configure OTLP exporter to send traces to a collector
3) Instrument database queries, Redis calls, and external HTTP requests
4) Use UUIDv7 for request IDs (time-sortable, better for tracing)
```
