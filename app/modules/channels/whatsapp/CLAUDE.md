# WhatsApp Channel Module

WhatsApp Cloud API integration: webhook verification, incoming message processing, message sending, media handling, templates.

## Boundaries

- Owns: `whatsapp_configs` table, `whatsapp_messages` table, webhook processing
- Does NOT own: AI reply generation (→ agents), conversation routing (→ inbox), customer profiles (→ customers)
- Depends on: shared/clients/meta.py, shared/tasks for async sends

## Files to Inspect First

1. `app/modules/channels/whatsapp/api/router.py` — webhook endpoint
2. `app/modules/channels/whatsapp/api/webhook.py` — webhook verification + processing
3. `app/modules/channels/whatsapp/domain/models.py` — WhatsAppConfig, Message ORM
4. `app/modules/channels/whatsapp/application/message_service.py` — send/receive logic
5. `app/modules/channels/whatsapp/application/webhook_service.py` — webhook dispatch
6. `app/shared/clients/meta.py` — Meta Cloud API HTTP client

## Local Rules

- Verify webhook signature on every inbound request (Meta's x-hub-signature-256).
- Webhook challenge must respond with hub.challenge on GET.
- Outbound messages use Meta's messages API. Always check phone_number_id.
- Queue media downloads via Celery, don't block webhook response.
- Webhook must respond 200 quickly — heavy processing goes to background tasks.

## Test Commands

```bash
pytest app/modules/channels/whatsapp/tests/ -v
pytest --cov=app/modules/channels/whatsapp --cov-report=term
```

## Do Not Touch

- AI reply generation — agents module
- Conversation assignment — inbox module
- Meta OAuth/onboarding flow — onboarding module
