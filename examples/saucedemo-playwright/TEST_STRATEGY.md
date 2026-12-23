# Test Strategy — SauceDemo E-Commerce UI

## 1. Objective & System Under Test

Verify critical revenue, authentication, cart state synchronization, checkout math, and accessibility flows of the **SauceDemo** storefront (`https://www.saucedemo.com`), an SPA e-commerce application with role-based test personas (`standard_user`, `locked_out_user`, `problem_user`, `visual_user`, `error_user`).

## 2. Risk-Based Prioritization

| Priority | Risk Area | Concrete Failure Impact | Verification Method |
| :--- | :--- | :--- | :--- |
| **P0** | Authentication & Route Guard | Locked user gains access; unauthenticated user bypasses `/inventory.html` or `/cart.html` | Playwright E2E ([`auth.spec.ts`](tests/auth.spec.ts)) |
| **P0** | Cart & Checkout Math (Tax & Total) | Wrong subtotal, wrong 8% tax rounding, or silent checkout failure causes revenue discrepancy | Playwright E2E ([`checkout.spec.ts`](tests/checkout.spec.ts)) |
| **P1** | Checkout Required Field Validation | Silent acceptance of blank First Name / Last Name / Postal Code produces unshippable orders | Playwright E2E ([`checkout.spec.ts`](tests/checkout.spec.ts)) |
| **P1** | Catalog Sorting & Cross-Page State | Mis-sorted prices mislead shoppers; reload/detail-page navigation drops cart items | Playwright E2E ([`catalog-and-cart.spec.ts`](tests/catalog-and-cart.spec.ts)) |
| **P2** | WCAG 2.1 AA Accessibility & Keyboard Flow | Screen-reader blockers or unreachable login controls exclude assistive-tech users | `@axe-core/playwright` + Tab check ([`accessibility.spec.ts`](tests/accessibility.spec.ts)) |
| **P2** | Known Defect Tracking (`problem_user`, `error_user`) | Regression or accidental unverified fixes on known defective personas | Strict `test.fail()` reproducers ([`known-bugs-quarantine.spec.ts`](tests/known-bugs-quarantine.spec.ts)) |

## 3. Test Data & Isolation

- Every Playwright test starts from a fresh browser context (`/`), never sharing cookies or `localStorage` state across specs.
- Zero fixed sleeps (`waitForTimeout`) are permitted; synchronization uses Playwright web-first assertions (`toHaveURL`, `toHaveText`, `toBeVisible`).
- Selectors strictly prioritize accessible roles, placeholders, labels, and `data-test` (`testIdAttribute: 'data-test'`).
- Runtime hygiene: [`base.fixture.ts`](tests/fixtures/base.fixture.ts) records `pageerror` and `console.error` events and fails teardown if unexpected exceptions leak during clean user flows.

## 4. Defect Quarantine Policy

- Deliberate SauceDemo bugs on `problem_user` and `error_user` are **never** hidden by weakening assertions or marking `test.skip()` blindly.
- Each bug is documented in [BUG_REPORTS.md](BUG_REPORTS.md) with screenshots and covered by `test.fail()` inside [`known-bugs-quarantine.spec.ts`](tests/known-bugs-quarantine.spec.ts) so CI passes today while immediately failing if an upstream behavior unexpectedly changes.

## 5. Exit Criteria

- 100% pass rate on all P0 and P1 automated checks (`@smoke` + full suite) and zero `tsc --noEmit` errors.
- Zero critical or serious WCAG 2.1 A/AA violations via Axe-core on login, inventory, and checkout overview.
- HTML report and failure traces archived in CI and published to GitHub Pages.
