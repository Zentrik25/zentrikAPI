# /add-endpoint — Add a new endpoint to an existing module

## Instructions

1. **Identify the module** from the user's request. Read:
   - `app/modules/<module>/CLAUDE.md`
   - The module's `api/router.py` (existing endpoints)
   - The module's `api/schemas.py` (existing schemas)

2. **Define the contract first:**
   - Method + path
   - Request schema (Pydantic)
   - Response schema (Pydantic)
   - Auth requirement (public / authenticated / admin)
   - Tenant scope

3. **Implementation order:**
   a. Add Pydantic schemas to `api/schemas.py`
   b. Add service method to `application/<name>_service.py`
   c. If new DB queries needed, add to `infrastructure/repository.py`
   d. If new domain logic needed, add to `domain/services.py`
   e. Add route to `api/router.py`
   f. Write tests

4. **Keep the diff small.** One endpoint = one route handler function. Don't refactor existing code.

5. **Run tests:**
   ```bash
   pytest app/modules/<module>/tests/ -v
   ```
