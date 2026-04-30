# Billing Conventions

## Stripe Integration

- Client wrapper in `app/shared/clients/stripe.py`
- Webhook endpoint: `POST /billing/stripe/webhook`
- Stripe is source of truth for subscriptions

## Plans

Tiers (example):
| Plan | Price | Messages/mo | Knowledge entries | Agents |
|------|-------|------------|-------------------|--------|
| Free | $0 | 100 | 10 | 1 |
| Starter | $29 | 1,000 | 100 | 2 |
| Pro | $99 | 10,000 | 500 | 5 |
| Business | $299 | 50,000 | Unlimited | 10 |

## Usage Metering

- Count per billing period (monthly):
  - Inbound messages
  - Outbound AI replies
  - Knowledge entries
  - Active agents
- Usage stored in `usage_records` table
- Reset counters at period boundary

## Plan Enforcement

- Check limits before each AI reply generation
- If over limit: reject with `usage_limit_reached` error
- Grace period: allow 10% overage before hard block
- Send notification when approaching limit (80%, 90%, 100%)

## Webhook Events to Handle

- `customer.subscription.created` → activate tenant
- `customer.subscription.updated` → update plan
- `customer.subscription.deleted` → downgrade to free
- `invoice.payment_succeeded` → record payment
- `invoice.payment_failed` → notify tenant, retry

## Rules

- Never handle billing state changes outside the billing module
- Billing module reads tenant data, never writes it
- All Stripe calls go through `shared/clients/stripe.py`
- Test mode (STRIPE_MODE=test) vs live (STRIPE_MODE=live) via config
