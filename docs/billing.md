# Billing

> Stripe billing integration details. Not auto-loaded. Read on demand.

## Integration Pattern

Stripe Checkout for subscription creation, Customer Portal for management, Webhooks for state sync, and API for usage reporting.

## Plan Definitions

```python
PLANS = {
    "free": {
        "stripe_price_id": None,
        "messages_per_month": 100,
        "knowledge_entries": 10,
        "agents": 1,
        "whatsapp_numbers": 1,
    },
    "starter": {
        "stripe_price_id": "price_xxx",
        "messages_per_month": 1000,
        "knowledge_entries": 100,
        "agents": 2,
        "whatsapp_numbers": 1,
    },
    "pro": {
        "stripe_price_id": "price_yyy",
        "messages_per_month": 10000,
        "knowledge_entries": 500,
        "agents": 5,
        "whatsapp_numbers": 3,
    },
    "business": {
        "stripe_price_id": "price_zzz",
        "messages_per_month": 50000,
        "knowledge_entries": None,  # unlimited
        "agents": 10,
        "whatsapp_numbers": 10,
    },
}
```

## Checkout Flow

1. Client: `POST /billing/checkout {plan: "starter"}`
2. Server: Create Stripe Checkout Session
3. Redirect to Stripe Checkout
4. User completes payment
5. Stripe redirects to success URL
6. Webhook: `checkout.session.completed` → activate subscription

## Webhook Handling (`POST /billing/webhook`)

Events processed:
- `checkout.session.completed` → Activate tenant subscription
- `customer.subscription.updated` → Sync plan/status to DB
- `customer.subscription.deleted` → Set status=inactive
- `invoice.paid` → Record successful payment
- `invoice.payment_failed` → Notify tenant, set status=past_due
- `customer.subscription.trial_will_end` → Notify tenant

## Usage Metering

Per billing period (calendar month):
- `messages_in`: count of inbound WhatsApp messages
- `messages_out`: count of AI-generated replies
- `knowledge_entries`: count of knowledge base entries
- `agents_count`: count of configured agents

Usage reported to Stripe via `stripe.SubscriptionItem.create_usage_record()` if metered billing.

## Plan Limit Enforcement

Check in `app/modules/billing/domain/services.py`:
```python
async def check_limits(tenant_id: UUID, resource: str) -> bool:
    usage = await get_current_usage(tenant_id)
    plan = await get_plan(tenant_id)
    limit = PLANS[plan]["limits"].get(resource)
    if limit is None:  # unlimited
        return True
    return usage[resource] < limit
```

## Overages

- Soft cap: 10% over limit triggers warning
- Hard cap: 20% over limit blocks further usage
- Notify tenant at 80%, 90%, 100% of limits

## Customer Portal

- `POST /billing/portal` → Stripe Customer Portal session
- Allows self-service: upgrade/downgrade, update payment method, view invoices

## Testing

- `STRIPE_MODE=test` uses Stripe test keys
- Test card: `4242 4242 4242 4242`
- Test webhooks: `stripe listen --forward-to localhost:8000/billing/webhook`
