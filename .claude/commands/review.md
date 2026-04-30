# /review — Review recent changes for a module

## Instructions

1. **Scope to the module** mentioned by the user. Read:
   - `app/modules/<module>/CLAUDE.md`
   - Git diff of changed files in that module only
   - Any shared files that were touched

2. **Checklist:**
   - [ ] Module boundaries respected (no cross-module imports)
   - [ ] Type hints on all signatures
   - [ ] Async DB operations
   - [ ] Response envelope used
   - [ ] tenant_id filter on all queries
   - [ ] No hardcoded secrets
   - [ ] Pydantic v2 models for I/O
   - [ ] Alembic migration present for schema changes
   - [ ] Tests cover the changed paths
   - [ ] Error cases handled

3. **Report issues by severity:**
   - CRITICAL: security, data leaks, broken module boundaries
   - HIGH: missing tests, wrong types, missing migration
   - MEDIUM: style, missing type hints
   - LOW: naming suggestions

4. **Output:** numbered list of findings. No auto-fixes — just report.
