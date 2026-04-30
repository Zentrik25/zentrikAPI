# API Contracts

> Full endpoint specifications. Not auto-loaded by Claude. Read on demand.

## Conventions

- All endpoints prefixed by module: `/auth`, `/tenants`, `/onboarding`, `/whatsapp`, `/agents`, `/knowledge`, `/inbox`, `/customers`, `/billing`, `/analytics`, `/audit`
- Response envelope: `{"success": bool, "data": ..., "error": null|str, "meta": {...}}`
- Pagination via `?page=1&limit=20`, returns `meta: {page, limit, total, pages}`
- Auth via `Authorization: Bearer <token>` header
- Tenant scope via JWT claim `tid`

## Module Endpoints

### IAM (`/auth`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/register` | Public | Register new user |
| POST | `/auth/login` | Public | Login, return tokens |
| POST | `/auth/refresh` | Public | Refresh access token |
| POST | `/auth/logout` | Auth | Blacklist refresh token |
| POST | `/auth/forgot-password` | Public | Request reset email |
| POST | `/auth/reset-password` | Public | Reset password with token |
| POST | `/auth/verify-email` | Public | Verify email address |
| GET | `/auth/me` | Auth | Get current user profile |

### Tenants (`/tenants`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/tenants` | Auth | Create workspace |
| GET | `/tenants` | Auth | List user's workspaces |
| GET | `/tenants/{id}` | Auth | Get workspace details |
| PATCH | `/tenants/{id}` | Admin | Update workspace |
| DELETE | `/tenants/{id}` | Owner | Delete workspace |
| POST | `/tenants/{id}/members` | Admin | Invite member |
| GET | `/tenants/{id}/members` | Auth | List members |
| PATCH | `/tenants/{id}/members/{uid}` | Admin | Update member role |
| DELETE | `/tenants/{id}/members/{uid}` | Admin | Remove member |

### Onboarding (`/onboarding`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/onboarding/meta/start` | Auth | Start Meta OAuth flow |
| GET | `/onboarding/meta/callback` | Public | OAuth callback |
| GET | `/onboarding/status` | Auth | Get onboarding state |

### WhatsApp (`/whatsapp`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/whatsapp/webhook` | Public | Webhook verification |
| POST | `/whatsapp/webhook` | Public | Inbound messages |
| POST | `/whatsapp/messages` | Auth | Send message |
| GET | `/whatsapp/config` | Auth | Get WhatsApp config |
| PATCH | `/whatsapp/config` | Admin | Update config |

### Agents (`/agents`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/agents` | Auth | Get agent config |
| POST | `/agents` | Admin | Create agent config |
| PATCH | `/agents/{id}` | Admin | Update agent |
| DELETE | `/agents/{id}` | Admin | Delete agent |
| POST | `/agents/{id}/toggle` | Admin | Toggle auto-reply |

### Knowledge (`/knowledge`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/knowledge` | Auth | Add knowledge entry |
| GET | `/knowledge` | Auth | List entries |
| GET | `/knowledge/{id}` | Auth | Get entry |
| PATCH | `/knowledge/{id}` | Auth | Update entry |
| DELETE | `/knowledge/{id}` | Auth | Delete entry |
| POST | `/knowledge/search` | Auth | Semantic search |

### Inbox (`/inbox`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/inbox/conversations` | Auth | List conversations |
| GET | `/inbox/conversations/{id}` | Auth | Get conversation |
| POST | `/inbox/conversations/{id}/assign` | Admin | Assign to user |
| POST | `/inbox/conversations/{id}/note` | Auth | Add internal note |
| PATCH | `/inbox/conversations/{id}/status` | Auth | Update status |

### Customers (`/customers`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/customers` | Auth | List customers |
| GET | `/customers/{id}` | Auth | Get customer |
| PATCH | `/customers/{id}` | Auth | Update customer |
| DELETE | `/customers/{id}` | Admin | Delete (GDPR) |
| POST | `/customers/merge` | Admin | Merge duplicates |

### Billing (`/billing`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/billing/subscription` | Auth | Get subscription |
| POST | `/billing/checkout` | Auth | Start checkout |
| POST | `/billing/portal` | Auth | Customer portal |
| POST | `/billing/webhook` | Public | Stripe webhooks |
| GET | `/billing/usage` | Auth | Current usage |

### Analytics (`/analytics`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/analytics/dashboard` | Auth | Overview stats |
| GET | `/analytics/messages` | Auth | Message volume |
| GET | `/analytics/agents` | Auth | Agent performance |
| GET | `/analytics/customers` | Auth | Customer metrics |

### Audit (`/audit`)
| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/audit/logs` | Admin | List audit logs |
| GET | `/audit/logs/{id}` | Admin | Get log entry |

## Schemas

See `app/modules/<module>/api/schemas.py` for the canonical Pydantic models.
