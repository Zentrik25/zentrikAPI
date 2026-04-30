# Zentrik API — System Design Document

## 1. High-Level Architecture

```
                          ┌────────────────────────────┐
                          │       Meta Webhook          │
                          │  (inbound WhatsApp msgs)    │
                          └────────────┬───────────────┘
                                       │ POST /whatsapp/webhook
                                       ▼
┌──────────────┐     ┌─────────────────────────────────────┐     ┌──────────────┐
│   Client     │────▶│           FastAPI Server             │────▶│  PostgreSQL  │
│  (Next.js    │     │                                     │     │  (primary)   │
│   frontend)  │     │  ┌─────────┐  ┌──────────────────┐  │     └──────────────┘
└──────────────┘     │  │  Auth   │  │  Message Router  │  │
                     │  │ Module  │  │  (webhook ingest) │  │     ┌──────────────┐
                     │  └─────────┘  └────────┬─────────┘  │────▶│    Redis     │
                     │                        │            │     │ (cache/dedupe│
                     │  ┌──────────────────────▼────────┐  │     │  /queue/broker)│
                     │  │       Task Queue (Dramatiq)    │  │     └──────────────┘
                     │  │   message.process_inbound()    │  │
                     │  └──────────────┬─────────────────┘  │     ┌──────────────┐
                     │                 │                    │────▶│   OpenAI /   │
                     │  ┌──────────────▼─────────────────┐  │     │   LLM API    │
                     │  │      AI Pipeline Worker        │  │     └──────────────┘
                     │  │  context → LLM → guard → send  │  │
                     │  └────────────────────────────────┘  │     ┌──────────────┐
                     └─────────────────────────────────────┘────▶│  Meta Graph  │
                                                                │  API (send)  │
                                                                └──────────────┘
```

**Key architectural decisions:**

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Async framework | FastAPI + asyncpg | Native async, no thread pools for DB I/O |
| ORM | SQLAlchemy 2.0 async | Mature, Alembic integration, async session |
| Task queue | Dramatiq + Redis broker | Lighter than Celery, no Django dependency, good async story |
| Serialization | orjson | Fastest Python JSON codec, already in dependencies |
| Token encoding | python-jose (JWT) | Already in deps, no JWK endpoint needed for HS256 |
| LLM abstraction | Provider interface | Swap OpenAI ↔ Anthropic ↔ self-hosted without pipeline changes |
| Idempotency | Redis SETNX with TTL | Lightweight, no DB writes for dedupe |

## 2. Module Boundaries

```
app/
├── bootstrap/          # App factory, wiring (Phase A — DONE)
├── main.py             # Entry point (Phase A — DONE)
├── shared/             # Cross-cutting (Phase A — DONE)
│   ├── api/            # Response envelope, deps, error helpers
│   ├── db/             # Session, Base model, UnitOfWork
│   └── kernel/         # Config, logging, security, exceptions, enums
│
├── domains/            # Domain modules (Phases B–F)
│   ├── auth/           # Registration, login, JWT, refresh, RBAC
│   ├── workspaces/     # Workspace CRUD, membership, roles
│   ├── whatsapp/       # Meta OAuth, webhook, channel management
│   ├── agents/         # AI agent configuration
│   ├── knowledge/      # Business knowledge entries
│   ├── conversations/  # Conversation + message storage, export
│   ├── contacts/       # Contact management
│   ├── guardrails/     # Guardrail rule CRUD + evaluation engine
│   ├── usage/          # Usage event tracking + queries
│   └── admin/          # Platform admin routes
│
├── integrations/       # External service adapters
│   ├── llm/            # LLM provider interface + OpenAI impl
│   ├── meta/           # Meta WhatsApp Cloud API client
│   └── email/          # Email provider (password reset, invites)
│
└── workers/            # Dramatiq actors (background tasks)
    ├── broker.py        # Broker config, middleware
    ├── messages.py      # Inbound message processing pipeline
    └── notifications.py # Email, webhook outbound notifications
```

**Module dependency rule**: domains can depend on `shared/` and `integrations/`. domains must NOT import from other domains. Cross-domain coordination happens at the worker/task layer.

## 3. Request Flow (Standard CRUD)

