# Admin API — Endpoint Test Results

**Generated:** 2026-04-30 15:53 UTC

**Test IDs:** admin=86e15565-8212-4c10-bc62-a68cd2174275, user=8dcc280a-4021-44e2-96d3-33966d00f283, banned=3389ca8f-4616-4541-b104-156d8e2e493b, platform=7e42ca1a-b425-4370-8969-9030a8b0bdc2, workspace=e08f863c-eb12-4b4e-bc52-58268780a2b5

---

## 1. GET /admin/users — List Users

### ✓ GET /admin/users  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Users retrieved",
  "data": {
    "users": [
      {
        "id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "email": "superadmin@zentrik.ai",
        "full_name": "Super Admin",
        "is_active": true,
        "is_platform_admin": true,
        "is_super_admin": true,
        "is_banned": false,
        "banned_at": null,
        "banned_reason": null,
        "email_verified": true,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      },
      {
        "id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "email": "user@example.com",
        "full_name": "John Doe",
        "is_active": true,
        "is_platform_admin": false,
        "is_super_admin": false,
        "is_banned": false,
        "banned_at": null,
        "banned_reason": null,
        "email_verified": true,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      },
      {
        "id": "3389ca8f-4616-4541-b104-156d8e2e493b",
        "email": "banned@example.com",
        "full_name": "Banned User",
        "is_active": true,
        "is_platform_admin": false,
        "is_super_admin": false,
        "is_banned": true,
        "banned_at": "2026-04-30T15:53:42.746195",
        "banned_reason": "Previous abuse",
        "email_verified": true,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      },
      {
        "id": "7e42ca1a-b425-4370-8969-9030a8b0bdc2",
        "email": "platform@zentrik.ai",
        "full_name": "Platform Admin",
        "is_active": true,
        "is_platform_admin": true,
        "is_super_admin": false,
        "is_banned": false,
        "banned_at": null,
        "banned_reason": null,
        "email_verified": true,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      }
    ],
    "total": 4,
    "page": 1,
    "page_size": 20
  }
}
```

### ✓ GET /admin/users?search=admin  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Users retrieved",
  "data": {
    "users": [
      {
        "id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "email": "superadmin@zentrik.ai",
        "full_name": "Super Admin",
        "is_active": true,
        "is_platform_admin": true,
        "is_super_admin": true,
        "is_banned": false,
        "banned_at": null,
        "banned_reason": null,
        "email_verified": true,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      },
      {
        "id": "7e42ca1a-b425-4370-8969-9030a8b0bdc2",
        "email": "platform@zentrik.ai",
        "full_name": "Platform Admin",
        "is_active": true,
        "is_platform_admin": true,
        "is_super_admin": false,
        "is_banned": false,
        "banned_at": null,
        "banned_reason": null,
        "email_verified": true,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      }
    ],
    "total": 2,
    "page": 1,
    "page_size": 20
  }
}
```

