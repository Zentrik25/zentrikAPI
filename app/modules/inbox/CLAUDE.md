# Inbox Module

Canonical, channel-agnostic conversation and message store. The inbox renders
a single timeline across channels (today: WhatsApp), tracks conversation
lifecycle (open / bot_active / needs_human / closed), and surfaces the
read endpoints and mutations the operator UI needs.

## Boundaries

- Owns: `conversations` table, `inbox_messages` table
- Will own (future): `conversation_assignments`, `handoff_queue`, `internal_notes`
- Does NOT own: channel-specific raw payloads (kept on `whatsapp_messages`
  for idempotency on the wamid level), customer profiles (→ customers),
  AI reply generation (→ agents)
- Depends on: tenants module (workspace ownership lookup), iam (users),
  channel modules to call `record_inbound` / `record_outbound`

## Files to Inspect First

1. `app/modules/inbox/api/router.py` — REST endpoints under `/api/v1/inbox`
2. `app/modules/inbox/api/schemas.py` — Pydantic request/response models
3. `app/modules/inbox/domain/entities.py` — Conversation, Message, statuses
4. `app/modules/inbox/domain/repository.py` — repository protocols
5. `app/modules/inbox/application/services/inbox_app_service.py` — composition root
6. `app/modules/inbox/application/commands/record_message.py` — write path
7. `app/modules/inbox/infrastructure/models.py` — ORM models
8. `app/modules/inbox/infrastructure/repository.py` — SQL repositories

## Local Rules

- Conversations are keyed by `(tenant_id, channel, customer_phone)`. The
  unique constraint plus a re-fetch on `IntegrityError` makes
  `get_or_create` safe under concurrent inbound webhooks.
- Messages are idempotent on `(tenant_id, channel, channel_message_id)`.
  Outbound rows queued before the gateway returns have a NULL
  `channel_message_id` and always insert.
- `record_inbound` / `record_outbound` must update
  `last_message_at` + `last_message_preview` + `last_message_direction`
  on the parent conversation in the same unit of work.
- Status transitions: open → bot_active → needs_human → closed (or any
  jump). The service exposes `update_status` but does not encode
  workflow rules — those belong in agents/handoff services.
- `bot_paused` is a soft kill-switch consulted by the agents module
  before generating an auto-reply. Toggling it is a tenant operation.
- Every endpoint enforces workspace ownership via the workspace lookup;
  cross-tenant reads return 403.

## Test Commands

```bash
pytest app/modules/inbox/tests/ -v
pytest --cov=app/modules/inbox --cov-report=term
```

## Do Not Touch

- WhatsApp webhook signature verification — channels module
- AI reply generation or guardrails — agents module
- Workspace creation / role definitions — tenants module
