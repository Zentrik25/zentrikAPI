# Zentrik API — A-Z Build Roadmap

## Phase A — Project Foundation

**Goal**: Production-grade FastAPI skeleton with clean architecture, async DB, structured logging, and health endpoint. Everything compiles, runs, and passes CI.

**Modules involved**: `bootstrap`, `shared/kernel`, `shared/db`, `shared/api`, `shared/utils`, `integrations/llm` (stub)

**Files to create**:

```
pyproject.toml, alembic.ini, .env.example, .gitignore, Makefile, README.md
bootstrap/__init__.py, app_factory.py, lifespan.py, middleware.py,
  exception_handlers.py, routing.py
shared/__init__.py
shared/kernel/__init__.py, config.py, constants.py, enums.py, exceptions.py
shared/db/__init__.py, base.py, session.py, unit_of_work.py, mixins.py
shared/api/__init__.py, responses.py, errors.py, deps.py, pagination.py, router.py
shared/api/middleware/__init__.py, request_id.py, request_logging.py, cors.py
shared/utils/__init__.py, security.py, logging.py, serialization.py, id_generator.py
integrations/__init__.py
integrations/llm/__init__.py, base.py
alembic/env.py, script.py.mako
ops/docker/Dockerfile, docker-compose.yml
```

**Database tables**: None (migrations infrastructure only)

**Endpoints**:

| Method | Path | Status | Purpose |
|--------|------|--------|---------|
| GET | `/health` | 200 | Liveness + DB ping + Redis ping |

**Business rules**:
- App must fail fast on missing required env vars (`JWT_SECRET_KEY`)
- Structured JSON logging via structlog — no `print()`
- Response envelope: `{"success": bool, "message": str, "data": T | null}`
- CORS configured from `ALLOWED_ORIGINS` env
- DB connection pool: min 5, max 20, pre-ping enabled
- Must support SQLite (dev) and Postgres (prod) via config

**Tests required**:

```
tests/conftest.py                               # Test app fixture, test DB
tests/integration/test_health.py                # GET /health → 200, correct envelope
tests/unit/shared/kernel/test_config.py         # Settings load from .env, missing JWT_SECRET_KEY raises
tests/unit/shared/db/test_session.py            # Engine created, session yields
tests/unit/shared/api/test_responses.py         # Envelope structure
tests/unit/shared/api/test_middleware.py        # Request ID attached, CORS headers present
```

**Definition of done**:
- [ ] `uvicorn app.main:app` starts without errors
- [ ] `curl /health` returns `{"success": true, "message": "Service is healthy", "data": {"status": "ok"}}`
- [ ] Structured JSON logs appear on stdout
- [ ] `pytest` runs, all tests green, coverage ≥ 80% on shared/
- [ ] Ruff linting passes with zero errors
- [ ] Alembic `alembic revision --autogenerate` works (produces empty migration — no models yet)

---

## Phase B — Register / Login / Auth

**Goal**: Email+password authentication with JWT access + refresh tokens. Users can register, login, refresh, logout, reset password.

**Modules involved**: `modules/iam`, `shared/cache`, `shared/utils` (security)

**Files to create**:

```
modules/iam/__init__.py
modules/iam/domain/__init__.py, user.py, refresh_token.py, role.py, events.py, repository.py
modules/iam/application/__init__.py, auth_service.py, token_service.py,
  password_service.py, user_service.py, dto.py
modules/iam/infrastructure/__init__.py, models.py, user_repository.py,
  token_repository.py, password_hasher.py, jwt_handler.py
modules/iam/api/__init__.py, auth_router.py, deps.py
modules/iam/tests/__init__.py
modules/iam/tests/unit/test_auth_service.py, test_token_service.py,
  test_password_service.py
modules/iam/tests/integration/test_auth_router.py, test_token_refresh_flow.py,
  conftest.py
shared/cache/__init__.py, client.py, keys.py
shared/utils/crypto.py
```

**Database tables**:

```sql
users (id UUID PK, email UNIQUE, password_hash, full_name, is_active BOOL,
       created_at, updated_at)
refresh_tokens (id UUID PK, user_id FK→users, token_hash UNIQUE, expires_at,
                revoked_at, created_at)
```

**Endpoints**:

| Method | Path | Auth | Status | Purpose |
|--------|------|------|--------|---------|
| POST | `/api/v1/auth/register` | No | 201 | Create account |
| POST | `/api/v1/auth/login` | No | 200 | Email+password → token pair |
| POST | `/api/v1/auth/refresh` | No | 200 | Refresh → new token pair |
| POST | `/api/v1/auth/logout` | Yes | 200 | Revoke refresh token |
| POST | `/api/v1/auth/forgot-password` | No | 200 | Send reset email |
| POST | `/api/v1/auth/reset-password` | No | 200 | Token + new password |
| GET | `/api/v1/auth/me` | Yes | 200 | Current user profile |
| PATCH | `/api/v1/auth/me` | Yes | 200 | Update profile |

**Business rules**:
- `email` must be unique (case-insensitive), validated with Pydantic `EmailStr`
- `password` minimum 8 chars, 1 uppercase, 1 digit, 1 special char
- `password_hash` stored as bcrypt (passlib, 12 rounds)
- Access token: JWT HS256, 30 min TTL, contains `sub`, `jti`, `exp`, `iat`
- Refresh token: 256-bit random opaque string, SHA-256 hashed before DB storage
- Refresh rotation: old token revoked on use. If a revoked token is reused → revoke ALL tokens for that user (theft detection)
- Logout: add JWT `jti` to Redis denylist with TTL = remaining expiry
- `get_current_user` dependency: decode JWT → check Redis denylist → load user from DB (or cache)
- Password reset: one-time token, 15 min TTL, stored in Redis
- Rate limit `/auth/login`: 5 attempts per email per 15 min

**Tests required**:

```
Unit:
  - Password hashing round-trip
  - Weak password rejected by policy
  - Token encode/decode valid and expired
  - Refresh token reuse → all tokens revoked
  - Email normalization (case-insensitive)

Integration:
  - Register → 201, duplicate email → 409
  - Login → 200 with token pair, wrong password → 401
  - Refresh → 200 with new pair, old refresh invalidated
  - Logout → access token denylisted
  - GET /me with valid token → 200, with expired token → 401
  - Forgot password → 200 (email sent or queued), rate-limited after 3 attempts
  - Reset password with valid token → 200, login with new password works
```

**Definition of done**:
- [ ] All 8 endpoints return correct status codes and envelope
- [ ] JWT decode rejects expired, tampered, and denylisted tokens
- [ ] Refresh rotation works: old token cannot be reused
- [ ] Redis denylist TTL matches remaining token lifetime
- [ ] Test coverage ≥ 90% on `modules/iam/`
- [ ] Ruff + mypy pass with zero errors on new code

---

## Phase C — Workspace / Tenant Management

**Goal**: Users create workspaces, invite members, assign roles. Every subsequent resource is workspace-scoped.

**Modules involved**: `modules/tenants`, `modules/iam` (role enum only)

**Files to create**:

```
modules/tenants/__init__.py
modules/tenants/domain/__init__.py, workspace.py, member.py, events.py,
  exceptions.py, repository.py
modules/tenants/application/__init__.py, workspace_service.py,
  membership_service.py, dto.py
modules/tenants/infrastructure/__init__.py, models.py,
  workspace_repository.py, membership_repository.py
modules/tenants/api/__init__.py, workspace_router.py, membership_router.py, deps.py
modules/tenants/tests/unit/test_workspace_service.py,
  test_membership_service.py
modules/tenants/tests/integration/test_workspace_router.py,
  test_membership_router.py, conftest.py
```

**Database tables**:

```sql
workspaces (id UUID PK, name, slug UNIQUE, created_by FK→users,
            settings JSONB DEFAULT '{}', deleted_at NULL, created_at, updated_at)
workspace_members (workspace_id FK→workspaces, user_id FK→users,
                   role ENUM('OWNER','ADMIN','EDITOR','VIEWER'),
                   joined_at, UNIQUE(workspace_id, user_id))
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| POST | `/api/v1/workspaces` | Any auth | Create workspace |
| GET | `/api/v1/workspaces` | Any auth | List user's workspaces |
| GET | `/api/v1/workspaces/{id}` | VIEWER+ | Workspace detail |
| PATCH | `/api/v1/workspaces/{id}` | ADMIN+ | Update name, slug, settings |
| DELETE | `/api/v1/workspaces/{id}` | OWNER | Soft-delete |
| POST | `/api/v1/workspaces/{id}/members` | ADMIN+ | Invite user |
| GET | `/api/v1/workspaces/{id}/members` | VIEWER+ | List members |
| PATCH | `/api/v1/workspaces/{id}/members/{user_id}` | ADMIN+ | Change role |
| DELETE | `/api/v1/workspaces/{id}/members/{user_id}` | ADMIN+ | Remove member |

**Business rules**:
- First user in workspace is OWNER (creator)
- OWNER cannot be removed; only OWNER can transfer ownership
- Cannot downgrade the last OWNER
- `slug` auto-generated from name, must be unique globally, immutable after creation
- `DELETE` workspace is soft-delete (`deleted_at`), not hard delete
- User can belong to max 50 workspaces (prevent abuse)
- Role hierarchy: OWNER > ADMIN > EDITOR > VIEWER
- `require_workspace_role(min_role)` dependency: extracts `workspace_id` from path, verifies membership + role
- Every workspace-scoped query MUST include `WHERE workspace_id = $1`

**Tests required**:

```
Unit:
  - Slug generation (name → slug, collision → append suffix)
  - Role comparison (OWNER > ADMIN, EDITOR > VIEWER, etc.)
  - Workspace creation limit enforcement
  - Owner removal rejected

Integration:
  - Create workspace → 201, user is OWNER
  - List workspaces → only user's workspaces returned
  - Invite user → added with role, duplicate invite → 409
  - VIEWER cannot PATCH workspace → 403
  - EDITOR cannot DELETE workspace → 403
  - ADMIN cannot remove OWNER → 403
  - Cannot downgrade last OWNER → 400
  - Soft-deleted workspace not in list
  - Cross-workspace isolation: user-A cannot see workspace-B data
