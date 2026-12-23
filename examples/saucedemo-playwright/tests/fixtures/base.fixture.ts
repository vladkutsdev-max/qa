import { test as base, expect } from '@playwright/test';
import { CartPage, CheckoutPage } from '../pages/CartAndCheckoutPages';
import { InventoryPage } from '../pages/InventoryPage';
import { LoginPage } from '../pages/LoginPage';

type SauceFixtures = {
  loginPage: LoginPage;
  inventoryPage: InventoryPage;
  cartPage: CartPage;
  checkoutPage: CheckoutPage;
};

/**
 * Shared fixture recording uncaught runtime errors and console errors.
 * Tests tagged with "@known-bug" opt in via testInfo annotation/title check
 * when asserting against deliberate defect personas like error_user.
 */
const ALLOWED_CONSOLE_PATTERNS: RegExp[] = [/Permissions policy violation: unload is not allowed/i];

export const test = base.extend<SauceFixtures>({
  page: async ({ page }, use, testInfo) => {
    const pageErrors: string[] = [];
    const consoleErrors: string[] = [];
    const ignoreKnownErrorPersona = testInfo.tags.includes('@known-bug') || testInfo.title.includes('@known-bug');

    // Prevent SauceDemo's third-party backtrace.io telemetry (which returns 401 externally)
    // from polluting first-party console error assertions.
    await page.route(/backtrace\.io/, (route) => route.fulfill({ status: 204, body: '' }));

    page.on('pageerror', (err) => {
      pageErrors.push(err.message);
    });

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        const text = msg.text();
        const url = msg.location()?.url || '';
        const isSpaSubpath404 =
          text.includes('status of 404') &&
          /^https:\/\/www\.saucedemo\.com\/(inventory|cart)\.html(?:\?|$)/.test(url);
        const ignored = isSpaSubpath404 || ALLOWED_CONSOLE_PATTERNS.some((pattern) => pattern.test(text));
        if (!ignored) {
          consoleErrors.push(`${text}${url ? ` (${url})` : ''}`);
        }
      }
    });

    await use(page);

    if (!ignoreKnownErrorPersona) {
      expect(pageErrors, `Uncaught page errors detected:\n${pageErrors.join('\n')}`).toEqual([]);
      expect(consoleErrors, `Console errors detected:\n${consoleErrors.join('\n')}`).toEqual([]);
    }
  },
  loginPage: async ({ page }, use) => {
    await use(new LoginPage(page));
  },
  inventoryPage: async ({ page }, use) => {
    await use(new InventoryPage(page));
  },
  cartPage: async ({ page }, use) => {
    await use(new CartPage(page));
  },
  checkoutPage: async ({ page }, use) => {
    await use(new CheckoutPage(page));
  },
});

export { expect };
