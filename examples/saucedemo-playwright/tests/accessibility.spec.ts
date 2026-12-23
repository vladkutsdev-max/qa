import AxeBuilder from '@axe-core/playwright';
import { expect, test } from './fixtures/base.fixture';

const DEMO_PASSWORD = process.env.SAUCE_PASSWORD || 'secret_sauce';

test.describe('Accessibility & Keyboard Navigation', () => {
  test('login screen passes critical/serious WCAG 2.1 checks and supports keyboard tab order @a11y', async ({
    page,
    loginPage,
  }) => {
    await loginPage.goto();

    await page.keyboard.press('Tab');
    await expect(loginPage.usernameInput).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(loginPage.passwordInput).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(loginPage.loginButton).toBeFocused();

    const scan = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
      .analyze();

    const blockingViolations = scan.violations.filter((v) => v.impact === 'critical' || v.impact === 'serious');
    expect(blockingViolations, JSON.stringify(blockingViolations, null, 2)).toEqual([]);
  });

  test('authenticated inventory and checkout overview have zero critical/serious accessibility violations @a11y', async ({
    page,
    loginPage,
    inventoryPage,
    cartPage,
    checkoutPage,
  }) => {
    await loginPage.goto();
    await loginPage.login('standard_user', DEMO_PASSWORD);
    await inventoryPage.expectLoaded();

    const inventoryScan = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();
    const blockingInventory = inventoryScan.violations.filter(
      (v) => v.impact === 'critical' || v.impact === 'serious'
    );
    expect(blockingInventory, JSON.stringify(blockingInventory, null, 2)).toEqual([]);

    await inventoryPage.addItem('sauce-labs-backpack');
    await inventoryPage.openCart();
    await cartPage.proceedToCheckout();
    await checkoutPage.fillInformation('Vlad', 'Kuts', '01001');
    await checkoutPage.submitInformation();
    await expect(page).toHaveURL(/\/checkout-step-two\.html$/);

    const overviewScan = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();
    const blockingOverview = overviewScan.violations.filter(
      (v) => v.impact === 'critical' || v.impact === 'serious'
    );
    expect(blockingOverview, JSON.stringify(blockingOverview, null, 2)).toEqual([]);
  });
});
