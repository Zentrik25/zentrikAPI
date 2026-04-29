# Zentrik API — Product Requirements Document

## Problem Statement

Businesses using WhatsApp for customer communication face a scaling wall: a single agent can handle ~20 concurrent conversations before response time degrades. Hiring more agents is linear-cost; AI chatbots exist but are rigid (rule-based trees), can't handle edge cases, and lack safety guardrails. The result is either slow manual responses, frustrated customers, or unsafe AI replies.

Zentrik provides a **configurable AI agent layer** between WhatsApp and the business — it automates routine replies, enforces safety guardrails, stores business knowledge for context, and escalates to humans when needed. All managed through a single API surface.

## Target Users

| Segment | Use Case | Scale |
|---------|----------|-------|
| E-commerce (Shopify/Woo) | Order status, returns, product Q&A | 50–500 convos/day |
| Service businesses (clinics, salons, real estate) | Booking, hours, FAQs | 20–200 convos/day |
| Agencies managing client accounts | Multi-tenant workspace per client | 100–2000 convos/day |
| SaaS platforms embedding WhatsApp | White-label AI support | 500–5000+ convos/day |

## Product Goals

1. **Reliable message delivery** — zero dropped WhatsApp messages, idempotent webhook processing, retry with backoff
2. **Safe AI replies** — every AI-generated message passes through configurable guardrails before delivery
3. **Multi-tenant isolation** — workspaces are hard-walled; one client's data cannot leak into another
4. **Developer-first** — clean REST API, consistent error envelope, webhook signatures verified, OpenAPI docs
5. **Observable** — structured JSON logs, latency histograms per endpoint, message delivery tracing

## Non-Goals (MVP)

- Building a WhatsApp client or UI (we are backend + API only)
- Training or fine-tuning AI models (we orchestrate external LLM APIs)
- SMS, Telegram, or other channels (WhatsApp only for MVP)
- In-app billing/payments UI (stub the data model, charge externally)
- Real-time dashboards (offline analytics query layer comes later)
- Drag-and-drop agent builder (configuration is JSON/API-driven)
- End-user mobile app

## MVP Scope

### Must Have

- **Auth**: email/password registration + login, JWT access tokens, refresh token rotation
- **RBAC**: OWNER, ADMIN, EDITOR, VIEWER roles scoped to workspace
- **Workspaces**: CRUD, member management, role assignment
- **WhatsApp Channel**: Meta embedded signup flow (OAuth → WABA + phone number provisioning), webhook receiver with signature verification
- **AI Agent Config**: system prompt, temperature, model selection, reply length, tone, available tools/functions per workspace
- **Knowledge Base**: text snippets, FAQs, URLs — stored per workspace, injected into agent context
- **Message Pipeline**: receive webhook → dedupe → fetch contact history → assemble agent context → call LLM → apply guardrails → send reply via Meta API → store conversation
- **Guardrails**: regex blocklist, PII detection, competitor name filter, max reply length, allow-list for domains in links
- **Conversations**: contact-scoped thread storage, searchable by workspace, export as JSON/CSV
- **Human Handoff**: flag conversation → pause AI → notify assigned human → resume AI on resolution

### Won't Have (MVP)

- Usage-based billing or invoices
- Analytics dashboards
- Multi-language auto-detection
- Voice note transcription
- Custom plugin/function runtime
- WhatsApp template message management (use Meta dashboard for now)

## Future Scope

- **Billing & Plans**: tiered pricing (conversations/month, agent count, knowledge size), Stripe integration, usage metering, invoice generation
- **Analytics**: conversation volume, response time percentiles, handoff rate, CSAT, token consumption, cost per workspace
- **Multi-channel**: Telegram, Instagram DM, SMS via Twilio
- **Agent v2**: tool calling (fetch order from Shopify API, check calendar availability), multi-step reasoning, memory across sessions
- **Template Management**: create/edit/submit WhatsApp message templates via API
- **Broadcast**: send templated messages to contact segments
- **Sandbox environment**: per-workspace staging phone number for testing agent config
- **Audit logs**: full change history for compliance/enterprise
- **SSO / SAML**: enterprise auth

## User Flows

