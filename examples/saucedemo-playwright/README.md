# SauceDemo Playwright E2E Showcase

![SauceDemo End-to-End Flow](./assets/demo.gif)

End-to-end Playwright TypeScript suite testing [`https://www.saucedemo.com`](https://www.saucedemo.com) across authentication, catalog sorting, cart synchronization, 8% tax checkout calculations, WCAG 2.1 AA accessibility checks (`@axe-core/playwright`), and quarantined bug reproducers (`test.fail()`).

## Artifacts in This Showcase

- **[TEST_STRATEGY.md](TEST_STRATEGY.md)** — Risk matrix (P0–P2), isolation standards, defect quarantine policy, exit criteria
- **[TEST_CASE_DESIGN.md](TEST_CASE_DESIGN.md)** — Equivalence partitioning, boundary values, tax rounding math, decision table, Mermaid state diagram
- **[EXPLORATORY_REPORT.md](EXPLORATORY_REPORT.md)** — 45-minute Session-Based Test Management (SBTM) charter notes
- **[BUG_REPORTS.md](BUG_REPORTS.md)** — 5 reproduced SauceDemo defects (`BUG-01`–`BUG-05`, 4 with live screenshots in [`screenshots/`](screenshots) and 4 automated `test.fail()` reproducers in `known-bugs-quarantine.spec.ts`; 18 specs total)

## Run Locally

```bash
npm ci
npx playwright install chromium
npm run typecheck
npm test
```