```
Client
  │
  │  POST /api/v1/workspaces
  │  Authorization: Bearer <access_token>
  │
  ▼
Middleware stack (in order):
  ├─ 1. RequestIdMiddleware         — attach X-Request-ID (or generate UUIDv7)
  ├─ 2. RequestLoggingMiddleware    — log method, path, client_ip
  ├─ 3. RateLimitMiddleware         — check Redis sliding window per user_id
  └─ 4. CORSMiddleware             — origin check
  │
  ▼
Router → Dependency chain:
  ├─ 1. get_current_user()          — decode JWT, load user from DB, cache in request.state
  ├─ 2. require_role("ADMIN")       — check workspace membership + role ≥ required
  ├─ 3. db_session_dep()            — inject AsyncSession (auto-commit on 2xx, rollback on exception)
  │
  ▼
Handler → Service → Repository → DB
  │
  ▼
Response (ORJSONResponse):
  {
    "success": true,
    "message": "Workspace created",
    "data": { "id": "...", "name": "My Store", ... }
  }
```

**Repository pattern** — every domain module has:
- `models.py` — SQLAlchemy ORM models
- `schemas.py` — Pydantic request/response DTOs
- `repository.py` — data access, auto-filters by workspace_id
- `service.py` — business logic, validation, cross-entity coordination
- `router.py` — FastAPI route definitions, dependency wiring

## 4. Auth Flow

### 4.1 Token Architecture

```
Access Token (JWT, HS256):
  Header: { "alg": "HS256", "typ": "JWT" }
  Payload: {
    "sub": "user_uuid",
    "jti": "token_uuid",
    "exp": 1719000000,          // 30 min from issue
    "iat": 1718998200
  }
  Signature: HMAC-SHA256(payload, JWT_SECRET_KEY)

Refresh Token (opaque, stored in DB):
  - 256-bit random, SHA-256 hashed before storage
  - Stored in refresh_tokens table with user_id, expires_at, revoked_at
  - Rotated on every use (old token revoked, new token issued)
  - 7-day lifetime, extendable to 30 days with "remember me"
```

### 4.2 Login Flow

```
POST /api/v1/auth/login
Body: { "email": "...", "password": "..." }

1. Load user by email (SELECT id, email, password_hash FROM users WHERE email = $1)
2. Verify password with passlib (bcrypt)
3. Generate access_token (30 min)
4. Generate refresh_token (opaque, store hash in refresh_tokens)
5. Return:
   {
     "access_token": "eyJ...",
     "refresh_token": "a1b2c3...",
     "token_type": "bearer",
     "expires_in": 1800
   }
```

### 4.3 Token Refresh Flow

```
POST /api/v1/auth/refresh
Body: { "refresh_token": "a1b2c3..." }

1. SHA-256 hash incoming refresh_token
2. Lookup in refresh_tokens WHERE token_hash = $1 AND revoked_at IS NULL AND expires_at > now()
3. If not found → 401 (possible token reuse → revoke all tokens for user = theft detection)
4. Revoke current token (SET revoked_at = now())
5. Generate new access_token + new refresh_token (rotation)
6. Return new pair
```

### 4.4 RBAC Model

```
Roles (per workspace):
  OWNER   — full control, can delete workspace, manage billing
  ADMIN   — manage members, configure agents, view all conversations
  EDITOR  — configure agents, knowledge, guardrails, view conversations
  VIEWER  — read-only access to conversations and configuration

Permission checking:
  - User's role is stored in workspace_members.role
  - Dependency: require_role(min_role) compares enum ordinal
  - OWNER > ADMIN > EDITOR > VIEWER
  - Workspace-scoped: role applies only within that workspace
  - Global admin flag on users table for platform operators (accesses /admin routes)
```

### 4.5 get_current_user Dependency

```python
async def get_current_user(
    token: str = Depends(oauth2_scheme),
    session: AsyncSession = Depends(db_session_dep),
    redis: Redis = Depends(get_redis),
) -> User:
    # 1. Decode JWT (raises 401 on expired/invalid)
    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    user_id = payload["sub"]

    # 2. Check Redis denylist (logout, password change, role change)
    if await redis.exists(f"token_denylist:{payload['jti']}"):
        raise HTTPException(401, "Token has been revoked")

    # 3. Load user (cache hit if request is within same second)
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(401, "User not found")

    return user
```

## 5. WhatsApp Onboarding Flow (Meta Embedded Signup)