### ✓ GET /admin/users?is_banned=true  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Users retrieved",
  "data": {
    "users": [
      {
        "id": "3389ca8f-4616-4541-b104-156d8e2e493b",
        "email": "banned@example.com",
        "full_name": "Banned User",
        "is_active": true,
        "is_platform_admin": false,
        "is_super_admin": false,
        "is_banned": true,
        "banned_at": "2026-04-30T15:53:42.746195",
        "banned_reason": "Previous abuse",
        "email_verified": true,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

### ✓ GET /admin/users?is_platform_admin=true  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Users retrieved",
  "data": {
    "users": [
      {
        "id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "email": "superadmin@zentrik.ai",
        "full_name": "Super Admin",
        "is_active": true,
        "is_platform_admin": true,
        "is_super_admin": true,
        "is_banned": false,
        "banned_at": null,
        "banned_reason": null,
        "email_verified": true,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      },
      {
        "id": "7e42ca1a-b425-4370-8969-9030a8b0bdc2",
        "email": "platform@zentrik.ai",
        "full_name": "Platform Admin",
        "is_active": true,
        "is_platform_admin": true,
        "is_super_admin": false,
        "is_banned": false,
        "banned_at": null,
        "banned_reason": null,
        "email_verified": true,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      }
    ],
    "total": 2,
    "page": 1,
    "page_size": 20
  }
}
```

**Auth checks:**
### ✓ GET /admin/users  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Platform admin privileges required",
  "error_code": "forbidden"
}
```

### ✓ GET /admin/users  →  `401` (expected `401`)

```json
{
  "success": false,
  "message": "Missing authorization header",
  "error_code": "unauthorized"
}
```

## 2. GET /admin/users/{id} — User Detail

### ✗ GET /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283  →  `422` (expected `200`)

```json
{
  "success": false,
  "message": "Request validation failed",
  "error_code": "validation_error",
  "details": [
    {
      "type": "model_type",
      "loc": [],
      "msg": "Input should be a valid dictionary or instance of WorkspaceSummary",
      "input": {
        "id": "e08f863c-eb12-4b4e-bc52-58268780a2b5",
        "name": "Acme Corp",
        "slug": "acme-corp",
        "status": "active",
        "owner_user_id": "8dcc280a-4021-44e2-96d3-33966d00f283"
      },
      "ctx": {
        "class_name": "WorkspaceSummary"
      },
      "url": "https://errors.pydantic.dev/2.12/v/model_type"
    }
  ]
}
```

### ✓ GET /admin/users/90addc80-e0e7-479c-800c-a9c36f62b917  →  `404` (expected `404`)

```json
{
  "success": false,
  "message": "User not found",
  "error_code": "not_found"
}
```

**Auth check:**
### ✓ GET /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Platform admin privileges required",
  "error_code": "forbidden"
}
```

## 3. PATCH /admin/users/{id}/ban — Ban User

### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/ban  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "User banned",
  "data": {
    "user": {
      "id": "8dcc280a-4021-44e2-96d3-33966d00f283",
      "email": "user@example.com",
      "full_name": "John Doe",
      "is_active": true,
      "is_platform_admin": false,
      "is_super_admin": false,
      "is_banned": true,
      "banned_at": null,
      "banned_reason": "Violating terms of service",
      "email_verified": true,
      "created_at": "2026-04-30T15:53:42.746195",
      "updated_at": "2026-04-30T15:53:44.515805"
    }
  }
}
```

**Edge cases:**
### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/ban  →  `422` (expected `422`)

```json
{
  "success": false,
  "message": "User is already banned",
  "error_code": "validation_error"
}
```

### ✓ PATCH /admin/users/86e15565-8212-4c10-bc62-a68cd2174275/ban  →  `422` (expected `422`)

```json
{
  "success": false,
  "message": "Cannot ban yourself",
  "error_code": "validation_error"
}
```

### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/ban  →  `422` (expected `422`)

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": [
        "body",
        "reason"
      ],
      "msg": "Field required",
      "input": {}
    }
  ]
}
```

**Auth check:**
### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/ban  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Super admin privileges required",
  "error_code": "forbidden"
}
```

## 4. PATCH /admin/users/{id}/unban — Unban User

### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/unban  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "User unbanned",
  "data": {
    "user": {
      "id": "8dcc280a-4021-44e2-96d3-33966d00f283",
      "email": "user@example.com",
      "full_name": "John Doe",
      "is_active": true,
      "is_platform_admin": false,
      "is_super_admin": false,
      "is_banned": false,
      "banned_at": null,
      "banned_reason": null,
      "email_verified": true,
      "created_at": "2026-04-30T15:53:42.746195",
      "updated_at": "2026-04-30T15:53:44.610791"
    }
  }
}
```

### ✓ PATCH /admin/users/7e42ca1a-b425-4370-8969-9030a8b0bdc2/unban  →  `422` (expected `422`)

```json
{
  "success": false,
  "message": "User is not currently banned",
  "error_code": "validation_error"
}
```

**Auth check:**
### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/unban  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Platform admin privileges required",
  "error_code": "forbidden"
}
```

## 5. PATCH /admin/users/{id}/promote-platform-admin — Promote

### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/promote-platform-admin  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "User promoted to platform admin",
  "data": {
    "user": {
      "id": "8dcc280a-4021-44e2-96d3-33966d00f283",
      "email": "user@example.com",
      "full_name": "John Doe",
      "is_active": true,
      "is_platform_admin": true,
      "is_super_admin": false,
      "is_banned": false,
      "banned_at": null,
      "banned_reason": null,
      "email_verified": true,
      "created_at": "2026-04-30T15:53:42.746195",
      "updated_at": "2026-04-30T15:53:44.649427"
    }
  }
}
```

### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/promote-platform-admin  →  `422` (expected `422`)

```json
{
  "success": false,
  "message": "User is already a platform admin",
  "error_code": "validation_error"
}
```

**Auth check:**
### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/promote-platform-admin  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Super admin privileges required",
  "error_code": "forbidden"
}
```

