# Before vs. After Flake Healing Across 3 Failure Classes (`30/30` Verified)

Concrete demonstration of [`playwright-healer-rules.md`](../../agents/playwright-healer-rules.md) repairing **three distinct root causes of test flakiness** and proving stability with `--repeat-each=10` (**30/30 passing runs**) without weakening assertions.

## Flake Classes Repaired

| Class | Broken Anti-Pattern ([`flaky-before.spec.ts`](tests/flaky-before.spec.ts)) | Root Cause | Healed Fix ([`healed-after.spec.ts`](tests/healed-after.spec.ts)) | Result (`--repeat-each=10`) |
| :--- | :--- | :--- | :--- | :--- |
| **1. Async Race + Fragile CSS** | `.btn:nth-of-type(1)` + `waitForTimeout(100)` + `.textContent()` | Hits wrong button and reads `$40.00` before `250ms` `/api/quote` resolves | `getByRole('button', { name: 'Apply Promo' })` + `waitForResponse('/api/quote')` + `toHaveText('$32.00')` | **10 / 10 passed** |
| **2. Hydration / Stale DOM** | `locator('#confirm-ship').click({ force: true })` | Forced click fires on pre-hydrated disabled node dropped during 180ms DOM re-render | `await expect(status).toHaveText('Ready')` + `toBeEnabled()` + click | **10 / 10 passed** |
| **3. Shared-State Pollution** | Shared `default-shared` server basket | Run #1 leaves count = 1, breaking Run #2+ (`Received: "2"`) | Unique per-test `sid` session seed (`?sid=${uuid}`) + response wait | **10 / 10 passed** |

See full unified diff in [`healer.patch`](healer.patch) and captured pre-healing failure output in [`sanitized-failure-log.txt`](sanitized-failure-log.txt).

## Reproduce Locally

```bash
npm ci
npm run typecheck
npm run test:before   # Reproduces pre-healing failures
npm run test:after    # Runs all 3 healed specs x 10 repeats (30/30 passing)
```