```
Step 1: Business initiates connection
  GET /api/v1/whatsapp/oauth-url?workspace_id=<id>
  → Generate state token (UUIDv7), store in Redis: state:{token} → {workspace_id, user_id}
  → Return Meta OAuth URL:
    https://www.facebook.com/v21.0/dialog/oauth?
      client_id={META_APP_ID}
      &redirect_uri={OUR_CALLBACK_URL}
      &state={state_token}
      &config_id={META_CONFIG_ID}
      &response_type=code

Step 2: User completes Meta OAuth
  → Meta redirects to our callback with ?code=...&state=...

Step 3: Callback handler
  POST /api/v1/whatsapp/callback?code=...&state=...
  1. Validate state token against Redis → get workspace_id, user_id
  2. Exchange code for access token (POST graph.facebook.com/v21.0/oauth/access_token)
  3. Query user's WhatsApp Business Accounts (GET /v21.0/me/businesses)
  4. For each WABA, query phone numbers (GET /v21.0/{waba_id}/phone_numbers)
  5. Register webhook on the WABA (POST /v21.0/{waba_id}/subscribed_apps)
  6. Store channel:
     INSERT INTO whatsapp_channels (workspace_id, waba_id, phone_number_id,
       phone_number, access_token_encrypted, meta_app_id)
  7. Delete state from Redis
  8. Return channel details

Step 4: Channel is live
  → Webhook verification: Meta sends GET /whatsapp/webhook?hub.mode=subscribe&hub.verify_token=X
  → Respond with hub.challenge
  → Inbound messages begin flowing
```

**Token encryption**: WhatsApp access tokens are encrypted at rest using AES-256-GCM. The encryption key is stored in server environment only (`WHATSAPP_TOKEN_ENCRYPTION_KEY`), never in the DB.

## 6. Webhook Flow (Inbound Message)

```
Meta POST /api/v1/whatsapp/webhook
Headers: X-Hub-Signature-256: sha256=<hmac>

┌─────────────────────────────────────────────────────────┐
│ STEP 0: Signature Verification                          │
│   HMAC-SHA256(payload, WHATSAPP_APP_SECRET) == signature│
│   Fail → 401                                            │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 1: Parse & Validate                                │
│   - Extract entry[].changes[].value                      │
│   - Validate structure (messages, metadata)             │
│   - Extract: message_id, from_number, timestamp,        │
│              text/type, workspace → phone_number_id map  │
│   Fail → 200 (ack to Meta, log error, don't retry)      │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 2: Deduplication                                   │
│   Redis SETNX "msg:{message_id}" "1" EX 86400           │
│   If key already exists → 200 (duplicate, discard)      │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 3: Resolve Context                                 │
│   - Lookup whatsapp_channel by phone_number_id           │
│     → get workspace_id, agent config id                 │
│   - Upsert contact (SELECT/INSERT by whatsapp_number)   │
│   - Find or create open conversation for this contact   │
│   - Store inbound message                               │
│   Fail → store message, flag for manual review, log     │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 4: Enqueue Processing                              │
│   Dramatiq: message.process_inbound.send(message_id)    │
│   Respond 200 to Meta IMMEDIATELY (< 200ms target)      │
└─────────────────────────────────────────────────────────┘
```

**Why 200 even on parse failure?** Meta retries webhooks that return non-2xx. If the payload is malformed, retrying won't fix it. We always 200 and log internally for investigation.

## 7. AI Reply Pipeline (Background Worker)

