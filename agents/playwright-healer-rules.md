# Guardrails for Playwright Planner, Generator & Healer Agents

Use these non-negotiable rules whenever running Playwright's built-in agents (`planner`, `generator`, `healer`) or any AI-assisted test repair workflow.

## Hard Prohibitions
1. **Never mask a product bug as a "healed" test:**
   - If the UI behavior, API status code, or business copy changed unexpectedly, **do not** silently rewrite the assertion to make the test pass. Report the discrepancy and ask a human to confirm whether it is an intended change or a regression.
2. **Never delete or weaken core assertions:**
   - Replacing `expect(total).toHaveText('$42.00')` with `expect(total).toBeVisible()` is forbidden.
3. **Never add `page.waitForTimeout(...)`:**
   - Fix synchronization with web-first assertions or explicit `waitForResponse` / state checks.
4. **Never add `test.skip` without an explanation and linked issue:**
   - If a test fails because the feature is genuinely broken, flag the failure clearly in the summary rather than hiding it silently.
5. **Human Review Gate:**
   - Every generated Markdown plan (`specs/*.md`), generated test (`tests/*.spec.ts`), and healed diff must be reviewed by a QA engineer or developer before merging.
