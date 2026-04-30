# /write-tests — Write tests for a module

## Instructions

1. **Scope to ONE module.** Read:
   - `app/modules/<module>/CLAUDE.md`
   - `tests/CLAUDE.md`
   - The module's existing tests
   - The source files to be tested

2. **Test categories (write in order):**
   a. Unit tests: domain services, utility functions
   b. API tests: endpoint behavior, status codes, response shape
   c. Integration tests: DB queries, repository methods

3. **Coverage target:** 80%+ per module. If no tests exist, start with the happy path.

4. **Conventions:**
   - Use `pytest-asyncio` for all async tests
   - Use `tests/conftest.py` fixtures (test DB, test client, auth headers)
   - Test file: `app/modules/<module>/tests/test_<feature>.py`
   - Mock external clients at `shared/clients/` level — never mock inside module code
   - Each test is independent (transaction rollback)

5. **Run after writing:**
   ```bash
   pytest app/modules/<module>/tests/ -v --cov=app/modules/<module> --cov-report=term
   ```

6. **Report:** tests added, coverage before/after, any edge cases NOT covered (and why).