### Flow 1: Business Onboarding

```
1. POST /auth/register      → create account, get JWT
2. POST /workspaces          → create workspace "My Store"
3. POST /workspaces/{id}/members → invite team members
4. GET  /whatsapp/oauth-url  → get Meta embedded signup URL
5. User completes Meta OAuth → we receive WABA ID + phone number ID + access token
6. POST /agents              → configure AI agent for workspace
7. POST /knowledge           → add business FAQs, policies, product info
8. Webhook is now live       → incoming messages trigger AI pipeline
```

### Flow 2: Incoming Message → AI Reply

```
WhatsApp user sends message
  → Meta POSTs to our webhook /whatsapp/webhook
    → Verify X-Hub-Signature-256
    → Dedupe by message_id (Redis, 24h TTL)
    → Enqueue to message pipeline

Pipeline:
    → Fetch workspace config (agent, guardrails, knowledge)
    → Fetch last N messages from this contact (conversation history)
    → Build context: system prompt + knowledge + history + current message
    → Call LLM (model configured per workspace)
    → Guardrail check:
        - PII detected? → block, log, optionally notify human
        - Blocked phrase? → block, send fallback reply
        - Link not in allowlist? → strip link
    → Send reply via Meta Messages API
    → Store (contact_id, direction=inbound/outbound, content, timestamp, metadata)
    → Emit event: conversation.updated
```

### Flow 3: Human Handoff

```
1. AI receives message it can't handle (detected by guardrail or low-confidence)
2. System flags conversation as "pending_handoff"
3. AI sends: "Let me connect you with a human — someone will reply shortly."
4. System pauses AI for this conversation
5. Human assigned (manually or round-robin) via internal notification (webhook/email)
6. Human replies via internal tool (not Zentrik API scope — partner system)
7. When resolved: PUT /conversations/{id}/resume-ai → AI resumes
```

## Backend Responsibilities

The API is the central nervous system. It does NOT host a UI.

| Responsibility | Detail |
|---------------|--------|
| REST API | Auth, CRUD for all resources, consistent envelope |
| Webhook Receiver | Meta webhook ingestion, signature verification, dedupe, queuing |
| Message Pipeline | Orchestrate LLM call, guardrails, reply delivery |
| Auth & RBAC | JWT issuance/validation, role-permission enforcement per workspace |
| Data Persistence | All state in Postgres; Redis for caching, dedupe, rate limiting |
| Observability | Structured JSON logs (structlog), request IDs, per-endpoint latency |
| Admin | Protected admin routes for platform operators |

## Modules

### 1. Auth (`/auth`)

- `POST /auth/register` — email + password → account + JWT
- `POST /auth/login` — email + password → access_token + refresh_token
- `POST /auth/refresh` — refresh_token → new access_token + refresh_token
- `POST /auth/logout` — invalidate refresh token
- `POST /auth/forgot-password` — send reset email
- `POST /auth/reset-password` — token + new password

### 2. Workspaces (`/workspaces`)

- `POST /workspaces` — create
- `GET /workspaces` — list user's workspaces
- `GET /workspaces/{id}` — detail
- `PATCH /workspaces/{id}` — update name, slug, settings
- `DELETE /workspaces/{id}` — soft-delete
- `POST /workspaces/{id}/members` — invite user (email + role)
- `DELETE /workspaces/{id}/members/{user_id}` — remove member
- `PATCH /workspaces/{id}/members/{user_id}` — change role

### 3. WhatsApp Channel (`/whatsapp`)

- `GET /whatsapp/oauth-url` — get Meta embedded signup authorization URL (state param stored in Redis)
- `POST /whatsapp/callback` — OAuth callback, exchange code for token, store WABA + phone number
- `GET /whatsapp/channels` — list connected WhatsApp numbers for workspace
- `DELETE /whatsapp/channels/{id}` — disconnect number
- `POST /whatsapp/webhook` — **Meta webhook receiver** (public, no auth — signature verified)
- `GET /whatsapp/webhook` — Meta webhook verification challenge (`hub.mode` + `hub.verify_token`)

### 4. AI Agent Config (`/agents`)

