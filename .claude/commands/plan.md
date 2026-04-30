# /plan — Create a scoped implementation plan

## Instructions

1. **Identify the module** from the user's request. Read ONLY:
   - `CLAUDE.md` (root)
   - `app/modules/<target>/CLAUDE.md`
   - The module's first-inspect files listed in its CLAUDE.md

2. **Do NOT scan unrelated modules.** If the task touches multiple modules, list each and its scope boundary.

3. **Produce a plan** with:
   - Files to create/change (list exact paths)
   - DB schema changes (if any, with migration name)
   - API contract (endpoint method, path, request/response shapes)
   - Dependencies on other modules (explicit: "import X from Y")
   - Test files to create
   - Build phase from the roadmap: `app/modules/<name>/CLAUDE.md` lists phases

4. **Keep the plan short.** Each file change described in 1-2 lines. No prose.

5. **Output the plan** and wait for confirmation. Do NOT write code until plan is approved.
