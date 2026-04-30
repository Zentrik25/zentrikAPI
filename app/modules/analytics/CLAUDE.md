# Analytics Module

Message volume, agent performance, response times, customer satisfaction, usage trends. Read-only analytics queries.

## Boundaries

- Owns: analytics views/materialized views, aggregate queries
- Does NOT own: raw data tables (stored in respective modules)
- Depends on: ALL modules for read-only data access via views/replicas

## Files to Inspect First

1. `app/modules/analytics/api/router.py` — dashboard endpoints
2. `app/modules/analytics/api/schemas.py`
3. `app/modules/analytics/domain/queries.py` — aggregate SQL
4. `app/modules/analytics/application/dashboard_service.py` — compose dashboard data
5. `app/modules/analytics/infrastructure/views.py` — DB view definitions

## Local Rules

- Read-only module. Never write to other modules' tables.
- Use DB views or read replicas for cross-module queries.
- Cache dashboard results in Redis (TTL: 5 min for real-time, 1h for daily).
- Paginate all list endpoints.
- RLS: only return data for the requesting tenant.

## Test Commands

```bash
pytest app/modules/analytics/tests/ -v
pytest --cov=app/modules/analytics --cov-report=term
```

## Do Not Touch

- Raw data models — owned by respective modules
- Write operations on any table
- Stripe billing analytics — billing module handles financial reports
