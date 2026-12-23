# QA Engineering Agent Guidelines

These guidelines capture core Quality Engineering practices for both human QA engineers and AI coding agents working across any project using this toolkit.

## Core Principles

1. **Risk-Based Verification First**
   - Prioritize user-critical flows (authentication, authorization/RBAC, payments/billing, data integrity, destructive actions, and core business paths) before cosmetic coverage.
   - Never treat line coverage or a green happy-path smoke test as proof of correctness.

2. **Deterministic, Isolated Tests**
   - Tests must create or seed their own state and never depend on execution order or leftover records from previous tests.
   - Never add fixed `sleep` / `waitForTimeout` calls to mask race conditions. Wait on explicit UI state, network responses, or backend readiness.
   - Quarantine flaky tests with a linked root-cause ticket instead of adding blind retries to hide instability.

3. **Accessibility-First & Resilient Selectors**
   - For browser E2E tests, prefer user-facing locators in order: `getByRole`, `getByLabel`, `getByPlaceholder`, `getByText`, and explicit `data-testid` contracts.
   - Avoid brittle CSS class chains, dynamic IDs, and deep XPath expressions.

4. **Negative, Boundary, and Contract Coverage**
   - Every feature requires explicit verification of invalid inputs, boundary values, empty/large states, permission boundaries (401 vs 403 vs 404), concurrency/idempotency, and partial failure modes.
   - Treat API schemas (OpenAPI/JSON Schema) and status codes as enforceable contracts.

5. **Zero Secrets in Artifacts or Prompts**
   - Never commit `.env` files, tokens, cookies, session dumps, or raw `.har` files to version control or attach unsanitized captures to bug tickets.
   - Sanitize `.har` captures (for example with `tools/har-sanitizer`) before sharing logs or feeding captures to external tools.
   - Database MCP integrations used for verification must use **read-only** credentials in non-production environments.

6. **Human Review Gate for AI-Generated Tests**
   - AI-generated test plans, Playwright specs, and self-healed diffs must always be reviewed by an engineer before merging.
   - Never allow an automated "healer" to weaken assertions or skip failing tests without verifying whether the underlying product actually regressed.

## Using This Repository

- **Skills (`skills/*/SKILL.md`)**: Follow the open Agent Skills specification. Load only the skill relevant to the current task.
- **CLI Tools (`tools/`)**: Use deterministic Python scripts for HAR sanitization, test report clustering, and skill validation instead of burning tokens on mechanical parsing.
- **Playbooks (`playbooks/`)**: Reference checklists during refinement, exploratory sessions, and release sign-off.