## 6. PATCH /admin/users/{id}/demote-platform-admin — Demote

### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/demote-platform-admin  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "User demoted from platform admin",
  "data": {
    "user": {
      "id": "8dcc280a-4021-44e2-96d3-33966d00f283",
      "email": "user@example.com",
      "full_name": "John Doe",
      "is_active": true,
      "is_platform_admin": false,
      "is_super_admin": false,
      "is_banned": false,
      "banned_at": null,
      "banned_reason": null,
      "email_verified": true,
      "created_at": "2026-04-30T15:53:42.746195",
      "updated_at": "2026-04-30T15:53:44.697200"
    }
  }
}
```

### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/demote-platform-admin  →  `422` (expected `422`)

```json
{
  "success": false,
  "message": "User is not a platform admin",
  "error_code": "validation_error"
}
```

**Auth check:**
### ✓ PATCH /admin/users/7e42ca1a-b425-4370-8969-9030a8b0bdc2/demote-platform-admin  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Super admin privileges required",
  "error_code": "forbidden"
}
```

## 7. GET /admin/workspaces — List Workspaces

### ✓ GET /admin/workspaces  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Workspaces retrieved",
  "data": {
    "workspaces": [
      {
        "id": "e08f863c-eb12-4b4e-bc52-58268780a2b5",
        "name": "Acme Corp",
        "slug": "acme-corp",
        "owner_user_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "status": "active",
        "suspended_at": null,
        "suspended_reason": null,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

### ✓ GET /admin/workspaces?status=active  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Workspaces retrieved",
  "data": {
    "workspaces": [
      {
        "id": "e08f863c-eb12-4b4e-bc52-58268780a2b5",
        "name": "Acme Corp",
        "slug": "acme-corp",
        "owner_user_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "status": "active",
        "suspended_at": null,
        "suspended_reason": null,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

### ✓ GET /admin/workspaces?search=acme  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Workspaces retrieved",
  "data": {
    "workspaces": [
      {
        "id": "e08f863c-eb12-4b4e-bc52-58268780a2b5",
        "name": "Acme Corp",
        "slug": "acme-corp",
        "owner_user_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "status": "active",
        "suspended_at": null,
        "suspended_reason": null,
        "created_at": "2026-04-30T15:53:42.746195",
        "updated_at": "2026-04-30T15:53:42.746195"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

**Auth check:**
### ✓ GET /admin/workspaces  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Platform admin privileges required",
  "error_code": "forbidden"
}
```

## 8. GET /admin/workspaces/{id} — Workspace Detail

### ✓ GET /admin/workspaces/e08f863c-eb12-4b4e-bc52-58268780a2b5  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Workspace retrieved",
  "data": {
    "workspace": {
      "id": "e08f863c-eb12-4b4e-bc52-58268780a2b5",
      "name": "Acme Corp",
      "slug": "acme-corp",
      "owner_user_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
      "status": "active",
      "suspended_at": null,
      "suspended_reason": null,
      "created_at": "2026-04-30T15:53:42.746195",
      "updated_at": "2026-04-30T15:53:42.746195",
      "owner": {
        "id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "email": "user@example.com",
        "full_name": "John Doe"
      },
      "channel_count": 0,
      "agent_count": 0,
      "message_count_today": 0
    }
  }
}
```

### ✓ GET /admin/workspaces/754dfe6e-483c-4974-aa24-6de626872276  →  `404` (expected `404`)

```json
{
  "success": false,
  "message": "Workspace not found",
  "error_code": "not_found"
}
```

## 9. PATCH /admin/workspaces/{id}/suspend — Suspend Workspace

### ✓ PATCH /admin/workspaces/e08f863c-eb12-4b4e-bc52-58268780a2b5/suspend  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Workspace suspended",
  "data": {
    "workspace": {
      "id": "e08f863c-eb12-4b4e-bc52-58268780a2b5",
      "name": "Acme Corp",
      "slug": "acme-corp",
      "owner_user_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
      "status": "suspended",
      "suspended_at": "2026-04-30T15:53:44.838611",
      "suspended_reason": "Terms violation \u2014 spam activity",
      "created_at": "2026-04-30T15:53:42.746195",
      "updated_at": "2026-04-30T15:53:44.838611"
    }
  }
}
```

### ✓ PATCH /admin/workspaces/e08f863c-eb12-4b4e-bc52-58268780a2b5/suspend  →  `422` (expected `422`)

```json
{
  "success": false,
  "message": "Workspace is already suspended",
  "error_code": "validation_error"
}
```

**Auth check:**
### ✓ PATCH /admin/workspaces/e08f863c-eb12-4b4e-bc52-58268780a2b5/suspend  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Super admin privileges required",
  "error_code": "forbidden"
}
```

## 10. PATCH /admin/workspaces/{id}/activate — Activate Workspace

### ✓ PATCH /admin/workspaces/e08f863c-eb12-4b4e-bc52-58268780a2b5/activate  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Workspace activated",
  "data": {
    "workspace": {
      "id": "e08f863c-eb12-4b4e-bc52-58268780a2b5",
      "name": "Acme Corp",
      "slug": "acme-corp",
      "owner_user_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
      "status": "active",
      "suspended_at": null,
      "suspended_reason": null,
      "created_at": "2026-04-30T15:53:42.746195",
      "updated_at": "2026-04-30T15:53:44.895148"
    }
  }
}
```

### ✓ PATCH /admin/workspaces/e08f863c-eb12-4b4e-bc52-58268780a2b5/activate  →  `422` (expected `422`)

```json
{
  "success": false,
  "message": "Cannot activate workspace in 'active' status",
  "error_code": "validation_error"
}
```

**Auth check:**
### ✓ PATCH /admin/workspaces/e08f863c-eb12-4b4e-bc52-58268780a2b5/activate  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Super admin privileges required",
  "error_code": "forbidden"
}
```

## 11. GET /admin/system-flags — List System Flags

### ✓ GET /admin/system-flags  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "System flags retrieved",
  "data": {
    "flags": []
  }
}
```

## 12. PATCH /admin/system-flags/{key} — Update System Flag

### ✓ PATCH /admin/system-flags/ai_enabled  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "System flag updated",
  "data": {
    "flag": {
      "id": "2192e4e6-0fd6-40ef-a638-f7bf0d485201",
      "key": "ai_enabled",
      "value": {
        "enabled": false
      },
      "description": null,
      "updated_by": "86e15565-8212-4c10-bc62-a68cd2174275",
      "updated_at": "2026-04-30T15:53:44.966011Z",
      "created_at": "2026-04-30T15:53:44.966011Z"
    }
  }
}
```

### ✓ PATCH /admin/system-flags/ai_enabled  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "System flag updated",
  "data": {
    "flag": {
      "id": "2192e4e6-0fd6-40ef-a638-f7bf0d485201",
      "key": "ai_enabled",
      "value": {
        "enabled": true
      },
      "description": null,
      "updated_by": "86e15565-8212-4c10-bc62-a68cd2174275",
      "updated_at": "2026-04-30T15:53:44.988876Z",
      "created_at": "2026-04-30T15:53:44.966011"
    }
  }
}
```

### ✓ PATCH /admin/system-flags/registration_enabled  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "System flag updated",
  "data": {
    "flag": {
      "id": "18fa876c-53db-487b-931e-b3651e76d069",
      "key": "registration_enabled",
      "value": {
        "enabled": false
      },
      "description": null,
      "updated_by": "86e15565-8212-4c10-bc62-a68cd2174275",
      "updated_at": "2026-04-30T15:53:45.000988Z",
      "created_at": "2026-04-30T15:53:45.000988Z"
    }
  }
}
```

### ✓ PATCH /admin/system-flags/registration_enabled  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Super admin privileges required",
  "error_code": "forbidden"
}
```

### ✓ PATCH /admin/system-flags/ai_enabled  →  `422` (expected `422`)

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": [
        "body",
        "reason"
      ],
      "msg": "Field required",
      "input": {
        "value": {}
      }
    }
  ]
}
```

## 13. GET /admin/metrics — System Metrics

### ✓ GET /admin/metrics  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "System metrics retrieved",
  "data": {
    "total_users": 4,
    "total_active_users": 3,
    "total_banned_users": 1,
    "total_workspaces": 1,
    "total_suspended_workspaces": 0,
    "messages_today": 0,
    "ai_calls_today": 0,
    "webhooks_today": 0
  }
}
```

### ✓ GET /admin/metrics  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Platform admin privileges required",
  "error_code": "forbidden"
}
```

## 14. GET /admin/usage — Usage Overview

### ✓ GET /admin/usage  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Usage overview retrieved",
  "data": {
    "top_by_messages": [],
    "top_by_ai_calls": []
  }
}
```

## 15. GET /admin/audit-log — Audit Log

### ✓ GET /admin/audit-log  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Audit log retrieved",
  "data": {
    "actions": [
      {
        "id": "da24059a-4bd4-497a-8c3c-e4601d5835c9",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "update_system_flag",
        "target_type": "system_flag",
        "target_id": null,
        "reason": "Blocking signups",
        "metadata_": {
          "key": "registration_enabled",
          "value": {
            "enabled": false
          }
        },
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:45.011394"
      },
      {
        "id": "66d9901d-56f4-4f0a-af39-b34ca49cdda1",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "update_system_flag",
        "target_type": "system_flag",
        "target_id": null,
        "reason": "Restoring service",
        "metadata_": {
          "key": "ai_enabled",
          "value": {
            "enabled": true
          }
        },
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.988876"
      },
      {
        "id": "98f0b201-5831-4b79-a1a1-c199ea5785d4",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "update_system_flag",
        "target_type": "system_flag",
        "target_id": null,
        "reason": "Emergency maintenance",
        "metadata_": {
          "key": "ai_enabled",
          "value": {
            "enabled": false
          }
        },
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.970528"
      },
      {
        "id": "79872e08-5ec3-4400-ae54-2353e1a05a2c",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "activate_workspace",
        "target_type": "workspace",
        "target_id": "e08f863c-eb12-4b4e-bc52-58268780a2b5",
        "reason": null,
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.900812"
      },
      {
        "id": "f13af668-793b-40d1-a816-ff25bc20e183",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "suspend_workspace",
        "target_type": "workspace",
        "target_id": "e08f863c-eb12-4b4e-bc52-58268780a2b5",
        "reason": "Terms violation \u2014 spam activity",
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.838611"
      },
      {
        "id": "35275b61-f9ca-4370-b637-82ec61c38423",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "demote_platform_admin",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": null,
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.700537"
      },
      {
        "id": "421f0966-0362-4f4c-995b-1250dd9b041a",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "promote_platform_admin",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": null,
        "metadata_": {
          "set_super_admin": false
        },
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.649427"
      },
      {
        "id": "02c03311-b6df-43b1-bec1-cfd05ec89ef0",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "unban_user",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": null,
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.617935"
      },
      {
        "id": "35783a8c-fb62-4e17-a454-492481874605",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "ban_user",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": "Violating terms of service",
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.526941"
      }
    ],
    "total": 9,
    "page": 1,
    "page_size": 20
  }
}
```

### ✓ GET /admin/audit-log?action=ban_user  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Audit log retrieved",
  "data": {
    "actions": [
      {
        "id": "35783a8c-fb62-4e17-a454-492481874605",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "ban_user",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": "Violating terms of service",
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.526941"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 20
  }
}
```

### ✓ GET /admin/audit-log?target_type=user  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Audit log retrieved",
  "data": {
    "actions": [
      {
        "id": "35275b61-f9ca-4370-b637-82ec61c38423",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "demote_platform_admin",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": null,
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.700537"
      },
      {
        "id": "421f0966-0362-4f4c-995b-1250dd9b041a",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "promote_platform_admin",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": null,
        "metadata_": {
          "set_super_admin": false
        },
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.649427"
      },
      {
        "id": "02c03311-b6df-43b1-bec1-cfd05ec89ef0",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "unban_user",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": null,
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.617935"
      },
      {
        "id": "35783a8c-fb62-4e17-a454-492481874605",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "ban_user",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": "Violating terms of service",
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.526941"
      }
    ],
    "total": 4,
    "page": 1,
    "page_size": 20
  }
}
```

### ✓ GET /admin/audit-log?action=ban_user&page=1&page_size=5  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "Audit log retrieved",
  "data": {
    "actions": [
      {
        "id": "35783a8c-fb62-4e17-a454-492481874605",
        "admin_user_id": "86e15565-8212-4c10-bc62-a68cd2174275",
        "action": "ban_user",
        "target_type": "user",
        "target_id": "8dcc280a-4021-44e2-96d3-33966d00f283",
        "reason": "Violating terms of service",
        "metadata_": null,
        "ip_address": "testclient",
        "user_agent": "testclient",
        "created_at": "2026-04-30T15:53:44.526941"
      }
    ],
    "total": 1,
    "page": 1,
    "page_size": 5
  }
}
```

**Auth check:**
### ✓ GET /admin/audit-log  →  `403` (expected `403`)

```json
{
  "success": false,
  "message": "Platform admin privileges required",
  "error_code": "forbidden"
}
```

---
## Kill Switch Verification

### Registration kill switch (`registration_enabled=false`)

### ✓ PATCH /admin/users/8dcc280a-4021-44e2-96d3-33966d00f283/ban  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "User banned",
  "data": {
    "user": {
      "id": "8dcc280a-4021-44e2-96d3-33966d00f283",
      "email": "user@example.com",
      "full_name": "John Doe",
      "is_active": true,
      "is_platform_admin": false,
      "is_super_admin": false,
      "is_banned": true,
      "banned_at": null,
      "banned_reason": "test",
      "email_verified": true,
      "created_at": "2026-04-30T15:53:42.746195",
      "updated_at": "2026-04-30T15:53:45.201519"
    }
  }
}
```

### ✓ PATCH /admin/system-flags/registration_enabled  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "System flag updated",
  "data": {
    "flag": {
      "id": "18fa876c-53db-487b-931e-b3651e76d069",
      "key": "registration_enabled",
      "value": {
        "enabled": false
      },
      "description": null,
      "updated_by": "86e15565-8212-4c10-bc62-a68cd2174275",
      "updated_at": "2026-04-30T15:53:45.000988",
      "created_at": "2026-04-30T15:53:45.000988"
    }
  }
}
```

### ✓ POST /auth/register  →  `403` (expected `403`)

```json
{
  "detail": "Registration is currently disabled"
}
```

### ✓ PATCH /admin/system-flags/registration_enabled  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "System flag updated",
  "data": {
    "flag": {
      "id": "18fa876c-53db-487b-931e-b3651e76d069",
      "key": "registration_enabled",
      "value": {
        "enabled": true
      },
      "description": null,
      "updated_by": "86e15565-8212-4c10-bc62-a68cd2174275",
      "updated_at": "2026-04-30T15:53:45.288465Z",
      "created_at": "2026-04-30T15:53:45.000988"
    }
  }
}
```

