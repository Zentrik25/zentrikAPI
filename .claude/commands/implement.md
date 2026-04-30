# /implement — Execute an approved plan

## Instructions

1. **Read the approved plan** from the conversation.

2. **For each file to change:**
   - Read the existing file first (if it exists)
   - Edit ONLY the lines needed — use `old_string`/`new_string` with exact context
   - Never rewrite entire files unless creating them new

3. **Order of work:**
   a. DB migration (Alembic revision)
   b. Domain model (SQLAlchemy ORM)
   c. Repository / infrastructure
   d. Service layer (application)
   e. API schemas (Pydantic)
   f. API router (FastAPI endpoint)
   g. Tests

4. **After each file edit**, verify it's correct before moving on.

5. **Run tests for the module** when all changes are done:
   ```bash
   pytest app/modules/<module>/tests/ -v
   ```

6. **Report summary:** files changed, lines added/removed, test results.
