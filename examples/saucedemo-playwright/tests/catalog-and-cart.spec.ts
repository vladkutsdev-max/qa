import { expect, test } from './fixtures/base.fixture';

const DEMO_PASSWORD = process.env.SAUCE_PASSWORD || 'secret_sauce';

test.describe('Catalog Sorting & Cart State', () => {
  test.beforeEach(async ({ loginPage, inventoryPage }) => {
    await loginPage.goto();
    await loginPage.login('standard_user', DEMO_PASSWORD);
    await inventoryPage.expectLoaded();
  });

  test('adding two items and removing one updates cart badge and contents @smoke', async ({
    inventoryPage,
    cartPage,
  }) => {
    await inventoryPage.addItem('sauce-labs-backpack');
    await inventoryPage.addItem('sauce-labs-bike-light');
    await inventoryPage.expectCartCount(2);

    await inventoryPage.openCart();
    await cartPage.expectItemNames(['Sauce Labs Backpack', 'Sauce Labs Bike Light']);

    await cartPage.removeItem('sauce-labs-backpack');
    await inventoryPage.expectCartCount(1);
    await cartPage.expectItemNames(['Sauce Labs Bike Light']);
  });

  test('catalog sorting orders products alphabetically and by numeric price', async ({ inventoryPage }) => {
    const namesAz = await inventoryPage.getVisibleNames();
    expect(namesAz).toEqual([...namesAz].sort((a, b) => a.localeCompare(b)));

    await inventoryPage.sortBy('za');
    const namesZa = await inventoryPage.getVisibleNames();
    expect(namesZa).toEqual([...namesAz].sort((a, b) => b.localeCompare(a)));

    await inventoryPage.sortBy('lohi');
    const pricesLoHi = await inventoryPage.getVisiblePrices();
    expect(pricesLoHi).toEqual([...pricesLoHi].sort((a, b) => a - b));

    await inventoryPage.sortBy('hilo');
    const pricesHiLo = await inventoryPage.getVisiblePrices();
    expect(pricesHiLo).toEqual([...pricesHiLo].sort((a, b) => b - a));
  });

  test('cart items survive reload and continue-shopping round-trip', async ({ inventoryPage, cartPage }) => {
    await inventoryPage.addItem('sauce-labs-fleece-jacket');
    await inventoryPage.openCart();
    await cartPage.expectItemNames(['Sauce Labs Fleece Jacket']);

    await cartPage.page.reload();
    await cartPage.expectItemNames(['Sauce Labs Fleece Jacket']);
    await inventoryPage.expectCartCount(1);

    await cartPage.continueShopping();
    await expect(inventoryPage.page.getByTestId('remove-sauce-labs-fleece-jacket')).toBeVisible();
  });

  test('product detail page add/remove stays synchronized with inventory grid', async ({
    page,
    inventoryPage,
  }) => {
    await inventoryPage.openItemDetails('Sauce Labs Onesie');
    await page.getByTestId('add-to-cart').click();
    await inventoryPage.expectCartCount(1);

    await page.getByTestId('back-to-products').click();
    await inventoryPage.expectLoaded();
    await expect(page.getByTestId('remove-sauce-labs-onesie')).toBeVisible();
  });
});
