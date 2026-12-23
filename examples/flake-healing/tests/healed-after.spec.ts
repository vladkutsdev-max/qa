import { expect, test } from '@playwright/test';
import crypto from 'node:crypto';

/**
 * AFTER HEALING (Per agents/playwright-healer-rules.md):
 * 1. Class 1: Accessible locators + waitForResponse('/api/quote') + web-first toHaveText('$32.00').
 * 2. Class 2: Wait for post-hydration readiness (toHaveText('Ready') / toBeEnabled()) before click.
 * 3. Class 3: Isolate test state via unique session ID per test invocation so --repeat-each passes 100%.
 */
test('Class 1 - async quote waits on POST /api/quote and preserves exact $32.00 check', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Promo Code').fill('SAVE20');

  const quotePromise = page.waitForResponse(
    (resp) => resp.url().includes('/api/quote') && resp.request().method() === 'POST' && resp.status() === 200
  );
  await page.getByRole('button', { name: 'Apply Promo' }).click();
  await quotePromise;

  await expect(page.getByTestId('final-total')).toHaveText('$32.00');
});

test('Class 2 - hydration button waits for Ready state before clicking Confirm Shipping', async ({ page }) => {
  await page.goto('/');
  const confirmButton = page.getByRole('button', { name: 'Confirm Shipping' });
  await expect(page.getByTestId('shipping-status')).toHaveText('Ready');
  await expect(confirmButton).toBeEnabled();
  await confirmButton.click();
  await expect(page.getByTestId('shipping-status')).toHaveText('Confirmed');
});

test('Class 3 - isolated session ID guarantees deterministic basket count across repeats', async ({ page }) => {
  const sid = crypto.randomUUID();
  await page.goto(`/?sid=${sid}`);
  await expect(page.getByTestId('basket-count')).toHaveText('0');

  const postDone = page.waitForResponse(
    (resp) => resp.url().includes(`/api/basket?sid=${sid}`) && resp.request().method() === 'POST'
  );
  await page.getByRole('button', { name: 'Add Item To Basket' }).click();
  await postDone;
  await expect(page.getByTestId('basket-count')).toHaveText('1');
});