### Webhook processing kill switch (`webhook_processing_enabled=false`)

### ✓ PATCH /admin/system-flags/webhook_processing_enabled  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "System flag updated",
  "data": {
    "flag": {
      "id": "b8d7f8a9-0273-40dd-a513-18295638933d",
      "key": "webhook_processing_enabled",
      "value": {
        "enabled": false
      },
      "description": null,
      "updated_by": "86e15565-8212-4c10-bc62-a68cd2174275",
      "updated_at": "2026-04-30T15:53:45.311007Z",
      "created_at": "2026-04-30T15:53:45.311007Z"
    }
  }
}
```

### ✗ POST /channels/whatsapp/webhook  →  `403` (expected `200`)

```json
{
  "detail": "Invalid webhook signature"
}
```

### ✓ PATCH /admin/system-flags/webhook_processing_enabled  →  `200` (expected `200`)

```json
{
  "success": true,
  "message": "System flag updated",
  "data": {
    "flag": {
      "id": "b8d7f8a9-0273-40dd-a513-18295638933d",
      "key": "webhook_processing_enabled",
      "value": {
        "enabled": true
      },
      "description": null,
      "updated_by": "86e15565-8212-4c10-bc62-a68cd2174275",
      "updated_at": "2026-04-30T15:53:45.342739Z",
      "created_at": "2026-04-30T15:53:45.311007"
    }
  }
}
```
