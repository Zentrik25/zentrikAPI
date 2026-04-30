# Database Schema

> Full database design. Not auto-loaded by Claude. Read on demand.

## Conventions

- PostgreSQL 16+
- UUID primary keys throughout
- `tenant_id` on all tenant-scoped tables
- Timestamps: `created_at`, `updated_at` on all tables
- Soft delete via `deleted_at` where appropriate
- Indexes on: foreign keys, tenant_id, frequently filtered columns

## Core Tables

### users
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| email | VARCHAR(255) UNIQUE | |
| password_hash | VARCHAR(255) | bcrypt |
| full_name | VARCHAR(255) | |
| email_verified | BOOLEAN | default false |
| is_active | BOOLEAN | default true |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

### refresh_tokens
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| user_id | UUID FK → users | |
| token_hash | VARCHAR(255) | hashed refresh token |
| expires_at | TIMESTAMPTZ | |
| revoked_at | TIMESTAMPTZ | nullable |
| created_at | TIMESTAMPTZ | |

### tenants
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| name | VARCHAR(255) | |
| slug | VARCHAR(100) UNIQUE | URL-safe |
| logo_url | TEXT | nullable |
| is_active | BOOLEAN | |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

### tenant_members
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | indexed |
| user_id | UUID FK → users | indexed |
| role | VARCHAR(50) | OWNER, ADMIN, MEMBER |
| joined_at | TIMESTAMPTZ | |
| UNIQUE(tenant_id, user_id) | | |

### whatsapp_configs
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | UNIQUE, indexed |
| waba_id | VARCHAR(100) | WhatsApp Business Account ID |
| phone_number_id | VARCHAR(100) | |
| phone_number | VARCHAR(20) | |
| access_token | TEXT | encrypted |
| webhook_verified | BOOLEAN | |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

### whatsapp_messages
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | indexed |
| customer_id | UUID FK → customers | nullable |
| wamid | VARCHAR(255) UNIQUE | WhatsApp message ID |
| direction | VARCHAR(10) | inbound, outbound |
| message_type | VARCHAR(20) | text, image, etc. |
| body | TEXT | message text |
| media_url | TEXT | nullable |
| status | VARCHAR(20) | sent, delivered, read, failed |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

### agents
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | UNIQUE |
| model | VARCHAR(100) | e.g. gpt-4o-mini |
| temperature | FLOAT | 0.0–1.0 |
| max_tokens | INT | |
| personality_prompt | TEXT | |
| auto_reply_enabled | BOOLEAN | |
| working_hours_start | TIME | nullable |
| working_hours_end | TIME | nullable |
| handoff_keywords | JSONB | string array |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

### knowledge_entries
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | indexed |
| title | VARCHAR(255) | |
| content | TEXT | raw content |
| source_type | VARCHAR(20) | text, file, url |
| embedding | VECTOR(1536) | pgvector |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

### customers
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | indexed |
| phone_number | VARCHAR(20) | WhatsApp number |
| full_name | VARCHAR(255) | nullable |
| attributes | JSONB | custom fields |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |
| UNIQUE(tenant_id, phone_number) | | |

### conversation_assignments
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | indexed |
| customer_id | UUID FK → customers | |
| assigned_to | UUID FK → users | |
| status | VARCHAR(20) | unassigned, assigned, in_progress, resolved, closed |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

### subscriptions
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | UNIQUE |
| stripe_customer_id | VARCHAR(100) | |
| stripe_subscription_id | VARCHAR(100) | |
| plan | VARCHAR(50) | free, starter, pro, business |
| status | VARCHAR(20) | active, past_due, canceled, unpaid |
| current_period_start | TIMESTAMPTZ | |
| current_period_end | TIMESTAMPTZ | |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

### usage_records
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | indexed |
| billing_period | DATERANGE | |
| messages_in | INT | |
| messages_out | INT | |
| knowledge_entries | INT | |
| agents_count | INT | |
| created_at | TIMESTAMPTZ | |

### audit_logs
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | indexed |
| actor_id | UUID FK → users | |
| event_type | VARCHAR(50) | |
| resource_type | VARCHAR(50) | |
| resource_id | UUID | |
| old_value | JSONB | nullable |
| new_value | JSONB | nullable |
| ip_address | INET | |
| user_agent | TEXT | |
| created_at | TIMESTAMPTZ | |

### onboarding_sessions
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | UNIQUE |
| state | VARCHAR(30) | state machine current |
| meta_code | TEXT | encrypted OAuth code |
| waba_id | VARCHAR(100) | nullable |
| phone_number_id | VARCHAR(100) | nullable |
| completed_at | TIMESTAMPTZ | nullable |
| created_at | TIMESTAMPTZ | |
| updated_at | TIMESTAMPTZ | |

### internal_notes
| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| tenant_id | UUID FK → tenants | indexed |
| customer_id | UUID FK → customers | |
| author_id | UUID FK → users | |
| body | TEXT | |
| created_at | TIMESTAMPTZ | |

## Extensions

- `pgvector` — for knowledge embeddings
- `pgcrypto` — for UUID generation (optional)
- `citext` — for case-insensitive email (optional)

## Index Strategy

- Every FK gets an index
- `tenant_id` indexed on every tenant-scoped table
- `created_at` indexed on message/log tables for time-range queries
- Composite: `(tenant_id, created_at)` on high-volume tables
- GIN index on `knowledge_entries.embedding` for vector search

## Migrations

See `alembic/versions/`. Each migration is scoped to one module's schema change.
