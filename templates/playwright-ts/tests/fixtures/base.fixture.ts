import { test as base, expect } from '@playwright/test';

/**
 * Shared fixture that records uncaught page errors and unexpected console errors
 * so silent runtime failures fail the test instead of passing unnoticed.
 */
const ALLOWED_CONSOLE_PATTERNS: RegExp[] = [];

export const test = base.extend({
  page: async ({ page }, use) => {
    const pageErrors: string[] = [];
    const consoleErrors: string[] = [];

    page.on('pageerror', (err) => {
      pageErrors.push(err.message);
    });

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        const text = msg.text();
        const ignored = ALLOWED_CONSOLE_PATTERNS.some((pattern) => pattern.test(text));
        if (!ignored) {
          consoleErrors.push(text);
        }
      }
    });

    await use(page);

    expect(pageErrors, `Uncaught page errors detected:\n${pageErrors.join('\n')}`).toEqual([]);
    expect(consoleErrors, `Console errors detected:\n${consoleErrors.join('\n')}`).toEqual([]);
  },
});

export { expect };
