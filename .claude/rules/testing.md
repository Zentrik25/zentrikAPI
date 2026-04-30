# Testing Conventions

## Test Structure

```
app/modules/<name>/tests/
  conftest.py         # Module-local fixtures
  test_models.py      # ORM model tests
  test_services.py    # Domain service unit tests
  test_api.py         # Endpoint integration tests
  test_repository.py  # DB query tests
```

## Fixtures

`tests/conftest.py` provides:
- `test_db` — async test database session (transaction-per-test)
- `test_client` — `httpx.AsyncClient` wired to FastAPI app
- `auth_headers` — pre-built JWT for test user
- `test_tenant` — default test tenant
- `factories` — factory-boy or equivalent factory functions

## Unit Tests

- Test domain services in isolation
- Mock repository and external client calls
- Fast (no DB), parallelizable

## API Tests

- Use `test_client` (FastAPI TestClient async)
- Test: status codes, response shape, auth requirements, error cases
- One test per behavior, not one test per line of code

## Integration Tests

- Real test DB, real queries
- Test repository methods against test DB
- Test cross-module flows in `tests/integration/`

## E2E Tests

- Full user journeys in `tests/e2e/`
- Register → create workspace → connect WhatsApp → receive message → AI reply
- Run less frequently (CI on PR merge, not every commit)

## Coverage

- Target: 80%+ per module
- Check: `pytest --cov=app/modules/<name> --cov-report=term`
- Ignore: `__init__.py`, migration files, config definitions
