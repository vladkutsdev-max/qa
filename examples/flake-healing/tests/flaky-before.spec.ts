import { expect, test } from '@playwright/test';

/**
 * BEFORE HEALING (3 distinct flake classes preserved for study):
 * 1. Async quote race + positional CSS selector ('.btn:nth-of-type(1)' + waitForTimeout(100)).
 * 2. Hydration / stale DOM element (clicks disabled pre-hydration element immediately or grabs text early).
 * 3. Shared state pollution (uses global default session without resetting/isolating per run -> fails on repeat).
 */
test('Class 1 - async quote race with fixed sleep & positional CSS (flaky)', async ({ page }) => {
  await page.goto('/');
  await page.locator('#promo-input').fill('SAVE20');
  await page.locator('.btn:nth-of-type(1)').click();
  await page.waitForTimeout(100);
  const renderedTotal = await page.locator('[data-testid="final-total"]').textContent();
  expect(renderedTotal).toBe('$32.00');
});

test('Class 2 - hydration DOM swap clicked without readiness check (flaky)', async ({ page }) => {
  await page.goto('/');
  await page.locator('#confirm-ship').click({ force: true });
  const status = await page.locator('[data-testid="shipping-status"]').textContent();
  expect(status).toBe('Confirmed');
});

test('Class 3 - shared global basket leaks state across repeat runs (flaky)', async ({ page }) => {
  await page.goto('/');
  await page.locator('#add-bag-item').click();
  await expect(page.getByTestId('basket-count')).toHaveText('1');
});