```
Dramatiq Actor: message.process_inbound(message_id)

┌─────────────────────────────────────────────────────────┐
│ STEP 1: Load Pipeline Context                           │
│   message = SELECT * FROM messages WHERE id = $1        │
│   conversation = SELECT * FROM conversations WHERE id = │
│     message.conversation_id                             │
│   contact = SELECT * FROM contacts WHERE id =           │
│     conversation.contact_id                             │
│   workspace = SELECT * FROM workspaces WHERE id =       │
│     conversation.workspace_id                           │
│   agent = SELECT * FROM agents WHERE workspace_id =     │
│     conversation.workspace_id AND is_active = true      │
│   guardrails = SELECT * FROM guardrails WHERE           │
│     workspace_id = conversation.workspace_id AND         │
│     is_active = true                                    │
│   knowledge = SELECT * FROM knowledge_entries WHERE     │
│     workspace_id = conversation.workspace_id            │
│                                                         │
│   If no active agent configured → skip, log, return     │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 2: Pre-process                                     │
│   - Skip if contact.is_blocked                          │
│   - Skip if conversation.status is not OPEN              │
│   - Acquire per-conversation lock (Redis SETNX          │
│     "conv_lock:{id}" EX 30) — prevents concurrent       │
│     pipeline runs racing on the same conversation       │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 3: Assemble Context                                │
│   messages = [                                          │
│     { "role": "system", "content": system_prompt },     │
│     // Knowledge injected as context                    │
│     { "role": "system", "content": "BUSINESS INFO:\n" + │
│       join(knowledge_entries, "\n") },                  │
│     // Last N messages as history                       │
│     ...recent_history,                                  │
│     // Current message                                  │
│     { "role": "user", "content": message.content }      │
│   ]                                                     │
│                                                         │
│   Token budget: 80% of model context window reserved    │
│   for messages. Trim oldest messages if over budget.    │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 4: Call LLM                                        │
│   provider = LLMProvider.for_model(agent.model)         │
│   response = await provider.chat(messages, {            │
│     "temperature": agent.temperature,                   │
│     "max_tokens": agent.max_tokens,                     │
│   })                                                    │
│                                                         │
│   Track: tokens_used, latency_ms, model, provider       │
│   Timeout: 15s (fail open → human handoff fallback)     │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 5: Guardrail Check                                 │
│   for each guardrail in guardrails:                     │
│     if type == "regex_block":                           │
│       match = re.search(pattern, response.content)      │
│       if match → BLOCK, log, send fallback              │
│     if type == "pii_detect":                            │
│       if has_pii(response.content) → BLOCK              │
│     if type == "link_allowlist":                        │
│       extract URLs → if any not in allowlist → STRIP   │
│     if type == "max_length":                            │
│       if len(response.content) > max → TRUNCATE         │
│                                                         │
│   If BLOCKed:                                           │
│     - Store blocked reply in messages (metadata:        │
│       {blocked: true, reason: "pii_detect"})            │
│     - Send fallback reply (configurable per workspace)  │
│     - Log to guardrail_log                              │
│     - Emit event: guardrail.blocked                     │
│   If PASSED: continue                                   │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 6: Send Reply via Meta API                         │
│   POST /v21.0/{phone_number_id}/messages               │
│   Authorization: Bearer {access_token}                  │
│   Body: {                                               │
│     "messaging_product": "whatsapp",                    │
│     "to": "{contact.whatsapp_number}",                  │
│     "type": "text",                                     │
│     "text": { "body": "{final_content}" }               │
│   }                                                     │
│                                                         │
│   Retry: 3x with exponential backoff (1s, 3s, 9s)      │
│   Fail → log, store as pending, notify                  │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│ STEP 7: Store & Emit                                    │
│   - Store outbound message (direction=OUTBOUND)         │
│   - Record usage_event (LLM_CALL + MESSAGE_OUT)         │
│   - Release conversation lock                           │
│   - Emit event: conversation.updated                    │
└─────────────────────────────────────────────────────────┘
```

## 8. Memory / Context Strategy

### 8.1 Context Assembly Priority

```
Total token budget: model_context_window - 500 (safety margin)

Allocation:
  1. System prompt                      — fixed (from agent config)
  2. Knowledge entries                  — up to 30% of remaining
  3. Recent conversation history        — up to 60% of remaining
  4. Current message                    — whatever it takes (always included)
  5. Guardrail instructions             — fixed (appended to system prompt)
```

### 8.2 Knowledge Truncation Strategy

```
1. Fetch all active knowledge entries for workspace
2. Sort by priority (configurable) or recency
3. Concatenate with separator: "\n---\n"
4. If total tokens > knowledge budget:
   - Truncate to budget, add: "... (more business info available)"
```

### 8.3 Conversation History Window

```
1. Fetch last N messages for this conversation
2. Walk backward, accumulating tokens
3. Stop when token budget for history is exhausted
4. Always include at least the last message
5. Format: { "role": "user"|"assistant", "content": message.content }
```

## 9. Database Architecture

### 9.1 Migration Strategy

```
Production: online migrations with lock timeout
  - CREATE INDEX CONCURRENTLY (non-blocking)
  - Add nullable columns first, backfill, then NOT NULL
  - Never rename columns in-place (add new, dual-write, drop old next deploy)

Development:
  - alembic revision --autogenerate "description"
  - Review generated migration before committing
  - Each migration has upgrade() and downgrade()
```

### 9.2 Indexing Strategy

| Table | Index | Type | Purpose |
|-------|-------|------|---------|
| users | email | UNIQUE | Login lookup |
| workspace_members | (workspace_id, user_id) | UNIQUE | Membership lookup |
| workspace_members | (user_id) | B-tree | "My workspaces" query |
| whatsapp_channels | (phone_number_id) | UNIQUE | Webhook resolution |
| contacts | (workspace_id, whatsapp_number) | UNIQUE | Contact dedupe |
| conversations | (workspace_id, status) | B-tree | Active conversation listing |
| conversations | (contact_id) | B-tree | Contact's conversation history |
| messages | (conversation_id, created_at) | B-tree | Thread retrieval |
| messages | (meta_message_id) | UNIQUE | Idempotency (DB-level backup) |
| guardrail_log | (workspace_id, created_at) | B-tree | Guardrail audit queries |
| usage_events | (workspace_id, created_at) | B-tree | Usage timeline queries |
| usage_events | (workspace_id, event_type, created_at) | B-tree | Filtered usage queries |
| refresh_tokens | (token_hash) | UNIQUE | Token lookup |

