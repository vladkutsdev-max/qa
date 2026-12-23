---
name: flaky-test-triage
description: >-
  Diagnose intermittent or flaky automated tests in CI by classifying root causes
  across timing races, shared state, test-order pollution, environment drift, and
  brittle locators. Use when investigating flaky CI failures or stabilizing test suites.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.1.0"
  status: experimental
---

# Flaky Test Triage & Stabilization

> **Status: Experimental** — Actively maintained, secondary to the four core QA skills (`requirements-review`, `pr-test-review`, `bug-report-writer`, `playwright-e2e`).

Systematically determine *why* a test passes locally or on retry and fails intermittently in CI, then apply a deterministic fix instead of masking the flake.

## Workflow

1. **Aggregate & Cluster Failure Evidence**
   - If you have JUnit XML or Playwright JSON reports, run `./tools/report-summary` (or the `summarize_test_report` MCP tool) to group identical failure signatures and identify whether one shared setup failure broke multiple specs.
   - Compare failure timestamps against trace screenshots, DOM snapshots, and network logs.

2. **Classify the Root Cause**
   - Match the failure signature against [the flake taxonomy](references/flake-taxonomy.md):
     1. **Async / Hydration Race** (clicking before event handlers bind or API state settles)
     2. **Shared Mutable State** (parallel workers mutating the same user, cart, or DB row)
     3. **Time / Timezone / Locale Drift** (midnight UTC rollovers, DST, non-UTC CI runners)
     4. **Resource Contention / CI Slowness** (cold container startup, animation transitions)
     5. **Real Intermittent Product Bug** (race condition in backend or frontend state)

3. **Verify Reproduction Deterministically**
   - Reproduce locally with stress flags before editing:
     - Playwright: `npx playwright test <spec> --repeat-each=10 --workers=4`
     - Pytest: `pytest <test> --count=10` (with `pytest-repeat`)

4. **Apply Fix or Controlled Quarantine**
   - Fix the synchronization, data isolation, or locator contract directly.
   - **Never** add `waitForTimeout` or loosen assertions just to make CI green.
   - If the cause is a genuine intermittent product defect, log a bug report and quarantine only that case with an explicit ticket ID and expiration date.
