# Onboarding Module

Meta embedded signup state machine. Handles the OAuth flow where businesses connect their WhatsApp Business Account to Zentrik.

## Boundaries

- Owns: `onboarding_sessions` table, onboarding state machine
- Does NOT own: WhatsApp config storage (→ channels/whatsapp), Meta API calls (→ shared/clients)
- Depends on: tenants module, shared/clients/meta.py

## Files to Inspect First

1. `app/modules/onboarding/api/router.py` — REST endpoints (start, callback, status, oauth-url)
2. `app/modules/onboarding/domain/state_machine.py` — state transitions
3. `app/modules/onboarding/domain/entities.py` — OnboardingSession dataclass + states
4. `app/modules/onboarding/infrastructure/models.py` — OnboardingSession ORM
5. `app/modules/onboarding/application/commands/complete_onboarding.py` — callback orchestration
6. `app/shared/clients/meta.py` — Meta API client

## Local Rules

- States: DRAFT → STARTED → META_CONNECTED → NUMBER_LINKED → WEBHOOK_SUBSCRIBED → COMPLETED (terminal) or FAILED (terminal)
- Onboarding is per-tenant, one active session at a time.
- OAuth state param must be validated to prevent CSRF.
- Store Meta tokens encrypted.

## DI Wiring

- `get_meta_gateway` dependency resolves to `HttpMetaGateway` when `META_APP_ID`, `META_APP_SECRET`, and `WHATSAPP_CONFIG_ID` are configured
- Falls back to `StubMetaGateway` otherwise (all calls raise `MetaIntegrationError`)
- Tests override with `FakeMetaGateway` via `app.dependency_overrides`

## Test Commands

```bash
pytest app/modules/onboarding/tests/ -v
pytest --cov=app/modules/onboarding --cov-report=term
```

## Do Not Touch

- WhatsApp message handling — channels module
- Meta API client implementation — shared/clients (the low-level HTTP calls)
- Tenant creation — tenants module
