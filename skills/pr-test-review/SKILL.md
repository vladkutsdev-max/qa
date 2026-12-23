---
name: pr-test-review
description: >-
  Audit a pull request diff or branch changes for test coverage gaps, regressions,
  race conditions, security/RBAC blind spots, and flaky test anti-patterns. Use when
  reviewing PRs, checking test diffs, or assessing release risk before merge.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.1.0"
---

# Pull Request Test & Quality Review

Review changed application code and test files with a risk-based QA lens so subtle bugs and brittle tests are caught before merge.

## Workflow

1. **Inspect the Diff Scope**
   - Identify modified entry points (UI routes, API endpoints, background jobs, DB migrations, auth middleware, config/flags).
   - Separate behavioral changes from pure refactors.

2. **Check Coverage Against Risk**
   - Verify whether new or modified branches have corresponding **negative**, **boundary**, and **permission** tests—not just a happy-path assertion.
   - Use [the PR review checklist](references/review-checklist.md) to scan for commonly missed defects (IDOR, N+1, missing validation, non-idempotent retries, migration lock risk).

3. **Audit Test Quality & Flake Risk**
   - Flag fixed sleeps (`waitForTimeout`, `time.sleep`), order-dependent shared state, wall-clock assumptions, unmocked third-party network calls in unit tests, and brittle CSS/XPath selectors.
   - Verify assertions check meaningful outcomes (HTTP status + persisted state + UI feedback), not just "element exists" or "no exception thrown".

4. **Deliver Actionable Review Feedback**
   - Classify each finding as **Blocker** (must fix before merge), **Important** (high risk / flaky), or **Suggestion** (maintainability).
   - Reference exact file paths and line numbers; propose concrete test cases to add.