- `POST /agents` — create agent config (system prompt, model, temperature, max_tokens, reply_tone)
- `GET /agents` — list agents for workspace
- `GET /agents/{id}` — detail
- `PATCH /agents/{id}` — update
- `DELETE /agents/{id}` — delete
- `POST /agents/{id}/test` — send test message, get AI reply (dry-run, no WhatsApp delivery)

### 5. Knowledge Base (`/knowledge`)

- `POST /knowledge` — add text entry or URL (URL content fetched + stored)
- `GET /knowledge` — list entries (paginated, searchable)
- `PATCH /knowledge/{id}` — update
- `DELETE /knowledge/{id}` — delete
- `POST /knowledge/reindex` — regenerate embeddings for semantic search (if using vector)

### 6. Conversations (`/conversations`)

- `GET /conversations` — list conversations (filter by status, contact, date range)
- `GET /conversations/{id}` — detail with message thread
- `GET /conversations/{id}/messages` — paginated messages
- `PATCH /conversations/{id}` — update status (open, pending_handoff, resolved, closed)
- `POST /conversations/{id}/handoff` — flag for human, pause AI
- `POST /conversations/{id}/resume` — resume AI
- `GET /conversations/export` — export as JSON/CSV (date range filter)

### 7. Guardrails (`/guardrails`)

- `POST /guardrails` — create rule (type: regex_block, pii_block, link_allowlist, max_length, competitor_block)
- `GET /guardrails` — list rules for workspace
- `PATCH /guardrails/{id}` — update
- `DELETE /guardrails/{id}` — delete
- `GET /guardrails/log` — view blocked/flagged message log

### 8. Contacts (`/contacts`)

