# Test Suite

Integration and end-to-end tests. Unit tests live inside each module's `tests/` directory.

## Structure

```
tests/
  conftest.py           # Shared fixtures: test DB, test client, auth headers
  integration/          # Cross-module flow tests
  e2e/                  # Full user journey tests
  factories/            # Test data factories
  shared/               # Shared utility tests
```

## Files to Inspect First

1. `tests/conftest.py` — all shared pytest fixtures
2. `tests/factories/` — factory functions for test data
3. Module test dirs: `app/modules/<name>/tests/`

## Rules

- Use `pytest-asyncio` for async tests.
- Each test gets its own DB transaction, rolled back after test.
- Never call real external APIs — mock at the client level (`shared/clients/`).
- Factories create complete, valid objects with minimal required fields.
- Test the API through the FastAPI TestClient, not by importing routers.

## Commands

```bash
# All tests
pytest

# Single module
pytest app/modules/iam/tests/

# Integration only
pytest tests/integration/

# E2E only
pytest tests/e2e/

# With coverage
pytest --cov=app --cov-report=html
```

## Do Not Touch

- Production config in tests — use `tests/conftest.py` overrides
- Module internals directly — test through API or service boundaries
