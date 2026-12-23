# Playwright Locator & Fixture Patterns

## Resilient Locators
```ts
// Prefer semantic role + accessible name
await page.getByRole('button', { name: 'Save changes' }).click();

// Scope within a specific row or dialog rather than using nth() blindly
const row = page.getByRole('row', { name: /Invoice #1042/i });
await row.getByRole('button', { name: 'Download' }).click();
```

## Network + UI Synchronization
```ts
// Wait for the mutation response AND the resulting UI confirmation
const savePromise = page.waitForResponse(
  (res) => res.url().includes('/api/profile') && res.request().method() === 'PATCH'
);
await page.getByRole('button', { name: 'Save' }).click();
const res = await savePromise;
expect(res.ok()).toBeTruthy();
await expect(page.getByRole('status')).toContainText('Profile updated');
```

## Console & Uncaught Error Guard Fixture
Fail tests automatically when an unexpected `pageerror` or `console.error` occurs during a journey, while keeping an explicit allowlist if third-party widgets emit known noise. See `templates/playwright-ts/tests/fixtures/base.fixture.ts` for a ready-to-use implementation.