- `GET /contacts` — list contacts (WhatsApp name + number), filter/search
- `GET /contacts/{id}` — detail with recent conversations
- `PATCH /contacts/{id}` — update name, notes, tags
- `POST /contacts/{id}/block` — block contact (AI won't reply)
- `POST /contacts/{id}/unblock`

### 9. Usage (`/usage`) — read-only in MVP, writes come from pipeline events

- `GET /usage/summary` — messages in/out, tokens consumed, active conversations (this month)
- `GET /usage/timeline` — daily breakdown for date range

### 10. Admin (`/admin`) — platform operators only

- `GET /admin/workspaces` — list all workspaces
- `GET /admin/users` — list all users
- `PATCH /admin/workspaces/{id}/suspend` — suspend workspace
- `GET /admin/metrics` — global: total workspaces, users, messages/day, error rates

## Data Model (Core Tables)

```
users
  id, email, password_hash, full_name, created_at, updated_at

workspaces
  id, name, slug, created_by, settings (JSONB), deleted_at, created_at, updated_at

workspace_members
  workspace_id, user_id, role (ENUM: OWNER, ADMIN, EDITOR, VIEWER)

whatsapp_channels
  id, workspace_id, waba_id, phone_number_id, phone_number, access_token (encrypted),
  webhook_verify_token, meta_app_id, created_at, updated_at

agents
  id, workspace_id, name, system_prompt, model, temperature, max_tokens,
  reply_tone, is_active, created_at, updated_at

knowledge_entries
  id, workspace_id, type (TEXT, URL), title, content, embedding (vector, future),
  created_at, updated_at

contacts
  id, workspace_id, whatsapp_name, whatsapp_number, is_blocked, notes, tags (JSONB),
  created_at, updated_at

conversations
  id, workspace_id, contact_id, status (OPEN, PENDING_HANDOFF, RESOLVED, CLOSED),
  assigned_to (user_id, nullable), created_at, updated_at

messages
  id, conversation_id, direction (INBOUND, OUTBOUND), content, content_type (TEXT, IMAGE, etc.),
  meta_message_id, llm_model (nullable), tokens_used (nullable), metadata (JSONB),
  created_at

guardrails
  id, workspace_id, type, pattern_or_config (JSONB), action (BLOCK, FLAG, STRIP),
  is_active, created_at, updated_at

guardrail_log
  id, guardrail_id, message_id, action_taken, matched_content, created_at

usage_events
  id, workspace_id, event_type (MESSAGE_IN, MESSAGE_OUT, LLM_CALL),
  quantity, metadata (JSONB), created_at

refresh_tokens
  id, user_id, token_hash, expires_at, revoked_at, created_at
```

## API Design Rules

- **Envelope**: Every response uses `{"success": bool, "message": str, "data": T | null}`. Collections add `{"meta": {"total": int, "page": int, "page_size": int}}`.
- **Errors**: `{"success": false, "message": "...", "error_code": "..."}`. Non-200 status codes signal error category (401, 403, 404, 409, 422, 429, 500).
- **Versioning**: URL prefix `/api/v1/`. Future breaking changes get `/api/v2/`.
- **Pagination**: cursor-based for message lists, offset-based for CRUD lists. Default page_size=20, max 100.
- **Auth**: Bearer token in `Authorization` header. All routes except `/auth/*`, `/whatsapp/webhook`, and `/health` require auth.
- **Idempotency**: WhatsApp webhook dedupes on Meta message ID. Mutations accept optional `Idempotency-Key` header.
- **Rate Limiting**: Per-user (100 req/min), per-IP on webhook, per-workspace on LLM calls (prevents runaway spend).

## Success Criteria

| Metric | Target |
|--------|--------|
| API uptime | 99.9% (excludes planned maintenance) |
| Webhook response time | < 200ms (ack immediately, process async) |
| Message pipeline latency (p95) | < 3 seconds from webhook receive to reply sent |
| Message delivery rate | > 99.5% (replies successfully sent / attempted) |
| Guardrail block rate | 100% of PII-containing replies blocked |
| Data isolation | Zero cross-workspace data leaks in audit |
| Test coverage | ≥ 80% line coverage, 100% on auth and guardrails |
| API p95 latency (CRUD) | < 150ms for non-LLM endpoints |

## Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Meta API breaking changes | WhatsApp pipeline down | Abstract Meta SDK behind interface, integration tests on webhook, monitor Meta changelog |
| LLM hallucinations in replies | Bad customer experience, liability | Guardrails layer is mandatory, no reply sent without passing checks, human handoff fallback |
| WhatsApp rate limits | Messages throttled | Track per-number send rate, backpressure queue, alert on approaching limits |
| Token cost overruns | Financial loss | Per-workspace token caps, daily spend limits, usage events tracked per LLM call |
| Webhook signature secret leak | Spoofed inbound messages | Secrets encrypted at rest, rotation procedure, signature verification is first webhook step |
| PII in AI context | Privacy compliance risk | PII guardrail strips before context assembly, no message content in logs, retention policy |
| Multi-tenant data leak | Catastrophic trust loss | Workspace ID in every query WHERE clause, RLS-like query filtering at repository layer, audit tests |

## Phased Roadmap

### Phase A — Bootstrap (COMPLETE)
- FastAPI app factory, settings, structured logging
- Async DB session, Alembic, Base model
- Health endpoint, CORS, exception handlers
- Clean architecture skeleton

### Phase B — Auth & Workspaces (NEXT)
- User model + migration
- Register, login, refresh, logout
- RBAC roles
- Workspace CRUD + membership
- Auth dependency injection (`get_current_user`, `require_role`)
- Tests: auth flow, RBAC enforcement, workspace isolation

### Phase C — WhatsApp Channel & Conversations
- Meta embedded signup OAuth flow
- Webhook receiver with signature verification + dedupe
- Contact model + CRUD
- Conversation + message models
- Manual reply endpoint (human sends message via API)
- Tests: webhook signature validation, dedupe, OAuth flow mock

### Phase D — AI Agent & Guardrails
- Agent config CRUD
- Knowledge base CRUD
- LLM provider abstraction (OpenAI first, others later)
- Message pipeline orchestration
- Guardrail engine (regex, PII, link allowlist)
- Human handoff flow
- Tests: pipeline integration, guardrail coverage, LLM mock

### Phase E — Usage, Admin & Polish
- Usage event tracking
- Admin routes + metrics
- Rate limiting
- Idempotency headers
- Export endpoints
- API versioning strategy doc

### Phase F — Billing & Analytics (Future)
- Plan/stripe integration
- Usage metering
- Analytics query layer
- Multi-channel support
