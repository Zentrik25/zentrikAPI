# Tenants Module

Workspace/tenant management: create workspace, manage memberships, tenant-scoped settings.

## Boundaries

- Owns: `tenants` table, `tenant_members` table, `tenant_roles` table
- Does NOT own: user accounts (→ iam), WhatsApp config (→ channels/whatsapp)
- Depends on: IAM for user lookups, `shared/db` for session/unit_of_work

## Files to Inspect First

1. `app/modules/tenants/api/router.py`
2. `app/modules/tenants/api/schemas.py`
3. `app/modules/tenants/domain/models.py` — Tenant, TenantMember ORM
4. `app/modules/tenants/domain/services.py` — membership logic
5. `app/modules/tenants/infrastructure/repository.py`

## Local Rules

- Every query MUST filter by `tenant_id`. No cross-tenant data leaks.
- Membership roles: OWNER, ADMIN, MEMBER.
- Workspace slug is unique and URL-safe.
- On workspace creation, creator auto-assigned as OWNER.

## Test Commands

```bash
pytest app/modules/tenants/tests/ -v
pytest --cov=app/modules/tenants --cov-report=term
```

## Do Not Touch

- IAM user creation — that's the IAM module's responsibility
- WhatsApp webhook handling — channels module