### 9.3 Query Isolation Pattern

Every repository method that accesses workspace-scoped data MUST include `workspace_id` in the WHERE clause. Enforced by:

```python
class WorkspaceRepository:
    def __init__(self, session: AsyncSession, workspace_id: str):
        self.session = session
        self.workspace_id = workspace_id

    async def find_all_conversations(self, status: str | None = None):
        stmt = select(Conversation).where(
            Conversation.workspace_id == self.workspace_id  # MANDATORY
        )
        if status:
            stmt = stmt.where(Conversation.status == status)
        return (await self.session.execute(stmt)).scalars().all()
```

A middleware or dependency injects `workspace_id` into the request context so repositories are always constructed with it.

### 9.4 Encryption at Rest

| Column | Method | Key |
|--------|--------|-----|
| `whatsapp_channels.access_token` | AES-256-GCM | `WHATSAPP_TOKEN_ENCRYPTION_KEY` env var |
| `users.password_hash` | bcrypt (already hashed) | N/A |

## 10. Background Task Architecture

### 10.1 Queue Topology

```
Redis Broker
  ├── queue: "default"         — CRUD side effects (email, cache invalidation)
  ├── queue: "messages"        — Inbound message processing pipeline
  ├── queue: "outbound"        — Outbound message delivery (retry)
  └── queue: "notifications"   — Email, webhook callbacks
```

### 10.2 Worker Configuration

```
Workers: 4 separate Dramatiq worker processes
  │
  ├── worker-messages  (4 processes)  — CPU-bound via LLM I/O, highest concurrency
  ├── worker-outbound  (2 processes)  — Meta API calls with retry
  ├── worker-default   (2 processes)  — General async tasks
  └── worker-notify    (1 process)    — Low-volume notifications

Middleware (Dramatiq):
  ├── CurrentWorkspaceMiddleware  — propagate workspace context to actors
  ├── LoggingMiddleware           — structured logging with actor metadata
  ├── RetryMiddleware             — exponential backoff, max 5 retries
  └── SentryMiddleware            — error reporting
```

### 10.3 Outbound Message Delivery with Retry

```python
@dramatiq.actor(
    queue_name="outbound",
    max_retries=5,
    min_backoff=1000,      # 1 second
    max_backoff=60_000,    # 60 seconds
)
async def send_whatsapp_message(message_id: str):
    message = await message_service.get(message_id)
    channel = await channel_service.get(message.whatsapp_channel_id)

    try:
        result = await meta_client.send_message(
            access_token=decrypt(channel.access_token_encrypted),
            phone_number_id=channel.phone_number_id,
            to=message.contact.whatsapp_number,
            text=message.content,
        )
        await message_service.mark_sent(message_id, result["message_id"])
    except MetaRateLimitError:
        raise   # Let Dramatiq retry
    except MetaPermanentError as e:
        await message_service.mark_failed(message_id, str(e))
        # Notify workspace admins about delivery failure
```

## 11. LLM Provider Abstraction

```python
# app/integrations/llm/base.py

from typing import Protocol, runtime_checkable

@runtime_checkable
class LLMProvider(Protocol):
    async def chat(
        self,
        messages: list[dict[str, str]],
        config: LLMConfig,
    ) -> LLMResponse: ...

class LLMConfig:
    model: str
    temperature: float
    max_tokens: int
    extra: dict[str, Any]

class LLMResponse:
    content: str
    model: str
    tokens_prompt: int
    tokens_completion: int
    tokens_total: int
    latency_ms: int
    finish_reason: str
```

```python
# app/integrations/llm/openai.py

class OpenAIProvider:
    def __init__(self, client: AsyncOpenAI):
        self.client = client

    async def chat(self, messages, config) -> LLMResponse:
        t0 = time.monotonic()
        response = await self.client.chat.completions.create(
            model=config.model,
            messages=messages,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            **config.extra,
        )
        elapsed = (time.monotonic() - t0) * 1000
        choice = response.choices[0]
        return LLMResponse(
            content=choice.message.content,
            model=response.model,
            tokens_prompt=response.usage.prompt_tokens,
            tokens_completion=response.usage.completion_tokens,
            tokens_total=response.usage.total_tokens,
            latency_ms=int(elapsed),
            finish_reason=choice.finish_reason,
        )
```

**Provider selection** is determined by `agent.model` field. Supported models mapped in config:

