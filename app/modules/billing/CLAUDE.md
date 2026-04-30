# Billing Module

Stripe-based subscription billing, usage metering, invoice management, plan limits.

## Boundaries

- Owns: `subscriptions` table, `usage_records` table, `plan_limits` table
- Does NOT own: Stripe HTTP calls (→ shared/clients), actual message counting (→ analytics)
- Depends on: tenants module, shared/clients/stripe.py

## Files to Inspect First

1. `app/modules/billing/api/router.py` — billing endpoints, Stripe webhooks
2. `app/modules/billing/api/schemas.py`
3. `app/modules/billing/domain/models.py` — Subscription, UsageRecord ORM
4. `app/modules/billing/domain/services.py` — plan enforcement, metering
5. `app/modules/billing/application/webhook_service.py` — Stripe event processing
6. `app/shared/clients/stripe.py` — Stripe SDK wrapper

## Local Rules

- Stripe is source of truth for subscription state.
- Sync Stripe state to local DB via webhooks (not polling).
- Usage metering: count messages, AI replies, knowledge entries per billing period.
- Enforce plan limits (message cap, knowledge cap, agent cap) at API boundary.
- Never log full Stripe tokens or card details.

## Test Commands

```bash
pytest app/modules/billing/tests/ -v
pytest --cov=app/modules/billing --cov-report=term
```

## Do Not Touch

- Stripe HTTP client internals — shared/clients
- Message/usage counting queries — analytics module
- Tenant management — tenants module
