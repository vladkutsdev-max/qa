# Before vs. After Flake Healing Artifact

Concrete demonstration of the [`playwright-healer-rules.md`](../../agents/playwright-healer-rules.md) workflow transforming an intermittently failing Playwright spec into a deterministic `10/10` passing test **without weakening core assertions**.

## Root Cause Identified

[`tests/flaky-before.spec.ts`](tests/flaky-before.spec.ts) fails under realistic backend quote latency (`250ms`) due to two anti-patterns:
1. **Brittle positional CSS selector:** `.btn:nth-of-type(1)` resolves to **Reset Basket** instead of **Apply Promo**.
2. **Hardcoded `waitForTimeout(100)` + one-shot read:** Evaluates `[data-testid="final-total"]` before `POST /api/quote` returns `$32.00`, causing `Expected: "$32.00" / Received: "$40.00"` (see [`sanitized-failure-log.txt`](sanitized-failure-log.txt)).

## Applied Fix ([`healer.patch`](healer.patch))

[`tests/healed-after.spec.ts`](tests/healed-after.spec.ts) applies three deterministic rules:
- Replaces positional CSS with accessible locators (`getByLabel('Promo Code')`, `getByRole('button', { name: 'Apply Promo' })`).
- Synchronizes directly on `page.waitForResponse(...)` for `POST /api/quote` (`200 OK`) paired with web-first `expect(...).toHaveText('$32.00')`.
- Preserves exact `$32.00` total verification (never downgraded to `toBeVisible()`).

## Reproduce Locally

```bash
npm ci
npm run typecheck
npm run test:before   # Reproduces deterministic failure
npm run test:after    # Runs --repeat-each=10 (10/10 passing)
```