```python
LLM_PROVIDER_MAP = {
    "gpt-4o": OpenAIProvider,
    "gpt-4o-mini": OpenAIProvider,
    "claude-opus-4": AnthropicProvider,    # future
    "claude-sonnet-4": AnthropicProvider,   # future
}
```

## 12. Security Model

### 12.1 Defense in Depth

```
Layer 1: Transport       — TLS 1.3, HSTS on API domain
Layer 2: Authentication  — JWT (short-lived) + refresh rotation
Layer 3: Authorization   — RBAC per workspace, role hierarchy
Layer 4: Data Isolation  — Workspace-scoped queries, no cross-workspace access
Layer 5: Input Validation — Pydantic models on every endpoint, webhook payload
Layer 6: Encryption      — WhatsApp tokens encrypted at rest, secrets in env
Layer 7: Rate Limiting   — Per-user, per-IP, per-workspace (LLM calls)
Layer 8: Observability   — Audit trail, guardrail log, structured logging
```

### 12.2 Webhook Security

```
1. Signature verification (X-Hub-Signature-256):
   - HMAC-SHA256(payload, WHATSAPP_APP_SECRET)
   - Constant-time comparison (hmac.compare_digest)
   - Reject with 401 if mismatch

2. Replay protection:
   - message_id dedupe in Redis (24h TTL)
   - DB UNIQUE constraint on meta_message_id as backup

3. Payload validation:
   - Validate structure against expected schema
   - Reject unexpected message types (log, don't crash)
```

### 12.3 JWT Security

```
- Secret key: minimum 256-bit random, stored in env only
- Algorithm: HS256 (symmetric, single-service JWT)
- Access token: 30-minute lifetime
- Refresh token: opaque (not JWT), stored hashed in DB
- Token revocation: Redis denylist (jti), DB-level (refresh_tokens.revoked_at)
- Logout: adds jti to Redis denylist with TTL = token expiry
- Password change: revoke all refresh tokens for user
- Role change: add jti of current access token to denylist (forces re-auth)
```

### 12.4 API Key / Secret Rotation

```
WhatsApp App Secret:
  1. Generate new secret in Meta dashboard
  2. Add to env as WHATSAPP_APP_SECRET_NEW
  3. Deploy — webhook verifier tries both old and new for 24h window
  4. Remove old secret

JWT Secret:
  1. Generate new 256-bit secret
  2. Add JWT_SECRET_KEY_NEW to env
  3. Deploy — token decoder tries new key first, falls back to old
  4. After max_token_age (30 min) all tokens are signed with new key
  5. Remove old secret

WhatsApp Access Token Encryption Key:
  1. Generate new key
  2. Deploy with WHATSAPP_TOKEN_ENCRYPTION_KEY_NEW
  3. Run background migration: decrypt with old, re-encrypt with new
  4. Remove old key
```

## 13. Scaling Strategy

### 13.1 Horizontal Scaling

```
Phase B–D (startup scale):
  ┌──────────┐   ┌──────────┐
  │  API x2  │   │ Worker x2 │
  └──────────┘   └──────────┘
       │               │
  ┌──────────────────────────┐
  │   Postgres (single)      │
  │   Redis (single)         │
  └──────────────────────────┘

Phase E+ (growth):
  ┌──────────────┐  ┌──────────────┐
  │  API xN      │  │ Worker xN    │
  │  (stateless) │  │ (stateless)  │
  └──────┬───────┘  └──────┬───────┘
         │                 │
  ┌──────┴─────────────────┴───────┐
  │  Postgres (primary + read      │
  │   replicas for analytics)      │
  │  Redis Cluster (sharded)       │
  └────────────────────────────────┘
```

### 13.2 Bottleneck Mitigation

| Bottleneck | Symptom | Fix |
|-----------|---------|-----|
| DB connections | Pool exhausted, timeouts | Increase pool_size, add PgBouncer |
| LLM latency | High p95 webhook→reply | Async pipeline (already), add LLM response cache for FAQ hits |
| Redis memory | Evictions, OOM | TTL tuning, cluster for larger key space |
| Meta rate limits | 429 from Meta API | Per-number send rate tracker, backpressure |
| Worker saturation | Queue depth growing | Add worker processes, prioritize inbound queue |
| Connection pooling | "too many clients" | PgBouncer transaction pooling for worker fleet |

### 13.3 Caching Strategy

```
Redis Cache Layers:

1. Auth cache:
   - user:{user_id} → serialized user (TTL: 5 min)
   - Invalidated on: password change, role change, account deletion

2. Workspace config cache:
   - workspace:{workspace_id}:agent → agent config (TTL: 5 min)
   - workspace:{workspace_id}:guardrails → guardrail list (TTL: 5 min)
   - Invalidated on: any config update

3. LLM response cache (Phase E):
   - llm_cache:{workspace_id}:{sha256(prompt+message)} → response (TTL: 1 hour)
   - For FAQ-style queries that get same answer repeatedly

4. Rate limit counters:
   - ratelimit:{user_id}:{window} → count (TTL: window duration)
```

