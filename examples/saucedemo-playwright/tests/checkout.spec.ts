import { expect, test } from './fixtures/base.fixture';

const DEMO_PASSWORD = process.env.SAUCE_PASSWORD || 'secret_sauce';

test.describe('Checkout Flow & Price Calculation', () => {
  test.beforeEach(async ({ loginPage, inventoryPage }) => {
    await loginPage.goto();
    await loginPage.login('standard_user', DEMO_PASSWORD);
    await inventoryPage.expectLoaded();
  });

  test('single-item checkout verifies subtotal, 8% tax, final total, and confirmation @smoke', async ({
    inventoryPage,
    cartPage,
    checkoutPage,
  }) => {
    await inventoryPage.addItem('sauce-labs-backpack');
    await inventoryPage.openCart();
    await cartPage.proceedToCheckout();

    await checkoutPage.fillInformation('Vlad', 'Kuts', '01001');
    await checkoutPage.submitInformation();

    const totals = await checkoutPage.readTotals();
    expect(totals.subtotal).toBeCloseTo(29.99, 2);
    expect(totals.tax).toBeCloseTo(2.4, 2);
    expect(totals.total).toBeCloseTo(32.39, 2);

    await checkoutPage.finishOrder();
    await checkoutPage.expectComplete();
    await inventoryPage.expectCartCount(0);
  });

  test('multi-item checkout verifies combined subtotal and rounded tax calculation', async ({
    inventoryPage,
    cartPage,
    checkoutPage,
  }) => {
    await inventoryPage.addItem('sauce-labs-backpack');
    await inventoryPage.addItem('sauce-labs-bike-light');
    await inventoryPage.openCart();
    await cartPage.proceedToCheckout();

    await checkoutPage.fillInformation('Ada', 'Lovelace', '10001');
    await checkoutPage.submitInformation();

    const totals = await checkoutPage.readTotals();
    expect(totals.subtotal).toBeCloseTo(39.98, 2);
    expect(totals.tax).toBeCloseTo(3.2, 2);
    expect(totals.total).toBeCloseTo(43.18, 2);
  });

  test('required field validation enforces First Name, Last Name, and Postal Code @smoke', async ({
    inventoryPage,
    cartPage,
    checkoutPage,
  }) => {
    await inventoryPage.addItem('sauce-labs-backpack');
    await inventoryPage.openCart();
    await cartPage.proceedToCheckout();

    await checkoutPage.submitInformation();
    await checkoutPage.expectStepOneError('First Name is required');

    await checkoutPage.fillInformation('Vlad', '', '');
    await checkoutPage.submitInformation();
    await checkoutPage.expectStepOneError('Last Name is required');

    await checkoutPage.fillInformation('Vlad', 'Kuts', '');
    await checkoutPage.submitInformation();
    await checkoutPage.expectStepOneError('Postal Code is required');
    await expect(checkoutPage.firstNameInput).toHaveValue('Vlad');
  });

  test('canceling checkout returns cleanly without dropping cart items', async ({
    inventoryPage,
    cartPage,
    checkoutPage,
  }) => {
    await inventoryPage.addItem('sauce-labs-bolt-t-shirt');
    await inventoryPage.openCart();
    await cartPage.proceedToCheckout();

    await checkoutPage.cancelButton.click();
    await expect(checkoutPage.page).toHaveURL(/\/cart\.html$/);
    await cartPage.expectItemNames(['Sauce Labs Bolt T-Shirt']);

    await cartPage.proceedToCheckout();
    await checkoutPage.fillInformation('Vlad', 'Kuts', '01001');
    await checkoutPage.submitInformation();
    await expect(checkoutPage.page).toHaveURL(/\/checkout-step-two\.html$/);

    await checkoutPage.cancelButton.click();
    await expect(checkoutPage.page).toHaveURL(/\/inventory\.html$/);
    await inventoryPage.expectCartCount(1);
  });
});
