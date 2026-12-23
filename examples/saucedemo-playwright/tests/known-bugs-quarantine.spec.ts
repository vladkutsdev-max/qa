import { expect, test } from './fixtures/base.fixture';

const DEMO_PASSWORD = process.env.SAUCE_PASSWORD || 'secret_sauce';

test.describe('Quarantined Known Defects (Bug Reproducers)', () => {
  test('[BUG-01] problem_user catalog displays distinct product images rather than sl-404 placeholder @known-bug', async ({
    loginPage,
    inventoryPage,
  }) => {
    test.fail(true, 'Tracked in examples/saucedemo-playwright/BUG_REPORTS.md#bug-01');

    await loginPage.goto();
    await loginPage.login('problem_user', DEMO_PASSWORD);
    await inventoryPage.expectLoaded();

    const imageSources = await inventoryPage.page
      .locator('[data-test="inventory-item"] img')
      .evaluateAll((imgs) => imgs.map((img) => img.getAttribute('src') || ''));

    expect(imageSources.every((src) => !src.includes('sl-404'))).toBe(true);
  });

  test('[BUG-02] problem_user can remove Backpack and add Bolt T-Shirt from inventory page @known-bug', async ({
    page,
    loginPage,
    inventoryPage,
  }) => {
    test.fail(true, 'Tracked in examples/saucedemo-playwright/BUG_REPORTS.md#bug-02');

    await loginPage.goto();
    await loginPage.login('problem_user', DEMO_PASSWORD);
    await inventoryPage.expectLoaded();

    await inventoryPage.addItem('sauce-labs-backpack');
    await inventoryPage.removeItem('sauce-labs-backpack');
    await expect(page.getByTestId('add-to-cart-sauce-labs-backpack')).toBeVisible();

    await inventoryPage.addItem('sauce-labs-bolt-t-shirt');
    await expect(page.getByTestId('remove-sauce-labs-bolt-t-shirt')).toBeVisible();
  });

  test('[BUG-03] problem_user preserves First Name input when Last Name is entered during checkout @known-bug', async ({
    loginPage,
    inventoryPage,
    cartPage,
    checkoutPage,
  }) => {
    test.fail(true, 'Tracked in examples/saucedemo-playwright/BUG_REPORTS.md#bug-03');

    await loginPage.goto();
    await loginPage.login('problem_user', DEMO_PASSWORD);
    await inventoryPage.expectLoaded();

    await inventoryPage.addItem('sauce-labs-backpack');
    await inventoryPage.openCart();
    await cartPage.proceedToCheckout();

    await checkoutPage.fillInformation('Alice', 'Smith', '90210');
    await expect(checkoutPage.firstNameInput).toHaveValue('Alice');
    await expect(checkoutPage.lastNameInput).toHaveValue('Smith');
  });

  test('[BUG-05] error_user completes order when clicking Finish without throwing TypeError @known-bug', async ({
    page,
    loginPage,
    inventoryPage,
    cartPage,
    checkoutPage,
  }) => {
    test.fail(true, 'Tracked in examples/saucedemo-playwright/BUG_REPORTS.md#bug-05');

    const uncaughtErrors: string[] = [];
    page.on('pageerror', (err) => uncaughtErrors.push(err.message));

    await loginPage.goto();
    await loginPage.login('error_user', DEMO_PASSWORD);
    await inventoryPage.expectLoaded();

    await inventoryPage.addItem('sauce-labs-backpack');
    await inventoryPage.openCart();
    await cartPage.proceedToCheckout();
    await checkoutPage.fillInformation('Vlad', 'Kuts', '01001');
    await checkoutPage.submitInformation();

    await checkoutPage.finishOrder();
    expect(uncaughtErrors).toEqual([]);
    await checkoutPage.expectComplete();
  });
});