## 14. Failure Handling

### 14.1 Failure Modes & Responses

| Failure | Detection | Response |
|---------|-----------|----------|
| Meta webhook timeout | Worker > 3s without ack | Meta retries (they expect < 20s), dedupe absorbs duplicates |
| LLM API timeout | 15s timeout on LLM call | Send fallback message, flag conversation for human review |
| LLM API error (5xx) | Exception from provider | Retry once with different model (fallback model per workspace) |
| Meta send failure (rate limit) | 429 from Meta API | Dramatiq retry with exponential backoff |
| Meta send failure (permanent) | 4xx from Meta API | Log, mark message failed, notify admins |
| DB connection lost | PoolTimeout, ConnectionError | Dramatiq retry, connection pool auto-reconnect |
| Redis unavailable | ConnectionError | Degrade: skip dedupe (DB unique constraint as safety net), skip caching |
| Malformed webhook payload | Parse error in handler | 200 to Meta, log raw payload for investigation |
| Workspace over token budget | Token counter hits cap | Block LLM calls, notify admins, auto-reply with "away" template |

### 14.2 Graceful Degradation

```
Full system:
  [Webhook] → [Redis dedupe] → [DB store] → [LLM] → [Guardrail] → [Meta send]

If Redis down:
  [Webhook] → [DB UNIQUE constraint dedupe] → [DB store] → [LLM] → [Guardrail] → [Meta send]
  (dedupe still works but hits DB instead of Redis)

If LLM down:
  [Webhook] → [Redis dedupe] → [DB store] → [fallback auto-reply template] → [Meta send]
  (notify admins, conversation flagged for manual handling)

If Meta down:
  [Webhook] → [Redis dedupe] → [DB store] → [LLM] → [Guardrail] → [reply queued, outbound worker retries]
  (messages not lost, delivered when Meta recovers)
```

## 15. Observability

### 15.1 Logging (structlog)

Every log line includes:

```json
{
  "timestamp": "2026-04-29T10:30:00.123Z",
  "level": "info",
  "event": "llm_call_complete",
  "request_id": "01JQ...",
  "workspace_id": "01JP...",
  "message_id": "01JR...",
  "model": "gpt-4o",
  "tokens_total": 342,
  "latency_ms": 1234,
  "logger": "app.workers.messages"
}
```

### 15.2 Metrics (Expose via `/health/metrics` or Prometheus endpoint)

| Metric | Type | Labels |
|--------|------|--------|
| `api_request_latency_ms` | Histogram | method, path, status_code |
| `webhook_ingest_latency_ms` | Histogram | status (success/failure) |
| `llm_call_latency_ms` | Histogram | model, provider |
| `llm_tokens_total` | Counter | model, type (prompt/completion) |
| `guardrail_actions_total` | Counter | action (block/flag/strip), rule_type |
| `message_delivery_total` | Counter | status (sent/failed/retry) |
| `conversations_active` | Gauge | workspace_id |
| `queue_depth` | Gauge | queue_name |
| `db_pool_available` | Gauge | — |

### 15.3 Tracing

Each request carries a `X-Request-ID` header (generated if missing). This ID is propagated through:
- structlog context
- Dramatiq task metadata
- Meta API outbound calls (as request logging)
- DB query comments: `/* request_id:01JQ... */`

### 15.4 Health Check Expansion

```python
# Phase E — richer health endpoint
GET /health → {
  "status": "ok" | "degraded" | "down",
  "checks": {
    "database": {"status": "ok", "latency_ms": 2},
    "redis": {"status": "ok", "latency_ms": 1},
    "openai": {"status": "ok", "latency_ms": 120},
    "meta_api": {"status": "ok", "latency_ms": 85}
  }
}
```

## 16. Environment & Deployment

### 16.1 Required Environment Variables

