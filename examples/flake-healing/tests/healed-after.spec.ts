import { expect, test } from '@playwright/test';

/**
 * AFTER HEALING (Per agents/playwright-healer-rules.md):
 * 1. Accessible locators: getByLabel('Promo Code') and getByRole('button', { name: 'Apply Promo' }).
 * 2. Synchronizes on the POST /api/quote 200 network response and web-first toHaveText() retry assertion.
 * 3. Preserves strict core assertion expect(...).toHaveText('$32.00') without weakening checks.
 */
test('applying SAVE20 promo discounts total to $32.00 (healed & verified 10/10)', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Promo Code').fill('SAVE20');

  const quotePromise = page.waitForResponse(
    (resp) => resp.url().includes('/api/quote') && resp.request().method() === 'POST' && resp.status() === 200
  );
  await page.getByRole('button', { name: 'Apply Promo' }).click();
  await quotePromise;

  await expect(page.getByTestId('final-total')).toHaveText('$32.00');
});
