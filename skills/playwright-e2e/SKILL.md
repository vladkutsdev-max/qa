---
name: playwright-e2e
description: >-
  Write, refactor, and review Playwright TypeScript end-to-end tests using resilient
  accessibility-first locators, isolated fixtures, network-aware assertions, and zero
  fixed sleeps. Use when building Playwright suites, Page Objects, or debugging UI specs.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.1.0"
---

# Playwright E2E Engineering Standards

Author fast, deterministic Playwright TypeScript tests that resist UI styling churn and run reliably in parallel CI shards.

## Core Rules

1. **Locator Priority (Strict Order)**
   1. `page.getByRole(...)` (button, link, textbox, heading, dialog, row)
   2. `page.getByLabel(...)` / `page.getByPlaceholder(...)`
   3. `page.getByText(...)` (exact where needed)
   4. `page.getByTestId(...)` for non-semantic containers or disambiguation
   - Never introduce fragile CSS class chains, index-only selectors without context, or deep XPath.

2. **Zero Fixed Sleeps (`waitForTimeout` is Forbidden)**
   - Rely on Playwright web-first assertions (`await expect(locator).toBeVisible()`, `toHaveText`, `toHaveURL`) which auto-retry cleanly.
   - Wait on explicit network responses (`page.waitForResponse(...)`) or loading-indicator disappearance before asserting state updates.

3. **Test Isolation & Fast Setup**
   - Authenticate via `storageState` setup projects or API helpers rather than repeating UI login in every test.
   - Seed unique data per test via API fixtures; never rely on global mutable accounts or sequential test order.
   - Attach console/pageerror listeners in a shared fixture (see [locator and fixture patterns](references/locator-and-fixture-patterns.md)).

4. **Built-in Accessibility & Traces**
   - Keep `trace: 'on-first-retry'`, `screenshot: 'only-on-failure'`, and `video: 'retain-on-failure'` enabled in CI.
   - Run `@axe-core/playwright` checks on primary user journeys after critical UI changes.
