# /add-module — Bootstrap a new module

## Instructions

1. **Confirm module name and purpose** with the user. Must match one of:
   - iam, tenants, onboarding, channels/whatsapp, agents, knowledge, inbox, customers, billing, analytics, audit

2. **Create the structure:**
   ```
   app/modules/<name>/
     __init__.py
     CLAUDE.md
     api/
       __init__.py
       router.py
       schemas.py
     application/
       __init__.py
       <name>_service.py
     domain/
       __init__.py
       models.py
       services.py
     infrastructure/
       __init__.py
       repository.py
     tests/
       __init__.py
       conftest.py
       test_<name>.py
   ```

3. **Write the CLAUDE.md** using the template (module purpose, boundaries, inspect-first files, rules, test commands, don't-touch list).

4. **Wire the router** in `app/bootstrap/routing.py`.

5. **Register in root CLAUDE.md** repo map if needed.

6. **Do NOT:**
   - Add business logic yet — just the skeleton
   - Create DB tables without asking
   - Touch other modules
