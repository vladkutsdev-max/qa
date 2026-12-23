import AxeBuilder from '@axe-core/playwright';
import { expect, test } from './fixtures/base.fixture';

test.describe('Landing Page Smoke @smoke', () => {
  test('renders main landmark with zero critical accessibility issues', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('main')).toBeVisible();

    const accessibilityScan = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();

    const criticalViolations = accessibilityScan.violations.filter(
      (v) => v.impact === 'critical' || v.impact === 'serious'
    );
    expect(criticalViolations).toEqual([]);
  });
});
