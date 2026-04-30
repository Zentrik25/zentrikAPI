# Testing Strategy

> Detailed testing approach. Not auto-loaded. Read on demand.

## Test Pyramid

```
        /\
       /E2E\        Few: critical user journeys
      /------\
     /Integration\  Some: cross-module, DB
    /--------------\
   /    Unit        \  Many: domain logic, services
  /------------------\
```

## Unit Tests

Location: `app/modules/<name>/tests/`
Scope: Single function/class
Mocks: Repository, external clients
Speed: Fast, run on every save
Count: 60% of total tests

## Integration Tests

Location: `tests/integration/` and `app/modules/<name>/tests/test_api.py`
Scope: API endpoint → service → repository → DB
Mocks: External APIs only (Meta, OpenAI, Stripe)
DB: Real test database, transaction per test
Speed: Slower, run on commit
Count: 30% of total tests

## E2E Tests

Location: `tests/e2e/`
Scope: Full user journey
Mocks: None (use test instances of external services if possible)
DB: Real test database
Speed: Slowest, run on PR merge
Count: 10% of total tests

## Test DB

- Separate PostgreSQL database: `zentrik_test`
- Created/destroyed per session via Alembic
- Each test runs in its own transaction, rolled back after
- Seed data via factories, not fixtures

## Factories

Location: `tests/factories/`

```python
# Example factory pattern
async def create_user(db: AsyncSession, **overrides) -> User:
    defaults = {"email": f"test-{uuid4()}@example.com", ...}
    user = User(**(defaults | overrides))
    db.add(user)
    await db.flush()
    return user
```

## Mocking External APIs

Mock at the `shared/clients/` level:
```python
# conftest.py
@pytest.fixture
def mock_meta_client(mocker):
    return mocker.patch("app.shared.clients.meta.MetaClient")
```

Never mock inside module code — mock the client, not the service.

## CI Pipeline

```yaml
# .github/workflows/test.yml
test:
  runs-on: ubuntu-latest
  services:
    postgres: { image: pgvector/pgvector:pg16 }
    redis: { image: redis:7-alpine }
  steps:
    - Run: pytest --cov --cov-report=xml
    - Upload coverage to Codecov
```

## Coverage Targets

| Module | Target |
|--------|--------|
| iam | 85% |
| tenants | 80% |
| channels/whatsapp | 80% |
| agents | 80% |
| knowledge | 80% |
| billing | 85% |
| All others | 75%+ |