```
# App
APP_NAME=Zentrik API
APP_ENV=development|staging|production
DEBUG=true|false
API_V1_PREFIX=/api/v1
HOST=0.0.0.0
PORT=8000
LOG_LEVEL=DEBUG|INFO|WARNING|ERROR

# Database
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/zentrik

# Redis
REDIS_URL=redis://host:6379/0

# JWT
JWT_SECRET_KEY=<256-bit-random>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# Meta / WhatsApp
META_APP_ID=<from-meta-dashboard>
META_APP_SECRET=<from-meta-dashboard>
WHATSAPP_CONFIG_ID=<from-meta-dashboard>
WHATSAPP_WEBHOOK_VERIFY_TOKEN=<random-string>
WHATSAPP_TOKEN_ENCRYPTION_KEY=<256-bit-random>

# OpenAI
OPENAI_API_KEY=sk-...
OPENAI_ORG_ID=org-... (optional)

# Email (password reset, invites)
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
FROM_EMAIL=noreply@zentrik.ai

# CORS
ALLOWED_ORIGINS=["http://localhost:3000"]

# Future
STRIPE_SECRET_KEY=sk_...   # Phase F
STRIPE_WEBHOOK_SECRET=whsec_...  # Phase F
```

### 16.2 Containerization (Docker)

```dockerfile
# Phase E deliverable
# Dockerfile — multi-stage, slim
# docker-compose.yml — API + worker + Postgres + Redis for dev
```

## 17. Testing Architecture

### 17.1 Test Pyramid

```
        ┌─────┐
        │ E2E │  10% — Full webhook→reply flow (recorded Meta responses)
        ├─────┤
        │ INT │  30% — API endpoints with test DB, worker pipelines
        ├─────┤
        │UNIT │  60% — Services, guardrails, token logic, validators
        └─────┘
```

### 17.2 Test Infrastructure

```
Unit tests:
  - pytest + pytest-asyncio
  - No I/O — mocks for DB, Redis, external APIs
  - Target: < 100ms per test

Integration tests:
  - Real Postgres (test database, auto-created per session)
  - Real Redis (test database index 1)
  - Mock Meta API (httpx mock transport)
  - Mock LLM API (httpx mock transport)
  - Target: < 500ms per test

E2E tests:
  - Full app via httpx.AsyncClient (ASGI transport)
  - Recorded HTTP fixtures (VCR pattern) for Meta + OpenAI
  - Happy path: register → create workspace → connect WhatsApp →
    receive message → AI reply sent
  - Failure path: signature mismatch, duplicate message, guardrail block
```

### 17.3 Security Tests (Mandatory)

```
- Auth: login, refresh rotation, expired token, tampered token, revoked token
- RBAC: VIEWER cannot PATCH agent, EDITOR cannot DELETE workspace, etc.
- Isolation: workspace-A cannot see workspace-B conversations
- Webhook: invalid signature → 401, replay attack → dedupe, malformed → 200
- Guardrails: PII blocked, link stripped, regex matched
- Rate limiting: 429 after threshold
```

## 18. File Structure (Phase B Target)

```
zentrikAPI/
├── app/
│   ├── main.py
│   ├── bootstrap/
│   │   ├── app_factory.py
│   │   ├── exception_handlers.py
│   │   ├── lifespan.py
│   │   ├── middleware.py
│   │   └── routing.py
│   ├── shared/
│   │   ├── api/
│   │   │   ├── deps.py          # db_session_dep, get_current_user, require_role
│   │   │   ├── errors.py
│   │   │   └── responses.py
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   ├── session.py
│   │   │   ├── unit_of_work.py
│   │   │   └── mixins.py         # TimestampMixin, UUIDMixin
│   │   └── kernel/
│   │       ├── config.py
│   │       ├── constants.py
│   │       ├── enums.py
│   │       ├── exceptions.py
│   │       ├── logging.py
│   │       └── security.py       # create_access_token, hash_password, verify_password
│   ├── domains/
│   │   ├── auth/
│   │   │   ├── models.py         # User, RefreshToken
│   │   │   ├── schemas.py        # RegisterRequest, LoginRequest, TokenResponse
│   │   │   ├── repository.py
│   │   │   ├── service.py
│   │   │   └── router.py
│   │   └── workspaces/
│   │       ├── models.py         # Workspace, WorkspaceMember
│   │       ├── schemas.py
│   │       ├── repository.py
│   │       ├── service.py
│   │       └── router.py
│   ├── integrations/
│   │   ├── llm/
│   │   │   ├── base.py
│   │   │   └── openai_provider.py
│   │   ├── meta/
│   │   │   └── client.py         # WhatsApp Cloud API HTTP client
│   │   └── email/
│   │       └── client.py
│   └── workers/
│       ├── broker.py
│       └── messages.py
├── alembic/
│   ├── env.py
│   └── versions/
├── tests/
│   ├── unit/
│   ├── integration/
│   └── e2e/
├── docs/
│   ├── PRD.md
│   └── SYSTEM_DESIGN.md
├── pyproject.toml
├── alembic.ini
├── .env.example
└── Dockerfile
```
