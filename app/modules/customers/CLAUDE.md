# Customers Module

Customer/contact profiles: WhatsApp contacts, conversation history, customer attributes, merge duplicate contacts.

## Boundaries

- Owns: `customers` table, `customer_attributes` table
- Does NOT own: message storage (→ channels/whatsapp), conversation assignment (→ inbox)
- Depends on: tenants module, channels/whatsapp for message lookups

## Files to Inspect First

1. `app/modules/customers/api/router.py`
2. `app/modules/customers/api/schemas.py`
3. `app/modules/customers/domain/models.py` — Customer ORM
4. `app/modules/customers/application/profile_service.py` — merge, enrich
5. `app/modules/customers/infrastructure/repository.py`

## Local Rules

- Customer keyed by `tenant_id + whatsapp_phone_number`.
- Auto-create customer on first inbound message if not exists.
- Support custom attributes (key-value, tenant-defined).
- GDPR: support contact deletion (right to erasure).

## Test Commands

```bash
pytest app/modules/customers/tests/ -v
pytest --cov=app/modules/customers --cov-report=term
```

## Do Not Touch

- WhatsApp message processing — channels module
- Conversation routing — inbox module
- Account/user management — IAM module
