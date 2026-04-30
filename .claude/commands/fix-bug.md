# /fix-bug — Debug and fix a bug in one module

## Instructions

1. **Identify the module** where the bug lives. If unsure, ask the user.

2. **Inspect only relevant files:**
   - Read `app/modules/<module>/CLAUDE.md`
   - Read the first-inspect files listed there
   - Grep for the specific function/endpoint mentioned
   - Read the test file for the affected area

3. **Reproduce the bug:** Write a failing test first.

4. **Fix minimally:** Change only the lines that cause the bug. No refactoring, no cleanup, no "while I'm here."

5. **Verify:** Run the specific test file that covers the fix:
   ```bash
   pytest app/modules/<module>/tests/test_<file>.py -v
   ```

6. **Report:** what was broken, what line fixed it, test result.

7. **Do NOT:**
   - Scan unrelated modules
   - Rewrite surrounding code
   - Add new features
   - Change shared code unless the bug is in shared code
