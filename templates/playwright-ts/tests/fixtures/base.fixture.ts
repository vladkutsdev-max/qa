import { randomBytes } from 'node:crypto';
import { test as base, expect } from '@playwright/test';

/**
 * Shared fixture that:
 * 1. Injects a W3C `traceparent` header on first-party / API requests and records it as a test annotation
 *    so failed tests correlate directly with sanitized HAR captures and backend OpenTelemetry spans.
 * 2. Fails the test if uncaught page errors or unexpected console errors occur.
 */
const ALLOWED_CONSOLE_PATTERNS: RegExp[] = [];

function createTraceparent(): string {
  const traceId = randomBytes(16).toString('hex');
  const spanId = randomBytes(8).toString('hex');
  return `00-${traceId}-${spanId}-01`;
}

function shouldAttachTraceHeader(requestUrl: string, baseURL: string | undefined): boolean {
  try {
    const req = new URL(requestUrl);
    if (req.protocol !== 'http:' && req.protocol !== 'https:') {
      return false;
    }
    if (baseURL) {
      const base = new URL(baseURL);
      if (req.origin === base.origin) {
        return true;
      }
    }
    return req.pathname.startsWith('/api/') || req.hostname === 'localhost' || req.hostname === '127.0.0.1';
  } catch {
    return false;
  }
}

export const test = base.extend({
  page: async ({ page, baseURL }, use, testInfo) => {
    const pageErrors: string[] = [];
    const consoleErrors: string[] = [];
    const traceparent = createTraceparent();

    testInfo.annotations.push({ type: 'traceparent', description: traceparent });

    await page.route('**/*', async (route) => {
      const request = route.request();
      const headers = request.headers();
      if (!headers['traceparent'] && shouldAttachTraceHeader(request.url(), baseURL)) {
        await route.fallback({ headers: { ...headers, traceparent } });
        return;
      }
      await route.fallback();
    });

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