```

**Definition of done**:
- [ ] All 9 endpoints return correct status + envelope
- [ ] RBAC enforced per role hierarchy
- [ ] Soft-delete works, filtered from all queries
- [ ] Cross-workspace isolation verified by integration test
- [ ] Test coverage ≥ 85% on `modules/tenants/`

---

## Phase D — Meta Onboarding State Machine

**Goal**: Businesses connect their WhatsApp account via Meta Embedded Signup. OAuth flow with state machine tracking every step, rollback on failure, and retry capability.

**Modules involved**: `modules/onboarding`, `modules/channels/whatsapp`, `modules/tenants`

**Files to create**:

```
modules/onboarding/__init__.py
modules/onboarding/domain/__init__.py, onboarding.py, events.py, exceptions.py
modules/onboarding/application/__init__.py, onboarding_service.py, dto.py
modules/onboarding/infrastructure/__init__.py, models.py
modules/onboarding/api/__init__.py, onboarding_router.py
modules/onboarding/tests/unit/test_onboarding_service.py
modules/onboarding/tests/integration/test_onboarding_router.py
integrations/meta/__init__.py, oauth.py, client.py, types.py
```

**Database tables**:

```sql
onboarding_sessions (
  id UUID PK, workspace_id FK→workspaces, user_id FK→users,
  state ENUM('oauth_initiated','code_exchanged','waba_fetched',
             'phone_number_selected','webhook_registered','completed','failed'),
  meta_state_token UNIQUE,        -- OAuth state param (UUIDv7)
  meta_code,                      -- OAuth authorization code (ephemeral)
  meta_access_token_encrypted,    -- Short-lived user token from Meta (encrypted)
  meta_waba_id,                   -- WhatsApp Business Account ID
  meta_phone_number_id,           -- Selected phone number ID
  phone_number,                   -- Display phone number
  error_message,                  -- Failure reason if state = 'failed'
  retry_count INT DEFAULT 0,
  completed_at,
  created_at, updated_at
)
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/onboarding/whatsapp/start` | ADMIN+ | Initiate OAuth — returns Meta authorization URL |
| GET | `/api/v1/onboarding/whatsapp/callback` | No | Meta OAuth callback — exchanges code, fetches WABA, selects number, registers webhook |
| GET | `/api/v1/onboarding/whatsapp/{session_id}/status` | ADMIN+ | Poll onboarding session state |
| POST | `/api/v1/onboarding/whatsapp/{session_id}/retry` | ADMIN+ | Retry failed onboarding from last successful state |
| POST | `/api/v1/onboarding/whatsapp/{session_id}/select-number` | ADMIN+ | Pick phone number when WABA has multiple |

**State machine**:

```
                  GET /start
                      │
                      ▼
           ┌─────────────────────┐
           │  oauth_initiated    │  ← Meta authorization URL generated, state stored in Redis
           └────────┬────────────┘
                    │ Meta redirects user back with ?code=&state=
                    ▼
           ┌─────────────────────┐
           │  code_exchanged     │  ← POST /oauth/access_token, short-lived token stored (encrypted)
           └────────┬────────────┘
                    │ GET /me/businesses → get WABA list
                    ▼
           ┌─────────────────────┐
           │  waba_fetched       │  ← WABA ID stored, ready to fetch phone numbers
           └────────┬────────────┘
                    │ GET /{waba_id}/phone_numbers
                    ▼
           ┌─────────────────────┐
           │  phone_number_      │  ← Phone number selected (auto if only 1)
           │  selected           │
           └────────┬────────────┘
                    │ POST /{waba_id}/subscribed_apps (register webhook)
                    ▼
           ┌─────────────────────┐
           │  webhook_registered │  ← Webhook configured on Meta side
           └────────┬────────────┘
                    │ Store WhatsAppChannel, mark completed
                    ▼
           ┌─────────────────────┐
           │     completed       │  ← Channel live, inbound messages flow
           └─────────────────────┘

   Any state ──(error)──▶ ┌─────────────────────┐
                           │       failed        │  ← error_message set, retry available
                           └─────────────────────┘
```

**Business rules**:
- `state` token is UUIDv7, stored in Redis with 10 min TTL (prevents CSRF)
- Callback validates state token against Redis → retrieves workspace_id + user_id
- Each step is atomic: if `code_exchanged` succeeds but `waba_fetched` fails, retry starts from `waba_fetched`
- Access tokens encrypted at rest with AES-256-GCM (`WHATSAPP_TOKEN_ENCRYPTION_KEY`)
- Phone number auto-selected if WABA has exactly 1; if multiple, return list, require `select-number` call
- Webhook verify token is a random 32-char string per channel, stored with channel
- On `completed`: INSERT into `whatsapp_channels`, delete Redis state, emit `ChannelConnected` event
- On `failed`: store error message, allow retry. Max 3 retries before requiring fresh start.
- One active onboarding session per workspace at a time (new `start` cancels in-progress)

**Tests required**:

```
Unit:
  - State machine transitions: valid and invalid paths
  - State token generation + validation
  - Token encryption round-trip
  - Mock Meta API responses for each step

Integration:
  - GET /start → 200 with authorization URL, state stored in Redis
  - Callback with invalid state → 400
  - Callback with valid state, mocked Meta → progresses through all states → completed
  - Callback with mocked Meta error at waba_fetched → state = failed, retry succeeds
  - select-number with valid options → 200, progresses to webhook_registered
  - Retry after completed → 409
  - Start new onboarding while one in progress → old one cancelled
```

**Definition of done**:
- [ ] Full happy-path OAuth flow works against Meta test accounts (sandbox)
- [ ] State machine handles all 6 states correctly
- [ ] Retry picks up from last successful state
- [ ] Access token encrypted in DB, decrypted only at use time
- [ ] Test coverage ≥ 85% on `modules/onboarding/`

---

## Phase E — WhatsApp Integration

**Goal**: Receive inbound WhatsApp messages via webhook, send outbound replies, manage channels. The bridge between Meta's Cloud API and our system.

**Modules involved**: `modules/channels/whatsapp`, `integrations/meta`

**Files to create**:

```
modules/channels/__init__.py
modules/channels/whatsapp/__init__.py
modules/channels/whatsapp/domain/__init__.py, whatsapp_channel.py,
  webhook_payload.py, events.py, exceptions.py, repository.py
modules/channels/whatsapp/application/__init__.py, oauth_service.py,
  channel_service.py, webhook_service.py, dto.py
modules/channels/whatsapp/infrastructure/__init__.py, models.py,
  channel_repository.py, meta_client.py, meta_oauth.py, webhook_verifier.py
modules/channels/whatsapp/api/__init__.py, oauth_router.py,
  channel_router.py, webhook_router.py
modules/channels/whatsapp/tests/unit/test_webhook_service.py,
  test_channel_service.py
modules/channels/whatsapp/tests/integration/test_webhook_router.py,
  test_meta_client.py, conftest.py
integrations/meta/client.py, types.py (extend from Phase D)
```

**Database tables**:

```sql
whatsapp_channels (
  id UUID PK,
  workspace_id FK→workspaces,
  waba_id,                            -- WhatsApp Business Account ID
  phone_number_id,                    -- Meta phone number ID
  phone_number,                       -- Display number (+1234567890)
  access_token_encrypted TEXT,        -- AES-256-GCM encrypted
  webhook_verify_token,               -- Per-channel random token for Meta verification
  meta_app_id,
  is_active BOOL DEFAULT true,
  created_at, updated_at
)
```

**Endpoints**:

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/channels/whatsapp` | Yes | List workspace's WhatsApp channels |
| GET | `/api/v1/channels/whatsapp/{id}` | Yes | Channel detail |
| DELETE | `/api/v1/channels/whatsapp/{id}` | Yes | Disconnect channel (revoke Meta token) |
| GET | `/api/v1/channels/whatsapp/webhook` | No | Meta webhook verification (`hub.challenge`) |
| POST | `/api/v1/channels/whatsapp/webhook` | No | Meta webhook ingress (inbound messages, status updates) |

**Business rules**:
- Webhook GET: verify `hub.verify_token` against `whatsapp_channels.webhook_verify_token`, respond with `hub.challenge` as plain text
- Webhook POST: first byte = signature verification (`X-Hub-Signature-256`). Fail → 401.
- Signature uses `WHATSAPP_APP_SECRET` env var, constant-time comparison (`hmac.compare_digest`)
- Parse webhook: extract `entry[].changes[].value.messages[]` and `entry[].changes[].value.statuses[]`
- Dedupe by `message_id`: Redis `SETNX msg:{message_id} 1 EX 86400`. If exists → 200 (duplicate).
- Resolve `phone_number_id` in webhook → `whatsapp_channels` row → `workspace_id`
- Store inbound message in `messages` table (Phase F schema), emit `MessageReceived` event
- Webhook MUST respond 200 to Meta within 20 seconds. All processing beyond dedupe+store is async (Phase O).
- Send API: `POST /v21.0/{phone_number_id}/messages` via `integrations/meta/client.py`
- Rate limit tracking per phone_number_id: Meta allows ~80 messages/second per number. Track in Redis.
- Disconnect channel: revoke Meta token via `DELETE /{user_id}/permissions`, soft-delete channel

**Tests required**:

```
Unit:
  - Signature verification: valid → pass, invalid → fail, missing header → fail
  - Webhook payload parsing: text message, image, button reply, unknown type
  - message_id dedupe: first → store, second → skip
  - phone_number_id → workspace resolution
  - Meta send client: success, rate-limit (429), permanent error (400)

Integration:
  - GET /webhook?hub.mode=subscribe&hub.verify_token=X → 200 with hub.challenge
  - GET /webhook with wrong verify_token → 403
  - POST /webhook valid signature → 200, message stored, event emitted
  - POST /webhook invalid signature → 401
  - POST /webhook duplicate message_id → 200 (idempotent)
  - POST /webhook malformed JSON → 200 (ack, log error)
  - DELETE /channels/{id} → token revoked on Meta side, channel soft-deleted
```

**Definition of done**:
- [ ] Webhook verification (GET) works — Meta can verify the endpoint
- [ ] Webhook ingress (POST) verifies signature, dedupes, stores, acks under 200ms
- [ ] Meta send API wrapper handles success, rate-limit retry, and permanent errors
- [ ] Channel CRUD works: list, detail, disconnect
- [ ] Test coverage ≥ 85% on `modules/channels/whatsapp/`

---

## Phase F — Conversations & Messages

**Goal**: Store conversation threads and messages. Provide API to view, search, and manually reply. Foundation for the auto-reply pipeline.

**Modules involved**: `modules/inbox`, `modules/customers`

**Files to create**:

```
modules/customers/__init__.py
modules/customers/domain/__init__.py, customer.py, events.py,
  exceptions.py, repository.py
modules/customers/application/__init__.py, customer_service.py, dto.py
modules/customers/infrastructure/__init__.py, models.py, customer_repository.py
modules/customers/api/__init__.py, customer_router.py
modules/customers/tests/unit/test_customer_service.py
modules/customers/tests/integration/test_customer_router.py

modules/inbox/__init__.py
modules/inbox/domain/__init__.py, conversation.py, message.py, status.py,
  events.py, exceptions.py, repository.py
modules/inbox/application/__init__.py, conversation_service.py,
  message_service.py, dto.py
modules/inbox/infrastructure/__init__.py, models.py,
  conversation_repository.py, message_repository.py
modules/inbox/api/__init__.py, conversation_router.py, message_router.py
modules/inbox/tests/unit/test_conversation_service.py, test_message_service.py
modules/inbox/tests/integration/test_conversation_router.py, test_message_router.py
```

**Database tables**:

