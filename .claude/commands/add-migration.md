# /add-migration — Create a new Alembic migration

## Instructions

1. **Identify which module** needs the migration. Read:
   - `app/modules/<module>/CLAUDE.md`
   - The module's `domain/models.py` (current state)
   - `alembic/versions/` (latest migration)

2. **Generate the migration:**
   ```bash
   alembic revision --autogenerate -m "<module>: <short description>"
   ```

3. **Verify the generated migration:**
   - Check `alembic/versions/<new_revision>_<module>_<desc>.py`
   - Ensure `upgrade()` and `downgrade()` are correct
   - Add `tenant_id` to new tables if tenant-scoped
   - Add indexes for foreign keys and query patterns
   - Ensure nullable/default clauses match the domain model

4. **Test the migration:**
   ```bash
   alembic upgrade head
   pytest app/modules/<module>/tests/ -v
   alembic downgrade -1
   alembic upgrade head
   ```

5. **Report:** revision ID, tables/columns added, indexes created.

6. **Do NOT:**
   - Hand-edit migration SQL unless autogenerate misses constraints
   - Add data migrations to schema migrations (separate data migration)
   - Run against production without explicit user confirmation
