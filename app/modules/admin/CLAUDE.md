# Admin Module

Platform admin control layer for Zentrik internal operators.

## Boundaries

- Owns: `admin_actions` table, `system_flags` table, admin domain policies
- Manages: platform admin columns on `users`, suspension columns on `tenants`
- Does NOT own: user registration (→ iam), workspace creation (→ tenants)
- Depends on: iam module, tenants module, shared/kernel

## Roles

- **Platform Admin** (`is_platform_admin=True`): can view users/workspaces/metrics, ban/unban users, suspend/activate workspaces, manage system flags
- **Super Admin** (`is_super_admin=True`): all platform admin privileges + promote/demote platform admins, manage `maintenance_mode` and `registration_enabled` flags

## Files to Inspect First

1. `app/modules/admin/api/router.py`
2. `app/modules/admin/domain/policies.py`
3. `app/modules/admin/infrastructure/repository.py`
4. `app/modules/admin/infrastructure/models.py`
5. `app/shared/api/deps.py` — `require_platform_admin`, `require_super_admin`

## Local Rules

- Platform admin can view all users/workspaces/usage/metrics
- Platform admin can ban/unban normal users (not themselves)
- Platform admin can suspend/activate workspaces
- Only super admin can promote/demote platform admins
- Platform admin cannot ban a super admin unless requester is super admin
- All destructive actions logged to `admin_actions` table

## Auth Dependencies

| Dependency | Returns | Use When |
|---|---|---|
| `require_platform_admin` | None | Any admin endpoint |
| `require_super_admin` | `bool` (True) | Super-admin-only endpoints |

## Test Commands

```bash
pytest app/modules/admin/tests/ -v
pytest --cov=app/modules/admin --cov-report=term
```

## Do Not Touch

- IAM registration/login — iam module
- Workspace creation — tenants module
- WhatsApp/messaging — channels module