```sql
customers (
  id UUID PK, workspace_id FK→workspaces,
  whatsapp_name, whatsapp_number,
  is_blocked BOOL DEFAULT false,
  notes TEXT,
  tags JSONB DEFAULT '[]',
  last_contacted_at,
  created_at, updated_at,
  UNIQUE(workspace_id, whatsapp_number)
)

conversations (
  id UUID PK, workspace_id FK→workspaces, customer_id FK→customers,
  status ENUM('OPEN','PENDING_HANDOFF','RESOLVED','CLOSED'),
  assigned_to FK→users NULL,            -- human agent assigned
  channel_type VARCHAR(20) DEFAULT 'whatsapp',
  last_message_at,
  last_message_preview VARCHAR(200),    -- truncated last message for list view
  created_at, updated_at
)

messages (
  id UUID PK, conversation_id FK→conversations,
  direction ENUM('INBOUND','OUTBOUND'),
  content TEXT,
  content_type ENUM('TEXT','IMAGE','AUDIO','VIDEO','DOCUMENT','LOCATION','BUTTON','UNKNOWN'),
  meta_message_id UNIQUE,               -- WhatsApp message ID for dedupe + status tracking
  status ENUM('RECEIVED','SENT','DELIVERED','READ','FAILED'),
  llm_model VARCHAR(50) NULL,           -- which model generated this (outbound only)
  tokens_used INT NULL,                 -- token count (outbound only)
  metadata JSONB DEFAULT '{}',          -- guardrail verdict, generation params
  created_at                            -- no updated_at — messages are immutable
)

CREATE INDEX idx_messages_conversation_created ON messages(conversation_id, created_at);
CREATE INDEX idx_messages_meta_id ON messages(meta_message_id);
CREATE INDEX idx_conversations_workspace_status ON conversations(workspace_id, status);
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/conversations` | VIEWER+ | List conversations (paginated, filterable) |
| GET | `/api/v1/conversations/{id}` | VIEWER+ | Conversation detail with customer info |
| GET | `/api/v1/conversations/{id}/messages` | VIEWER+ | Paginated message thread |
| PATCH | `/api/v1/conversations/{id}` | EDITOR+ | Update status, assign human |
| POST | `/api/v1/conversations/{id}/messages` | EDITOR+ | Send manual reply (human agent) |
| PATCH | `/api/v1/conversations/{id}/handoff` | EDITOR+ | Flag for human, pause AI |
| PATCH | `/api/v1/conversations/{id}/resume` | EDITOR+ | Resume AI after human resolves |
| GET | `/api/v1/customers` | VIEWER+ | List customers (paginated, searchable) |
| GET | `/api/v1/customers/{id}` | VIEWER+ | Customer detail + recent conversations |
| PATCH | `/api/v1/customers/{id}` | EDITOR+ | Update name, notes, tags |
| POST | `/api/v1/customers/{id}/block` | ADMIN+ | Block customer (AI won't reply) |
| POST | `/api/v1/customers/{id}/unblock` | ADMIN+ | Unblock customer |

**Business rules**:
- Customer is auto-created (upsert) on first inbound message from a WhatsApp number
- Only one OPEN conversation per customer per workspace at a time
- New inbound message when existing conversation is RESOLVED → auto-reopen
- Messages are immutable — no update endpoint
- `last_message_preview` updated on every new message (TRUNCATE to 200 chars)
- `last_message_at` updated on every new message
- Manual reply (human agent via API): store OUTBOUND message, send via Meta API, update conversation `last_message_at`
- Handoff: status → PENDING_HANDOFF, `assigned_to` set, AI paused for this conversation
- Resume: status → OPEN, `assigned_to` cleared, AI unpaused
- Blocked customer: inbound messages still stored but flagged, no AI reply generated, no notification
- List conversations: default sort by `last_message_at DESC`, filter by `status`, `assigned_to`, date range
- Message pagination: cursor-based (`?cursor=<message_id>&limit=50`), newest first

**Tests required**:

```
Unit:
  - Conversation status transitions (OPEN → PENDING_HANDOFF → RESOLVED → OPEN)
  - Customer upsert on first message
  - Only one OPEN conversation per customer
  - Message immutability
  - Blocked customer flag check

Integration:
  - List conversations with filters (status, date range, assigned_to)
  - Paginated message thread (cursor-based)
  - Manual reply → message stored, Meta send called, conversation updated
  - Handoff → AI paused flag set, assigned_to populated
  - Resume → AI paused flag cleared
  - Customer block/unblock → flag toggled
  - Cross-workspace isolation: workspace A cannot see workspace B conversations
```

**Definition of done**:
- [ ] All 12 endpoints return correct responses
- [ ] Customer auto-creation on first inbound message
- [ ] Handoff/resume flow works end-to-end
- [ ] Cursor-based pagination on messages
- [ ] Cross-workspace isolation verified
- [ ] Test coverage ≥ 85% on `modules/inbox/` and `modules/customers/`

---

## Phase G — Knowledge Base

**Goal**: Workspace admins add business knowledge (FAQs, policies, product info) as text or URLs. Knowledge is injected into AI context for accurate replies.

**Modules involved**: `modules/knowledge`

**Files to create**:

```
modules/knowledge/__init__.py
modules/knowledge/domain/__init__.py, entry.py, events.py, repository.py
modules/knowledge/application/__init__.py, knowledge_service.py, dto.py
modules/knowledge/infrastructure/__init__.py, models.py,
  knowledge_repository.py, url_fetcher.py
modules/knowledge/api/__init__.py, knowledge_router.py
modules/knowledge/tests/unit/test_knowledge_service.py
modules/knowledge/tests/integration/test_knowledge_router.py
```

**Database tables**:

```sql
knowledge_entries (
  id UUID PK, workspace_id FK→workspaces,
  type ENUM('TEXT','URL'),
  title VARCHAR(500),
  content TEXT,                         -- For TEXT: the actual text. For URL: scraped content.
  source_url VARCHAR(2000) NULL,       -- Original URL if type='URL'
  priority INT DEFAULT 0,               -- Higher = injected earlier (more prominent)
  is_active BOOL DEFAULT true,
  char_count INT,                       -- Cached content length for context budget calc
  fetched_at TIMESTAMP NULL,           -- Last URL fetch time
  created_at, updated_at
)
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| POST | `/api/v1/knowledge` | EDITOR+ | Add entry (text or URL) |
| GET | `/api/v1/knowledge` | VIEWER+ | List entries (paginated, searchable) |
| GET | `/api/v1/knowledge/{id}` | VIEWER+ | Entry detail |
| PATCH | `/api/v1/knowledge/{id}` | EDITOR+ | Update title, content, priority, active status |
| DELETE | `/api/v1/knowledge/{id}` | EDITOR+ | Delete entry |
| POST | `/api/v1/knowledge/{id}/refresh` | EDITOR+ | Re-fetch URL content |
| GET | `/api/v1/knowledge/context-preview` | EDITOR+ | Preview assembled context (what the AI sees) |

**Business rules**:
- TEXT type: user provides `title` + `content` directly
- URL type: user provides `source_url` → system fetches page content, extracts text, stores as `content`
- URL fetch: timeout 10s, max content 50K chars. Store fetch timestamp and status.
- Max 500 entries per workspace (free tier) — configurable per plan later
- Max 10,000 chars per entry
- `priority` determines injection order in AI context (higher = closer to top)
- `context-preview` assembles all active entries sorted by priority, shows total char count and token estimate
- Entries with `is_active=false` excluded from context assembly
- Search: full-text on `title` and `content` via Postgres `ilike` (or full-text search index later)

**Tests required**:

```
Unit:
  - URL fetch and content extraction
  - URL fetch timeout handling
  - Entry character limit enforcement
  - Context assembly with priority ordering
  - Token estimation from char count

Integration:
  - CRUD operations on knowledge entries
  - URL type auto-fetches content
  - Context preview returns assembled content
  - Inactive entries excluded from context
  - Workspace-scoped isolation
  - Max entries limit enforced
```

**Definition of done**:
- [ ] CRUD endpoints working with correct validation
- [ ] URL type auto-fetches and stores content
- [ ] Context preview assembles correctly sorted entries
- [ ] Test coverage ≥ 85% on `modules/knowledge/`

---

## Phase H — Agent Configuration

**Goal**: Workspace admins configure AI agent behavior: system prompt, model selection, temperature, reply tone, max reply length.

**Modules involved**: `modules/agents`

**Files to create**:

```
modules/agents/__init__.py
modules/agents/domain/__init__.py, agent.py, model_selector.py, events.py,
  exceptions.py, repository.py
modules/agents/application/__init__.py, agent_service.py, dto.py
modules/agents/infrastructure/__init__.py, models.py, agent_repository.py
modules/agents/api/__init__.py, agent_router.py
modules/agents/tests/unit/test_agent_service.py
modules/agents/tests/integration/test_agent_router.py
```

**Database tables**:

```sql
agents (
  id UUID PK, workspace_id FK→workspaces,
  name VARCHAR(200),
  system_prompt TEXT NOT NULL,           -- Core AI persona/instructions
  model VARCHAR(100) NOT NULL DEFAULT 'gpt-4o-mini',
  temperature DECIMAL(2,2) DEFAULT 0.7,
  max_tokens INT DEFAULT 1024,
  reply_tone VARCHAR(50) DEFAULT 'professional',  -- professional, friendly, casual, formal
  max_reply_length INT DEFAULT 1000,     -- chars, enforced post-LLM
  is_active BOOL DEFAULT true,
  fallback_reply TEXT DEFAULT 'Sorry, I am unable to respond right now. A human will get back to you shortly.',
  created_at, updated_at
)
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| POST | `/api/v1/agents` | EDITOR+ | Create agent config |
| GET | `/api/v1/agents` | VIEWER+ | List agents for workspace |
| GET | `/api/v1/agents/{id}` | VIEWER+ | Agent detail |
| PATCH | `/api/v1/agents/{id}` | EDITOR+ | Update configuration |
| DELETE | `/api/v1/agents/{id}` | EDITOR+ | Delete agent |
| POST | `/api/v1/agents/{id}/test` | EDITOR+ | Test run: send message → get AI reply (dry-run, no WhatsApp) |
| POST | `/api/v1/agents/{id}/activate` | EDITOR+ | Set this agent as active (deactivates others) |

**Business rules**:
- Exactly one agent per workspace can be `is_active=true` at a time
- Activating agent A deactivates agent B atomically
- Supported models: `gpt-4o`, `gpt-4o-mini`, `claude-opus-4`, `claude-sonnet-4` (config-driven via `integrations/llm/factory.py`)
- `temperature`: 0.0–2.0, validated server-side
- `max_tokens`: 50–4096 for GPT-4o-mini, 50–8192 for GPT-4o
- `max_reply_length`: post-LLM truncation, 100–2000 chars
- Test endpoint: dry-run — assembles mock context (no real knowledge), calls LLM, returns reply. Does NOT send to WhatsApp, does NOT store in conversation.
- System prompt is the foundational AI instruction — all other context is layered on top
- Delete is blocked if agent is `is_active=true` (activate another first)

**Tests required**:

```
Unit:
  - Model validation (valid models accepted, invalid rejected)
  - Temperature range validation
  - Max tokens range per model
  - Only one active agent enforcement
  - Test run returns LLM response

Integration:
  - Full CRUD for agents
  - Activate → previous agent deactivated atomically
  - Test endpoint → LLM reply returned (mock), not stored, not sent
  - Delete active agent → 400
  - Workspace-scoped isolation
```

**Definition of done**:
- [ ] Agent CRUD with validation working
- [ ] Single active agent per workspace enforced
- [ ] Test endpoint returns LLM reply without side effects
- [ ] Test coverage ≥ 85% on `modules/agents/`

---

## Phase I — Prompt Engine

**Goal**: Assemble the full AI context from system prompt, knowledge base, conversation history, and current message. Respect token budgets. Trim intelligently.

**Modules involved**: `modules/inbox` (new: `context_assembler.py`), `modules/agents`, `modules/knowledge`

**Files to create**:

```
modules/inbox/application/context_assembler.py
modules/inbox/tests/unit/test_context_assembler.py
```

**No new database tables** — uses existing `agents`, `knowledge_entries`, `messages`.

**Business rules**:
- Token budget: `agent.model.max_context_window - 500` (safety margin). For GPT-4o: 127,500 tokens.
- Allocation priority:
  1. **System prompt** (fixed, from agent) — always included
  2. **Guardrail instructions** (fixed, appended to system prompt) — always included
  3. **Current inbound message** (fixed) — always included
  4. **Knowledge entries** — up to 30% of remaining budget
  5. **Conversation history** — up to 60% of remaining budget
  6. **Remaining** — buffer
- Knowledge entries: sorted by priority DESC, then by `updated_at` DESC. Concatenated with `"\n---\n"`. Truncated to budget with trailing `"... (more business info available)"`.
- Conversation history: walk backward from most recent message, accumulate tokens. Stop when budget exhausted. Minimum: last 1 message pair always included.
- Messages formatted: `{"role": "user"|"assistant", "content": "..."}`
- System prompt injected as first message with `role: "system"`
- Knowledge injected as second system message: `role: "system"`, content: `"BUSINESS INFORMATION:\n\n{entries}\n\nUse the above information to answer customer questions accurately."`
- Token counting: use `tiktoken` for OpenAI models, approximate for others (chars ÷ 4)
- Context assembler returns `list[dict[str, str]]` — ready to pass to LLM provider

**Tests required**:

```
Unit:
  - Budget allocation with ample room → everything included
  - Budget allocation with tight room → knowledge trimmed, history trimmed, system + current preserved
  - Budget allocation with very tight room → only system + current message
  - Knowledge priority ordering
  - History walks backward, stops at budget limit
  - Minimum 1 message pair always included
  - Empty knowledge base → knowledge section omitted
  - Empty history (first message in conversation) → only system + knowledge + current
  - System prompt length > 50% of context window → raise error
```

**Definition of done**:
- [ ] Context assembler handles: full budget, tight budget, empty knowledge, empty history
- [ ] System prompt + current message NEVER truncated
- [ ] Knowledge priority ordering verified
- [ ] Token counting tested with known input/output pairs
- [ ] Test coverage ≥ 90% on `context_assembler.py`

---

## Phase J — AI Reply Generation

**Goal**: Call the LLM with assembled context, receive reply, handle errors gracefully.

**Modules involved**: `modules/inbox`, `integrations/llm`

**Files to create**:

```
integrations/llm/openai_provider.py
integrations/llm/anthropic_provider.py    # Future-proof stub
integrations/llm/factory.py
modules/inbox/tests/unit/test_llm_integration.py
```

**No new database tables.**

**Business rules**:
- LLM provider selected by `agent.model` via `LLMProviderFactory.get(model)`
- Factory maps model prefix: `gpt-*` → `OpenAIProvider`, `claude-*` → `AnthropicProvider`
- Timeout: 15 seconds for LLM call
- On timeout: return `fallback_reply` from agent config, log error, flag conversation
- On API error (5xx): retry once with exponential backoff (1s delay). If still fails → fallback.
- On content filter / safety refusal: return fallback, log the refusal reason
- Track: `model`, `tokens_prompt`, `tokens_completion`, `tokens_total`, `latency_ms`, `finish_reason`
- Empty response (None or whitespace-only) → fallback
- Response > `agent.max_reply_length` → truncated (guardrail handles this in Phase K, but coarse truncation here as safety net)
- Provider implementation: `OpenAIProvider` wraps `openai.AsyncOpenAI`, accepts `messages: list[dict]` + `LLMConfig`, returns `LLMResponse`

**Tests required**:

```
Unit:
  - Factory returns correct provider for each model
  - Successful chat completion → LLMResponse with correct fields
  - Timeout → fallback returned
  - API error 5xx → retry once → fallback on second failure
  - Content filter refusal → fallback
  - Empty response → fallback
  - Response > max_reply_length → truncated
  - Token tracking fields populated correctly

Integration:
  - Real LLM call (controlled with test API key or VCR recording)
  - Provider selection based on agent config
```

**Definition of done**:
- [ ] OpenAI provider works with real API key
- [ ] Fallback reply sent on all error modes (timeout, 5xx, refusal, empty)
- [ ] Token usage tracked per call
- [ ] Factory extensible — adding a new provider requires only a new class + factory registration
- [ ] Test coverage ≥ 85% on `integrations/llm/`

---

## Phase K — Guardrails

**Goal**: Every AI-generated reply passes through configurable guardrails before delivery. Block PII, filter competitor names, enforce link allowlists, truncate long replies.

**Modules involved**: `modules/inbox` (new: `guardrail_engine.py`, evaluators)

**Files to create**:

```
modules/inbox/application/guardrail_engine.py
modules/inbox/domain/guardrail.py, exceptions.py
modules/inbox/infrastructure/guardrail_repository.py
modules/inbox/infrastructure/guardrail_evaluators/__init__.py, base.py,
  regex_block.py, pii_detect.py, link_allowlist.py, competitor_block.py,
  max_length.py
modules/inbox/tests/unit/test_guardrail_engine.py
modules/inbox/tests/unit/guardrail_evaluators/test_regex_block.py,
  test_pii_detect.py, test_link_allowlist.py, test_competitor_block.py,
  test_max_length.py
```

**Database tables**:

```sql
guardrails (
  id UUID PK, workspace_id FK→workspaces,
  name VARCHAR(200),
  type ENUM('regex_block','pii_detect','link_allowlist','competitor_block','max_length'),
  config JSONB NOT NULL,                -- Type-specific configuration
  action ENUM('BLOCK','FLAG','STRIP','TRUNCATE') NOT NULL,
  is_active BOOL DEFAULT true,
  priority INT DEFAULT 0,               -- Execution order (lower = runs first)
  created_at, updated_at
)

guardrail_log (
  id UUID PK, guardrail_id FK→guardrails, message_id FK→messages,
  action_taken ENUM('BLOCK','FLAG','STRIP','TRUNCATE','PASS'),
  matched_content TEXT,                 -- What was matched (truncated to 500 chars)
  original_content TEXT,                -- Original AI reply (for BLOCK actions)
  modified_content TEXT NULL,           -- Modified reply (for STRIP/TRUNCATE actions)
  created_at
)
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| POST | `/api/v1/guardrails` | EDITOR+ | Create guardrail rule |
| GET | `/api/v1/guardrails` | VIEWER+ | List rules for workspace |
| GET | `/api/v1/guardrails/{id}` | VIEWER+ | Rule detail |
| PATCH | `/api/v1/guardrails/{id}` | EDITOR+ | Update rule |
| DELETE | `/api/v1/guardrails/{id}` | EDITOR+ | Delete rule |
| GET | `/api/v1/guardrails/log` | VIEWER+ | View blocked/flagged message log |

**Guardrail types and config**:

| Type | Config | Action | Description |
|------|--------|--------|-------------|
| `regex_block` | `{"pattern": "\\bcompetitor\\b", "flags": "i"}` | BLOCK | Block reply if regex matches |
| `pii_detect` | `{"patterns": ["email","phone","ssn","credit_card"]}` | BLOCK | Block reply if PII detected |
| `link_allowlist` | `{"allowed_domains": ["myco.com","help.myco.com"]}` | STRIP | Remove links not in allowlist |
| `competitor_block` | `{"competitors": ["AcmeCorp","WidgetInc"]}` | BLOCK | Block reply mentioning competitors |
| `max_length` | `{"max_chars": 1000}` | TRUNCATE | Truncate reply to max chars |

**Engine execution order** (by priority, then type):

```
AI reply
  │
  ├─ 1. pii_detect        → BLOCK? Stop, log, return fallback
  ├─ 2. regex_block       → BLOCK? Stop, log, return fallback
  ├─ 3. competitor_block  → BLOCK? Stop, log, return fallback
  ├─ 4. link_allowlist    → STRIP? Remove non-allowed links, continue
  └─ 5. max_length        → TRUNCATE? Truncate, continue
  │
  ▼
Final reply (or fallback if any BLOCK)
```

**Business rules**:
- Guards execute in priority order. First BLOCK stops the chain.
- STRIP and TRUNCATE modify the reply in-place, subsequent guards see modified content.
- PII detection uses regex patterns: email (`\S+@\S+`), phone (`\+\d{7,}`), SSN (`\d{3}-\d{2}-\d{4}`), credit card (`\d{4}[\s-]\d{4}[\s-]\d{4}[\s-]\d{4}`)
- Guardrail log records: guardrail_id, message_id, action, matched content, original content (for BLOCK), modified content (for STRIP/TRUNCATE)
- If BLOCKed: AI reply stored in messages with `metadata.blocked=true`, fallback sent instead
- Fallback message: configurable per workspace (default: "Sorry, I can't respond to that. A team member will help you.")
- Guardrail evaluation time tracked: total_ms, per-rule latency
- Max 50 guardrails per workspace

**Tests required**:

```
Unit (per evaluator):
  - PII detect: email, phone, SSN, credit card → BLOCK. Clean text → PASS.
  - Regex block: pattern match → BLOCK, no match → PASS
  - Competitor block: exact match, substring, case-insensitive → BLOCK
  - Link allowlist: allowed domain → keep, non-allowed → stripped
  - Max length: over limit → truncated, under limit → unchanged

Unit (engine):
  - Chain executes in priority order
  - First BLOCK stops chain
  - STRIP modifies content, subsequent guard sees modified version
  - Empty guardrail list → PASS
  - All guards PASS → reply unchanged
  - BLOCK → fallback returned, logged
  - Guard action logged with correct original/modified content

Integration:
  - CRUD for guardrails
  - Guardrail log queryable by workspace, date range, action
  - Guard limit enforcement
```

**Definition of done**:
- [ ] All 5 guardrail types implemented and tested
- [ ] Engine executes in priority order, stops on first BLOCK
- [ ] Guardrail log records all actions
- [ ] CRUD endpoints for guardrails
- [ ] Test coverage ≥ 90% on guardrail module

---

## Phase L — Full Auto-Reply Pipeline

**Goal**: Wire everything together — webhook → dedupe → context → LLM → guardrails → send → store. The complete end-to-end auto-reply flow.

**Modules involved**: `modules/inbox`, `modules/channels/whatsapp`, `modules/agents`, `modules/knowledge`, `modules/customers`, `integrations/llm`, `integrations/meta`

**Files to create**:

```
modules/inbox/application/message_pipeline.py     # Orchestrator
modules/inbox/tests/unit/test_message_pipeline.py
tests/integration/test_auto_reply_pipeline.py     # Cross-module
tests/e2e/test_whatsapp_reply_flow.py             # VCR-recorded
```

**No new database tables.** Uses existing schemas.

**Pipeline steps** (documented in SYSTEM_DESIGN.md Section 7, implemented here):

```
1. LOAD CONTEXT
   - Load message, conversation, contact, workspace, agent, guardrails, knowledge
   - Skip if: contact blocked, conversation not OPEN, no active agent

2. ACQUIRE LOCK
   - Redis SETNX "conv_lock:{conversation_id}" EX 30
   - Prevents concurrent pipeline runs on same conversation

3. ASSEMBLE CONTEXT (Phase I)
   - context_assembler.build(agent, knowledge_entries, history, inbound_message)

4. CALL LLM (Phase J)
   - llm_provider.chat(context, agent_config)
   - Timeout → fallback

5. GUARDRAIL CHECK (Phase K)
   - guardrail_engine.evaluate(llm_response, guardrails)
   - BLOCK → fallback, STRIP/TRUNCATE → modified reply

6. SEND REPLY (Phase E)
   - meta_client.send_message(channel, contact, final_content)
   - Retry on rate-limit

7. STORE & EMIT (Phase F)
   - Store outbound message
   - Record usage event
   - Release lock
   - Emit MessageSent event
```

**Business rules**:
- Pipeline runs as Dramatiq actor (Phase O for worker infra, but pipeline logic is self-contained)
- Per-conversation lock prevents racing (concurrent webhooks for same conversation)
- Lock TTL: 30 seconds (pipeline should complete in < 10s, 30s is safety)
- Any step failure → cleanup, release lock, log error, fallback message sent (if possible)
- Idempotency: running pipeline twice on same inbound message_id → second run skipped (dedupe at step 0)
- Pipeline latency tracked end-to-end
- Each step logs its own latency + success/failure

**Tests required**:

```
Unit:
  - Happy path: all steps succeed, reply sent, message stored
  - Contact blocked → skipped
  - Conversation CLOSED → skipped
  - Lock acquisition failure → skipped (another worker processing)
  - Context assembly failure → fallback, logged
  - LLM timeout → fallback, logged
  - Guardrail BLOCK → fallback, guardrail log, blocked reply stored
  - Meta send failure (rate-limit) → retry, eventual success
  - Meta send failure (permanent) → message marked FAILED, admin notified

Integration:
  - Cross-module: webhook POST → message stored → pipeline triggered → LLM called →
    guardrail checked → Meta send called → outbound message stored
  - All external calls mocked (Meta, OpenAI)

E2E:
  - VCR-recorded Meta + OpenAI responses
  - Real webhook payload → real pipeline → verify outbound message content
```

**Definition of done**:
- [ ] Pipeline processes a real webhook payload end-to-end (mocked externals)
- [ ] Happy path: inbound message → AI reply sent in < 5 seconds
- [ ] All failure modes degrade gracefully with fallback
- [ ] Per-conversation lock prevents double-processing
- [ ] Test coverage ≥ 90% on `message_pipeline.py`

---

## Phase M — Customer Memory

**Goal**: Track customer interaction history, preferences, and segments. Use past conversations to improve AI context. Support customer merging and tagging.

**Modules involved**: `modules/customers` (extend), `modules/inbox` (extend context assembler)

**Files to create**:

```
modules/customers/application/customer_memory_service.py
modules/customers/domain/customer_segment.py
modules/customers/infrastructure/customer_segment_repository.py
modules/customers/tests/unit/test_customer_memory_service.py
```

**Database changes**: Extend `customers`:

```sql
ALTER TABLE customers ADD COLUMN
  conversation_count INT DEFAULT 0,     -- Lifetime conversation count
  preferred_name VARCHAR(200),          -- Learned name
  language VARCHAR(10) DEFAULT 'en',    -- Detected language
  sentiment_trend JSONB DEFAULT '[]',   -- Last 10 sentiment scores
  custom_fields JSONB DEFAULT '{}',     -- Workspace-defined fields
  segment_ids UUID[] DEFAULT '{}';      -- Assigned segments FK

-- New table
customer_segments (
  id UUID PK, workspace_id FK→workspaces,
  name VARCHAR(200),
  filters JSONB NOT NULL,               -- e.g. {"conversation_count_min": 5, "tags": ["vip"]}
  is_auto BOOL DEFAULT false,           -- Auto-assigned by rules
  created_at, updated_at
)
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/customers/{id}/summary` | VIEWER+ | Interaction summary (message count, first/last contact, sentiment) |
| POST | `/api/v1/customers/{id}/merge` | ADMIN+ | Merge duplicate customer (keep one, move history) |
| POST | `/api/v1/customers/segments` | EDITOR+ | Create segment |
| GET | `/api/v1/customers/segments` | VIEWER+ | List segments |
| POST | `/api/v1/customers/segments/{id}/apply` | EDITOR+ | Apply segment filters → tag matching customers |

**Business rules**:
- `conversation_count` incremented on each new conversation
- `preferred_name` set via AI extraction or manual edit
- `sentiment_trend`: rolling window of last 10 sentiment scores (computed async, not in hot path)
- `custom_fields`: workspace-defined JSON schema (validated on write)
- Merge: reassign all conversations and messages from source customer to target customer, delete source
- Merge blocked if both customers have OPEN conversations → resolve first
- Segments: filter DSL supports `tags`, `conversation_count`, `last_contacted_at`, `is_blocked`, `custom_fields`
- Auto-segments evaluated nightly (Phase O background job)

**Tests required**:

```
Unit:
  - Customer merge logic: all conversations moved, source deleted
  - Merge with OPEN conversations → rejected
  - Segment filter evaluation: matches expected customers
  - Conversation count increment

Integration:
  - Customer summary endpoint
  - Merge endpoint
  - Segment CRUD + apply
```

**Definition of done**:
- [ ] Customer merge works atomically
- [ ] Segments created and applied correctly
- [ ] Interaction summary returns correct stats
- [ ] Test coverage ≥ 85% on `modules/customers/`

---

## Phase N — Inbox (Unified View)

**Goal**: Provide a unified inbox API for the frontend — all conversations across channels, with real-time-ish updates (polling-based for now, WebSocket later).

**Modules involved**: `modules/inbox` (extend)

**Files to create**:

```
modules/inbox/application/inbox_service.py        # Aggregate queries
modules/inbox/api/inbox_router.py                 # Unified inbox endpoints
modules/inbox/application/export_service.py       # JSON/CSV export
modules/inbox/api/export_router.py
modules/inbox/tests/unit/test_inbox_service.py
modules/inbox/tests/integration/test_inbox_router.py
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/inbox` | VIEWER+ | Unified conversation list with real-time stats |
| GET | `/api/v1/inbox/stats` | VIEWER+ | Counts: open, pending_handoff, resolved today, unread |
| GET | `/api/v1/inbox/search` | VIEWER+ | Full-text search across conversations and messages |
| POST | `/api/v1/inbox/export` | EDITOR+ | Export conversations to JSON/CSV |
| GET | `/api/v1/inbox/export/{id}/download` | EDITOR+ | Download exported file |

**Business rules**:
- Inbox: merged view of all conversations across channels (WhatsApp only for MVP, but abstraction ready)
- Stats: compute counts with single query (not N+1) — use `SELECT status, COUNT(*) GROUP BY status`
- Search: Postgres `ilike` on `messages.content` and `customers.whatsapp_name` within workspace
- Export: async — POST creates export job, background worker generates file, uploads to S3, returns download URL. Max 10,000 conversations per export.
- Export format: JSON (array of conversation objects with nested messages) or CSV (flat message rows)
- Export retention: files auto-deleted after 7 days
- Polling support: `If-Modified-Since` header on `/inbox` returns 304 if no changes since timestamp

**Tests required**:

```
Unit:
  - Stats aggregation query
  - Export job lifecycle

Integration:
  - Inbox list with filters
  - Stats endpoint returns correct counts
  - Search returns matching conversations
  - Export flow: create → poll status → download
  - If-Modified-Since returns 304 when no changes
```

**Definition of done**:
- [ ] Unified inbox endpoint with stats
- [ ] Full-text search across conversations
- [ ] Export to JSON/CSV with async processing
- [ ] Test coverage ≥ 85% on new inbox code

---

## Phase O — Background Jobs

**Goal**: Move heavy processing out of the request/response cycle. Webhook ingestion stays fast; AI pipeline, exports, and maintenance run async.

**Modules involved**: `shared/tasks`, `modules/inbox` (worker actors)

**Files to create**:

```
shared/tasks/__init__.py, broker.py, middleware.py, actor.py, scheduling.py
modules/inbox/workers/__init__.py, message_processor.py, export_worker.py
modules/analytics/workers/__init__.py, usage_aggregator.py     # Phase R
ops/scripts/worker.sh
ops/docker/Dockerfile.worker
```

**Queue topology**:

```
Redis queues:
  ├── zentrik:messages       — Inbound message processing (AI pipeline)
  ├── zentrik:outbound       — Outbound message delivery with retry
  ├── zentrik:exports        — Export generation (PDF/CSV)
  ├── zentrik:notifications  — Email, webhook callbacks
  ├── zentrik:scheduled      — Cron jobs (nightly aggregation, cleanup)
  └── zentrik:default        — Catch-all
```

**Dramatiq actors**:

```python
# modules/inbox/workers/message_processor.py
@dramatiq.actor(queue_name="messages", max_retries=3)
async def process_inbound_message(message_id: str): ...

# modules/channels/whatsapp/workers/outbound_sender.py
@dramatiq.actor(queue_name="outbound", max_retries=5,
                min_backoff=1000, max_backoff=60000)
async def send_whatsapp_message(message_id: str): ...

# modules/inbox/workers/export_worker.py
@dramatiq.actor(queue_name="exports", max_retries=2)
async def generate_export(export_id: str): ...

# shared/tasks/scheduling.py
@dramatiq.actor(queue_name="scheduled")
async def nightly_aggregation(): ...           # Usage rollups
async def cleanup_expired_exports(): ...        # Delete old export files
async def evaluate_auto_segments(): ...         # Phase M
```

**Business rules**:
- Dramatiq uses Redis as broker
- Worker middleware: logging context propagation, workspace context, Sentry error reporting
- Retry policy: exponential backoff for Meta sends, fixed for AI pipeline
- Dead letter queue: after max retries, move to `zentrik:dead_letter` for manual inspection
- Worker health check: `GET /health` includes worker heartbeat (Redis key updated every 10s by each worker)
- Docker: separate container for workers (`Dockerfile.worker`)
- Dev: single process with `--watch` flag for all queues

**Tests required**:

```
Unit:
  - Actor registered on correct queue
  - Retry policy configured correctly
  - Middleware propagates request_id

Integration:
  - Enqueue task → worker picks up → task completes
  - Task failure → retry with backoff → dead letter after max retries
  - Dramatiq broker health check
```

**Definition of done**:
- [ ] Dramatiq broker configured, workers start
- [ ] `process_inbound_message` actor works end-to-end
- [ ] Retry and dead-letter policies verified
- [ ] Worker health check reporting
- [ ] Docker Compose runs API + worker as separate services

---

## Phase P — Billing

**Goal**: Subscription plans, Stripe integration, checkout flow, webhook handling.

**Modules involved**: `modules/billing`, `integrations/stripe` (new)

**Files to create**:

```
integrations/stripe/__init__.py, client.py, webhook.py
modules/billing/__init__.py
modules/billing/domain/__init__.py, plan.py, subscription.py, events.py,
  exceptions.py, repository.py
modules/billing/application/__init__.py, plan_service.py,
  subscription_service.py, stripe_service.py, dto.py
modules/billing/infrastructure/__init__.py, models.py,
  plan_repository.py, subscription_repository.py, stripe_client.py
modules/billing/api/__init__.py, plan_router.py, subscription_router.py,
  webhook_router.py
modules/billing/tests/unit/test_subscription_service.py
modules/billing/tests/integration/test_stripe_webhook.py
```

**Database tables**:

```sql
plans (
  id UUID PK,
  name VARCHAR(200),                    -- "Starter", "Pro", "Enterprise"
  stripe_price_id VARCHAR(200) UNIQUE,  -- Stripe price ID
  price_monthly_usd INT,                -- Price in cents
  limits JSONB NOT NULL,                -- {"messages_per_month": 1000, "agents": 3, ...}
  is_public BOOL DEFAULT true,
  created_at, updated_at
)

subscriptions (
  id UUID PK, workspace_id FK→workspaces UNIQUE,
  plan_id FK→plans,
  status ENUM('active','past_due','canceled','trialing'),
  stripe_subscription_id VARCHAR(200) UNIQUE,
  stripe_customer_id VARCHAR(200),
  current_period_start, current_period_end,
  trial_ends_at NULL,
  canceled_at NULL,
  created_at, updated_at
)
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/billing/plans` | Any auth | List available plans |
| GET | `/api/v1/billing/subscription` | ADMIN+ | Current workspace subscription |
| POST | `/api/v1/billing/subscription/checkout` | ADMIN+ | Create Stripe checkout session → return URL |
| POST | `/api/v1/billing/subscription/portal` | ADMIN+ | Create Stripe customer portal → return URL |
| POST | `/api/v1/billing/webhook` | No (Stripe) | Stripe webhook receiver |

**Business rules**:
- Stripe checkout: create `checkout.session` with `client_reference_id = workspace_id`, success/cancel URLs
- Webhook events handled: `checkout.session.completed`, `customer.subscription.updated`, `customer.subscription.deleted`, `invoice.paid`, `invoice.payment_failed`
- Stripe webhook signature verified with `STRIPE_WEBHOOK_SECRET`
- Subscription status synced from Stripe on webhook events
- Workspace limits enforced based on active subscription plan (Phase Q)
- Plan changes: upgrade effective immediately (prorated by Stripe), downgrade at period end
- Cancellation: subscription remains active until period end, then status → `canceled`
- Past due: Stripe retries payment; if still failing after retry window, status → `past_due`, limits enforced

**Tests required**:

```
Unit:
  - Plan limit parsing
  - Subscription status transitions

Integration:
  - GET /plans returns public plans
  - POST /checkout returns Stripe URL (mock Stripe SDK)
  - Webhook signature verification
  - Webhook event: checkout.session.completed → subscription created
  - Webhook event: customer.subscription.deleted → subscription canceled
```

**Definition of done**:
- [ ] Stripe checkout flow works (test mode)
- [ ] Webhook receiver processes all 5 event types
- [ ] Subscription status synced correctly
- [ ] Workspace has exactly one subscription
- [ ] Test coverage ≥ 85% on `modules/billing/`

---

## Phase Q — Usage Limits

**Goal**: Enforce plan limits — message volume, agent count, knowledge entries. Track usage in real time. Prevent overages or flag them.

**Modules involved**: `modules/billing` (extend), `modules/inbox` (usage hooks)

**Files to create**:

```
modules/billing/application/usage_service.py
modules/billing/domain/usage_quota.py, exceptions.py
modules/billing/infrastructure/usage_recorder.py
modules/billing/tests/unit/test_usage_service.py
```

**Database tables**:

```sql
usage_events (
  id UUID PK, workspace_id FK→workspaces,
  event_type ENUM('MESSAGE_IN','MESSAGE_OUT','LLM_CALL','EXPORT','STORAGE_BYTE'),
  quantity INT DEFAULT 1,
  metadata JSONB DEFAULT '{}',
  created_at
)
CREATE INDEX idx_usage_workspace_date ON usage_events(workspace_id, created_at);
CREATE INDEX idx_usage_workspace_type ON usage_events(workspace_id, event_type);
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/usage/current` | ADMIN+ | Current month usage vs plan limits |
| GET | `/api/v1/usage/history` | ADMIN+ | Monthly usage history |
| GET | `/api/v1/usage/alerts` | ADMIN+ | Usage threshold alerts (80%, 90%, 100%) |

**Business rules**:
- Usage recorded on: inbound message, outbound message, LLM call (tokens consumed), export, file upload
- Limits checked at point of action (e.g., before LLM call, check if monthly message limit reached)
- Soft limit (80%): email notification to admins
- Hard limit (100%): block action, return 429 with error code `usage_limit_exceeded`
- Usage events written via batch insert (Redis buffer → DB flush every 60 seconds)
- Current usage queried via Redis counter (fast) with DB fallback (accurate)
- Monthly reset: counters reset on billing period boundary, not calendar month
- Threshold alerts: configurable per plan, stored in `plans.limits.alerts`

**Tests required**:

```
Unit:
  - Usage increment → Redis counter incremented
  - Limit enforcement: under → allowed, at limit → blocked
  - Monthly reset logic
  - Batch flush Redis → DB

Integration:
  - GET /usage/current returns correct stats vs plan limits
  - Action blocked when limit exceeded
  - Alert sent at 80% threshold
```

**Definition of done**:
- [ ] Usage tracked per event type
- [ ] Hard limit enforcement blocks actions
- [ ] Alert thresholds trigger
- [ ] Redis counters + DB batch flush working
- [ ] Test coverage ≥ 85% on usage module

---

## Phase R — Analytics

**Goal**: Dashboards and reports for workspace admins — message volume, response times, handoff rates, token consumption, cost per workspace.

**Modules involved**: `modules/analytics`

**Files to create**:

```
modules/analytics/__init__.py
modules/analytics/domain/__init__.py, metric.py, dashboard.py, report.py,
  events.py, repository.py
modules/analytics/application/__init__.py, dashboard_service.py,
  report_service.py, dto.py
modules/analytics/infrastructure/__init__.py, models.py,
  analytics_repository.py, report_generator.py
modules/analytics/api/__init__.py, dashboard_router.py, reports_router.py
modules/analytics/workers/__init__.py, usage_aggregator.py
modules/analytics/tests/unit/test_dashboard_service.py
modules/analytics/tests/integration/test_analytics_router.py
```

**Database tables**:

```sql
-- Pre-aggregated metrics (populated by nightly cron)
workspace_daily_stats (
  id UUID PK, workspace_id FK→workspaces, date DATE,
  messages_in INT DEFAULT 0,
  messages_out INT DEFAULT 0,
  tokens_used INT DEFAULT 0,
  llm_calls INT DEFAULT 0,
  handoffs INT DEFAULT 0,
  avg_response_time_ms INT,
  p95_response_time_ms INT,
  blocked_messages INT DEFAULT 0,
  new_conversations INT DEFAULT 0,
  resolved_conversations INT DEFAULT 0,
  UNIQUE(workspace_id, date)
)

reports (
  id UUID PK, workspace_id FK→workspaces, created_by FK→users,
  type ENUM('conversation_export','usage_summary','performance','custom'),
  params JSONB,                         -- Date range, filters, metrics
  status ENUM('pending','processing','completed','failed'),
  file_url TEXT NULL,                   -- S3 URL
  file_format VARCHAR(10),              -- json, csv, pdf
  error_message TEXT NULL,
  created_at, completed_at
)
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/analytics/summary` | VIEWER+ | Current period KPIs (msg volume, response time, handoff rate) |
| GET | `/api/v1/analytics/timeline` | VIEWER+ | Daily breakdown for date range |
| GET | `/api/v1/analytics/top-contacts` | VIEWER+ | Most active contacts |
| GET | `/api/v1/analytics/agent-performance` | EDITOR+ | Agent metrics: blocked rate, fallback rate, avg tokens |
| POST | `/api/v1/analytics/reports` | EDITOR+ | Generate custom report |
| GET | `/api/v1/analytics/reports` | VIEWER+ | List reports |
| GET | `/api/v1/analytics/reports/{id}/download` | VIEWER+ | Download report file |

**Business rules**:
- Dashboard queries hit `workspace_daily_stats` for current period (fast pre-aggregated)
- Timeline: up to 90 days of daily stats, 12 months of monthly rollups
- Agent performance: blocked_rate = blocked_replies / total_replies, fallback_rate = fallback_replies / total_replies
- `workspace_daily_stats` populated by nightly cron (Dramatiq scheduled actor)
- Current day: live query against `messages` + `usage_events` (merged with latest pre-aggregated)
- Reports: async generation, stored in S3, auto-deleted after 30 days
- Data retention: `workspace_daily_stats` kept for 24 months; raw `usage_events` pruned after 6 months

**Tests required**:

```
Unit:
  - Metric computation: handoff_rate, blocked_rate, avg_response_time
  - Date range aggregation
  - Report generation lifecycle

Integration:
  - Summary endpoint returns correct KPIs
  - Timeline pagination
  - Report: create → poll → download
  - Cross-workspace isolation in analytics
```

**Definition of done**:
- [ ] Dashboard summary endpoint with correct KPIs
- [ ] Timeline endpoint with daily stats
- [ ] Report generation (async) works
- [ ] Nightly aggregation cron populates daily stats
- [ ] Test coverage ≥ 85% on `modules/analytics/`

---

## Phase S — Audit Logs

**Goal**: Immutable audit trail for every mutating action. Queryable by workspace admins and platform operators. Compliance-ready.

**Modules involved**: `modules/audit`

**Files to create**:

```
modules/audit/__init__.py
modules/audit/domain/__init__.py, audit_entry.py, events.py, repository.py
modules/audit/application/__init__.py, audit_service.py, dto.py
modules/audit/infrastructure/__init__.py, models.py, audit_repository.py,
  audit_listener.py
modules/audit/api/__init__.py, audit_router.py
modules/audit/tests/unit/test_audit_service.py
modules/audit/tests/integration/test_audit_router.py
```

**Database tables**:

```sql
audit_entries (
  id UUID PK,
  workspace_id FK→workspaces NOT NULL,
  actor_id UUID,                        -- User who performed action (NULL for system)
  actor_email VARCHAR(320),
  action VARCHAR(100) NOT NULL,         -- "user.registered", "workspace.created", "agent.updated"
  resource_type VARCHAR(100) NOT NULL,  -- "user", "workspace", "agent", "conversation"
  resource_id UUID NOT NULL,
  diff JSONB,                           -- {"field": {"old": ..., "new": ...}}
  ip_address INET,
  user_agent TEXT,
  created_at
)
CREATE INDEX idx_audit_workspace_date ON audit_entries(workspace_id, created_at DESC);
CREATE INDEX idx_audit_action ON audit_entries(workspace_id, action);
CREATE INDEX idx_audit_resource ON audit_entries(resource_type, resource_id);
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/audit/log` | ADMIN+ | Query audit entries (filter by action, resource, actor, date range) |
| GET | `/api/v1/audit/log/{id}` | ADMIN+ | Single audit entry detail |
| GET | `/api/v1/admin/audit/log` | Platform admin | Cross-workspace audit query |

**Business rules**:
- Every mutating endpoint writes an audit entry (hooked via shared event bus or middleware)
- Audit entries are INSERT-only — never updated or deleted
- `diff`: JSON object of changed fields `{"old": ..., "new": ...}` for updates; null for creates; `{"deleted": true}` for deletes
- Sensitive fields excluded from diff: `password_hash`, `access_token_encrypted`, `jwt_secret_key`
- IP address and User-Agent captured from request context
- System actions (background workers, cron jobs) have `actor_id = NULL`, `actor_email = "system"`
- Retention: 2 years for paid plans, 90 days for free
- Export: admins can export audit log as CSV (uses same export infra from Phase N)
- Audit listener: subscribes to shared event bus. Any module publishes `AuditableAction` → audit listener persists it. No module imports `audit` directly.

**Tests required**:

```
Unit:
  - Audit entry creation with correct fields
  - Sensitive field filtering from diff
  - Event bus subscriber produces audit entries

Integration:
  - User action → audit entry created
  - Query by action type, resource, date range
  - Sensitive fields NOT in diff
  - Cross-workspace isolation
  - Admin endpoint returns all workspace entries
```

**Definition of done**:
- [ ] Every mutating endpoint produces an audit entry
- [ ] Sensitive fields excluded from diff
- [ ] Queryable by all filter dimensions
- [ ] Admin cross-workspace query works
- [ ] Test coverage ≥ 85% on `modules/audit/`

---

## Phase T — Roles & Permissions (Refined)

**Goal**: Move from hardcoded role checks to a permission-based system. Define fine-grained permissions per resource type. Make RBAC extensible.

**Modules involved**: `modules/iam` (extend)

**Files to create**:

```
modules/iam/domain/permission.py         # Permission enum + role→permission mapping
modules/iam/application/permission_service.py
modules/iam/api/permission_deps.py       # require_permission(Permission.XXX)
```

**Permissions enum**:

```python
class Permission(StrEnum):
    # Workspace
    WORKSPACE_READ = "workspace:read"
    WORKSPACE_WRITE = "workspace:write"
    WORKSPACE_DELETE = "workspace:delete"
    WORKSPACE_MANAGE_MEMBERS = "workspace:manage_members"

    # Agents
    AGENT_READ = "agent:read"
    AGENT_WRITE = "agent:write"
    AGENT_DELETE = "agent:delete"
    AGENT_TEST = "agent:test"

    # Knowledge
    KNOWLEDGE_READ = "knowledge:read"
    KNOWLEDGE_WRITE = "knowledge:write"

    # Conversations
    CONVERSATION_READ = "conversation:read"
    CONVERSATION_REPLY = "conversation:reply"
    CONVERSATION_MANAGE = "conversation:manage"     # handoff, status change, delete

    # Customers
    CUSTOMER_READ = "customer:read"
    CUSTOMER_WRITE = "customer:write"
    CUSTOMER_BLOCK = "customer:block"

    # Channels
    CHANNEL_READ = "channel:read"
    CHANNEL_MANAGE = "channel:manage"               # connect, disconnect

    # Billing
    BILLING_READ = "billing:read"
    BILLING_MANAGE = "billing:manage"               # subscribe, cancel, change plan

    # Analytics
    ANALYTICS_READ = "analytics:read"

    # Audit
    AUDIT_READ = "audit:read"
```

**Role → Permission mapping**:

| Permission | OWNER | ADMIN | EDITOR | VIEWER |
|------------|-------|-------|--------|--------|
| `workspace:*` | All | Read, Write, Manage Members | Read | Read |
| `agent:*` | All | All | All except Delete | Read |
| `knowledge:*` | All | All | All | Read |
| `conversation:*` | All | All | Read, Reply, Manage | Read |
| `customer:*` | All | All | Read, Write | Read |
| `channel:*` | All | All | Read | Read |
| `billing:*` | All | All | Read | Read |
| `analytics:*` | All | Read | Read | Read |
| `audit:*` | All | Read | Read | — |

**Business rules**:
- `require_permission(perm)` dependency replaces ad-hoc role checks
- Permission check: load user's role in workspace → get permission set → check `perm in permissions`
- If user is global admin (`users.is_platform_admin = true`), bypass workspace permission checks
- Future: custom roles (stored in `roles` table with custom permission JSONB). Out of MVP scope but schema-ready.

**Tests required**:

```
Unit:
  - Role → permission mapping: all roles return correct permission set
  - Permission check: OWNER has all, VIEWER has only read
  - Custom role with subset of permissions (future-proof)

Integration:
  - VIEWER blocked on all write endpoints
  - EDITOR blocked on billing, channel management
  - ADMIN blocked on workspace delete
```

**Definition of done**:
- [ ] All existing endpoints migrated from role-check to permission-check
- [ ] Permission matrix enforced
- [ ] No regression in endpoint access
- [ ] Test coverage ≥ 90% on permission system

---

## Phase U — Media Support

**Goal**: Handle WhatsApp media messages (images, audio, video, documents). Download media from Meta, store in S3, expose via API. Support sending media replies.

**Modules involved**: `modules/channels/whatsapp` (extend), `modules/inbox` (extend), `integrations/storage`

**Files to create**:

```
integrations/storage/__init__.py, s3_client.py
modules/channels/whatsapp/infrastructure/media_handler.py
modules/inbox/api/message_router.py    # Extend with media endpoints
```

**No new database tables** — media metadata stored in `messages.metadata` JSONB:

```json
{
  "media": {
    "type": "image",
    "meta_media_id": "abc123",
    "mime_type": "image/jpeg",
    "size_bytes": 245760,
    "s3_key": "workspaces/{ws_id}/media/{message_id}.jpg",
    "thumbnail_s3_key": "workspaces/{ws_id}/media/{message_id}_thumb.jpg"
  }
}
```

**Endpoints**:

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/messages/{id}/media` | Download media file (proxy or redirect to S3) |
| GET | `/api/v1/messages/{id}/media/thumbnail` | Download thumbnail (images only) |

**Business rules**:
- Inbound media: webhook receives media message → download from Meta Media API (`GET /v21.0/{media_id}`) → store in S3 → store message with media metadata
- Media download: async (Dramatiq actor) — webhook acks immediately, media fetched in background
- Supported types: image (JPEG, PNG, WebP), audio (OGG, MP3), video (MP4), document (PDF, DOCX)
- Max file size: 16MB (WhatsApp limit). Larger files rejected by Meta before we see them.
- Outbound media: POST media to Meta via `POST /v21.0/{phone_number_id}/media` first, then send message with media ID
- S3 path: `workspaces/{workspace_id}/media/{message_id}.{ext}`
- Thumbnails: auto-generated for images (200x200, WebP)
- Download: pre-signed S3 URL with 15-min expiry (redirect), or proxy through API (stream, for auth)
- Retention: media deleted 90 days after conversation is CLOSED (configurable)

**Tests required**:

```
Unit:
  - Media download from Meta API
  - S3 upload + pre-signed URL generation
  - Media metadata extraction

Integration:
  - Inbound image message → media downloaded, stored, message saved with metadata
  - GET media endpoint → pre-signed URL redirect
  - Thumbnail generation
```

**Definition of done**:
- [ ] Inbound media downloaded and stored in S3
- [ ] Media download endpoint serves files (pre-signed URL)
- [ ] Thumbnails generated for images
- [ ] Async processing doesn't block webhook ack
- [ ] Test coverage ≥ 80% on media handling

---

## Phase V — WhatsApp Templates

**Goal**: Send WhatsApp message templates (marketing, utility, authentication). Template management and sending API.

**Modules involved**: `modules/channels/whatsapp` (extend)

**Files to create**:

```
modules/channels/whatsapp/application/template_service.py
modules/channels/whatsapp/api/template_router.py
```

**Database tables**:

```sql
whatsapp_templates (
  id UUID PK, workspace_id FK→workspaces, channel_id FK→whatsapp_channels,
  meta_template_id VARCHAR(200),        -- Meta template ID
  name VARCHAR(200),                    -- Template name
  language VARCHAR(10),                 -- "en", "es", etc.
  category ENUM('MARKETING','UTILITY','AUTHENTICATION'),
  status ENUM('PENDING','APPROVED','REJECTED','PAUSED'),
  components JSONB,                     -- Header, body, footer, buttons config
  created_at, updated_at
)
```

**Endpoints**:

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/api/v1/channels/whatsapp/{channel_id}/templates` | VIEWER+ | List templates |
| POST | `/api/v1/channels/whatsapp/{channel_id}/templates/sync` | EDITOR+ | Sync templates from Meta |
| POST | `/api/v1/channels/whatsapp/{channel_id}/templates/send` | EDITOR+ | Send template message to contact |

**Business rules**:
- Templates managed in Meta Business Manager; API sync pulls them periodically
- Send template: `POST /v21.0/{phone_number_id}/messages` with `type: "template"` + template name, language, and parameters
- Template parameters: header text/media, body text variables, button payloads
- Template send creates OUTBOUND message in conversation (auto-creates conversation if none open)
- Sync: GET from Meta API (`GET /v21.0/{waba_id}/message_templates`), upsert into local table
- Only APPROVED templates can be sent
- Rate limit: 1 template sync per channel per 5 minutes

**Tests required**:

```
Unit:
  - Template send → Meta API call with correct payload
  - Template with parameters → variables interpolated
  - Sync → Meta templates upserted to local DB

Integration:
  - List templates from local DB
  - Sync templates (mock Meta API)
  - Send template → message created, Meta API called
```

**Definition of done**:
- [ ] Template sync from Meta works
- [ ] Send template message to contact
- [ ] Template parameters correctly interpolated
- [ ] Test coverage ≥ 85% on template module

---

## Phase W — Hardening

**Goal**: Production readiness — rate limiting, idempotency, security headers, error resilience, performance optimization.

**Modules involved**: All modules

**Files to create/update**:

```
shared/api/middleware/rate_limit.py      # Per-user, per-IP, per-workspace rate limiters
shared/api/middleware/security_headers.py # HSTS, CSP, X-Content-Type-Options
shared/api/middleware/idempotency.py     # Idempotency-Key header support
bootstrap/middleware.py                  # Register all new middleware
ops/scripts/load_test.py                 # Locust/k6 load test script
```

**Checklist**:

**Rate Limiting**:
- [ ] Per-user: 100 req/min (sliding window, Redis)
- [ ] Per-IP: 30 req/min on auth endpoints
- [ ] Per-workspace: 20 LLM calls/min (prevents runaway spend)
- [ ] Per-channel: 60 outbound messages/min (Meta rate limit buffer)
- [ ] Rate limit headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After`

**Idempotency**:
- [ ] `Idempotency-Key` header accepted on POST/PATCH/PUT
- [ ] First request: process, store key → response in Redis (24h TTL)
- [ ] Duplicate key: return cached response, skip processing

**Security Headers**:
- [ ] `Strict-Transport-Security: max-age=31536000; includeSubDomains`
- [ ] `X-Content-Type-Options: nosniff`
- [ ] `X-Frame-Options: DENY`
- [ ] `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`
- [ ] `Referrer-Policy: strict-origin-when-cross-origin`

**Error Resilience**:
- [ ] Circuit breaker on Meta API (5 failures in 60s → open for 30s)
- [ ] Circuit breaker on OpenAI API (3 failures in 30s → open for 15s)
- [ ] DB connection pool: connection timeout 5s, pool timeout 10s, max overflow 10
- [ ] Graceful shutdown: drain HTTP connections (30s), finish in-flight tasks, close DB pool

**Performance**:
- [ ] DB query optimization: review EXPLAIN ANALYZE on top 10 queries
- [ ] Redis pipelining for batch operations
- [ ] Connection pooling tuned: API = 20, Worker = 30
- [ ] Response compression: GZip for JSON responses > 1KB
- [ ] Static health endpoint: no DB/Redis dependency (always returns 200 for load balancer)

**Load Test** (targets):
- [ ] Health endpoint: 5000 req/s sustained
- [ ] Auth login: 200 req/s, p95 < 200ms
- [ ] Conversation list: 100 req/s, p95 < 300ms
- [ ] Webhook ingest: 500 req/s, p95 < 100ms (ack only)

**Tests**:

```
Unit:
  - Rate limiter: sliding window accuracy
  - Idempotency: first call processes, duplicate returns cached
  - Circuit breaker state transitions

Integration:
  - Rate limit headers present
  - 429 response after threshold
  - Duplicate Idempotency-Key → 200 with cached response
  - Security headers present on all responses
```

**Definition of done**:
- [ ] Rate limiting enforced at all 4 levels
- [ ] Idempotency keys work for all mutating endpoints
- [ ] Security headers present on all responses
- [ ] Circuit breakers trip on external API failures
- [ ] Load test meets all 4 targets
- [ ] Graceful shutdown verified (zero dropped requests)

---

## Phase X — Testing

**Goal**: Comprehensive test suite with ≥ 80% overall coverage, 100% on auth/guardrails/billing. E2E tests for critical flows. CI/CD integration.

**Modules involved**: All modules

**Files to create**:

```
tests/e2e/test_full_onboarding.py
tests/e2e/test_webhook_to_reply.py
tests/e2e/test_handoff_flow.py
tests/e2e/test_billing_flow.py
tests/fixtures/seed_data.py
.github/workflows/ci.yml                 # or equivalent CI config
ops/scripts/coverage_report.sh
```

**Checklist**:

**Coverage Targets**:
- [ ] Overall: ≥ 80% line coverage
- [ ] `modules/iam`: ≥ 90% (auth is critical)
- [ ] `modules/inbox/guardrail_*`: ≥ 95% (safety-critical)
- [ ] `modules/billing`: ≥ 90% (financial)
- [ ] `shared/kernel`: ≥ 90% (foundational)

**E2E Tests (at least 4)**:
- [ ] Full onboarding: register → create workspace → connect WhatsApp → configure agent → add knowledge → send test message
- [ ] Webhook → AI reply: real (VCR-recorded) Meta webhook → pipeline → Meta send
- [ ] Handoff flow: AI escalation → human assigned → human replies → AI resumed
- [ ] Billing lifecycle: checkout → subscription active → usage tracked → limit hit → cancel

**CI Pipeline**:
- [ ] Ruff linting (zero errors)
- [ ] MyPy type checking (strict mode, zero errors)
- [ ] Unit tests (parallel per module)
- [ ] Integration tests (with test Postgres + Redis via Docker)
- [ ] Coverage report uploaded
- [ ] E2E tests (only on merge to main, not per-commit)
- [ ] Security scan: Bandit on all code, safety check on dependencies

**Test Infrastructure**:
- [ ] Test database: auto-created per session, migrated with Alembic
- [ ] Test Redis: isolated DB index (1 for tests)
- [ ] Fixture factories: `UserFactory`, `WorkspaceFactory`, `AgentFactory`, etc.
- [ ] HTTP client fixture: `AsyncClient(app, base_url="http://test")` with auth header
- [ ] VCR for external APIs: Meta, OpenAI, Stripe (record once, replay in CI)

**Definition of done**:
- [ ] All coverage targets met
- [ ] All 4 E2E tests passing
- [ ] CI pipeline green on every commit
- [ ] Security scan clean (no high/critical findings)
- [ ] README includes test run instructions

---

## Phase Y — Documentation

**Goal**: Complete developer and API documentation. Onboarding guide for new team members.

**Files to create/update**:

```
README.md                               # Update with full setup guide
docs/API_CONTRACTS.md                   # Every endpoint with request/response examples
docs/DATABASE.md                        # ERD, table descriptions, indexing strategy
docs/SETUP.md                           # Local dev setup from scratch
docs/DEPLOYMENT.md                      # Production deployment guide
docs/SECURITY.md                        # Security architecture, secret rotation, incident response
docs/ADRs/                              # Architecture Decision Records
docs/ADRs/001-modular-monolith.md
docs/ADRs/002-async-dramatiq.md
docs/ADRs/003-guardrail-engine.md
docs/ADRs/004-jwt-refresh-rotation.md
docs/ADRs/005-meta-webhook-security.md
```

**Checklist**:

- [ ] `README.md`: project overview, quick start, architecture diagram, links to all docs
- [ ] `API_CONTRACTS.md`: every endpoint group with method, path, auth, request body, response body, error codes
- [ ] `DATABASE.md`: entity relationship diagram, table descriptions, index list, migration guide
- [ ] `SETUP.md`: prerequisites, venv creation, env vars, DB setup, Redis setup, Meta app setup, first run
- [ ] `DEPLOYMENT.md`: Docker build, env management, migration strategy, rollback, health checks
- [ ] `SECURITY.md`: auth architecture, secret management, webhook security, data encryption, incident response runbook
- [ ] ADRs: key architectural decisions with context, options considered, decision, and consequences

**Definition of done**:
- [ ] New developer can set up and run the project following SETUP.md
- [ ] API reference is complete (every endpoint documented)
- [ ] ADRs cover all major architectural decisions
- [ ] README contains architecture diagram (Mermaid or image)

---

## Phase Z — Launch Readiness

**Goal**: Pre-launch checklist. Production environment, monitoring, alerting, backups, runbooks. Ship it.

**Checklist**:

**Infrastructure**:
- [ ] Production Postgres: provisioned, connection pooling (PgBouncer), automated backups (daily, 30-day retention)
- [ ] Production Redis: provisioned, persistence enabled (AOF), memory limit set
- [ ] DNS: `api.zentrik.ai` → load balancer / Vercel / Fly.io
- [ ] TLS: SSL certificate provisioned, auto-renewal configured
- [ ] Secrets: all production secrets in secure store (env vars or secret manager), NOT in code or config files
- [ ] Docker images built and pushed to registry

**Monitoring & Alerting**:
- [ ] Uptime monitoring: `/health` pinged every 30s, alert if down > 1 min
- [ ] API latency: p50, p95, p99 per endpoint, alert if p95 > 2s for 5 min
- [ ] Error rate: 5xx percentage, alert if > 1% for 5 min
- [ ] Webhook processing: queue depth, processing latency, alert if queue > 100 pending
- [ ] LLM cost: daily spend tracked, alert if > budget + 20%
- [ ] DB: connection pool utilization, slow queries (> 500ms), alert if pool > 80%
- [ ] Redis: memory usage, eviction rate, alert if memory > 80% or evictions > 0

**Runbooks** (written procedures for):
- [ ] Deploy new version (zero-downtime)
- [ ] Rollback a bad deploy
- [ ] Rotate secrets (JWT, WhatsApp, Stripe)
- [ ] Database migration (online + rollback)
- [ ] Incident: Meta webhook delivery failures
- [ ] Incident: OpenAI API outage
- [ ] Incident: database connection exhaustion
- [ ] Restore from backup
- [ ] Scale up/down

**Pre-Launch Testing**:
- [ ] Penetration test (OWASP Top 10): auth bypass, injection, XSS, CSRF, SSRF, privilege escalation
- [ ] Load test at 2x expected launch traffic, all endpoints
- [ ] Soak test: 24h at expected traffic, monitor memory leaks, connection leaks
- [ ] Disaster recovery test: restore DB from backup, verify all data intact
- [ ] Meta API sandbox: full end-to-end with real WhatsApp test numbers
- [ ] Stripe test mode: full checkout → webhook → subscription lifecycle

**Launch Day**:
- [ ] Feature flags: ability to disable AI pipeline without affecting webhook ingestion
- [ ] Database backup taken immediately before launch
- [ ] Team on standby: backend dev, SRE, product
- [ ] Rollback plan rehearsed
- [ ] Monitoring dashboards open and verified
- [ ] Launch checklist signed off by engineering lead

**Post-Launch (first 48h)**:
- [ ] Hourly check: error rates, latency, cost, queue depth
- [ ] Daily check: new workspaces, active conversations, AI reply quality (manual sample)
- [ ] Retrospective scheduled for 1 week post-launch

**Definition of done**:
- [ ] Production environment provisioned and secured
- [ ] Monitoring + alerting configured and tested
- [ ] All runbooks written and accessible
- [ ] Pre-launch testing complete (pentest, load, soak, DR)
- [ ] Launch checklist signed off
- [ ] Team ready for launch day

---

## Timeline Estimate

| Phase | Description | Effort (days) | Depends On |
|-------|-------------|---------------|------------|
| A | Project Foundation | Done | — |
| B | Register/Login/Auth | 5–7 | A |
| C | Workspace/Tenant Mgmt | 4–6 | B |
| D | Meta Onboarding State Machine | 5–8 | C |
| E | WhatsApp Integration | 5–7 | D |
| F | Conversations & Messages | 4–6 | C, E |
| G | Knowledge Base | 3–4 | C |
| H | Agent Configuration | 3–4 | C |
| I | Prompt Engine | 3–4 | G, H, F |
| J | AI Reply Generation | 3–4 | I |
| K | Guardrails | 4–6 | J |
| L | Full Auto-Reply Pipeline | 3–5 | E, F, I, J, K |
| M | Customer Memory | 2–3 | F |
| N | Inbox | 3–4 | F, M |
| O | Background Jobs | 3–4 | L |
| P | Billing | 5–7 | C |
| Q | Usage Limits | 3–4 | P |
| R | Analytics | 4–6 | Q, N |
| S | Audit Logs | 3–4 | B, C |
| T | Roles & Permissions | 3–4 | B, C |
| U | Media Support | 3–4 | E |
| V | WhatsApp Templates | 2–3 | E |
| W | Hardening | 5–7 | All above |
| X | Testing | 5–7 | All above |
| Y | Documentation | 3–5 | All above |
| Z | Launch Readiness | 5–10 | All above |

**MVP scope (phases A–L)**: ~50–70 engineering days. Delivers: auth, workspaces, WhatsApp connection, AI auto-reply with guardrails, conversation storage.

**Post-MVP (phases M–T)**: ~35–50 days. Delivers: billing, analytics, audit, refined permissions, media, templates.

**Production hardening (phases W–Z)**: ~18–29 days. Delivers: rate limiting, security, comprehensive testing, docs, launch readiness.
