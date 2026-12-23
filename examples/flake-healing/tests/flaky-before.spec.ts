import { expect, test } from '@playwright/test';

/**
 * BEFORE HEALING (Anti-patterns preserved for case-study comparison only):
 * 1. Uses fragile positional selector '.btn:nth-of-type(1)' (hits Reset Basket instead of Apply Promo).
 * 2. Uses one-shot textContent() read after fixed 100ms sleep, racing the 250ms /api/quote response.
 */
test('applying SAVE20 promo discounts total to $32.00 (flaky before healing)', async ({ page }) => {
  await page.goto('/');
  await page.locator('#promo-input').fill('SAVE20');
  await page.locator('.btn:nth-of-type(1)').click();
  // Intentionally broken fixed sleep demonstrating race condition before healing:
  await page.waitForTimeout(100);
  const renderedTotal = await page.locator('[data-testid="final-total"]').textContent();
  expect(renderedTotal).toBe('$32.00');
});
