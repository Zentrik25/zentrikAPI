# Audit Module

Audit logging for compliance: track who did what, when, on which tenant. Immutable event log.

## Boundaries

- Owns: `audit_logs` table
- Does NOT own: the actions being audited (other modules emit events)
- Depends on: shared/db for session, shared/kernel for event types

## Files to Inspect First

1. `app/modules/audit/api/router.py` — audit log query endpoints
2. `app/modules/audit/api/schemas.py`
3. `app/modules/audit/domain/models.py` — AuditLog ORM
4. `app/modules/audit/domain/services.py` — event recording
5. `app/modules/audit/application/event_listener.py` — consume events from other modules
6. `app/modules/audit/infrastructure/repository.py`

## Local Rules

- Audit logs are append-only. Never update or delete.
- Events: USER_REGISTERED, USER_LOGIN, TENANT_CREATED, MEMBER_ADDED, MEMBER_REMOVED, AGENT_UPDATED, WHATSAPP_CONNECTED, BILLING_UPDATED, etc.
- Store: actor_id, tenant_id, event_type, resource_type, resource_id, old_value (jsonb), new_value (jsonb), ip_address, user_agent.
- Retention: 90 days hot, archive to cold storage after.
- Admin-only access to audit logs.

## Test Commands

```bash
pytest app/modules/audit/tests/ -v
pytest --cov=app/modules/audit --cov-report=term
```

## Do Not Touch

- The actual business logic being audited — just record events
- User/tenant CRUD — IAM/tenants modules
