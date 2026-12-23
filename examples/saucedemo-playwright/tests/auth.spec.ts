import { expect, test } from './fixtures/base.fixture';

const DEMO_PASSWORD = process.env.SAUCE_PASSWORD || 'secret_sauce';

test.describe('Authentication & Session Guard', () => {
  test('standard_user signs in and sees complete product catalog @smoke', async ({ loginPage, inventoryPage }) => {
    await loginPage.goto();
    await loginPage.login('standard_user', DEMO_PASSWORD);
    await inventoryPage.expectLoaded(6);

    const brokenImageAlts = await inventoryPage.page.locator('[data-test="inventory-item"] img').evaluateAll((imgs) =>
      imgs
        .filter((img) => {
          const el = img as HTMLImageElement;
          return (el.getAttribute('src') || '').includes('sl-404') || el.naturalWidth === 0;
        })
        .map((img) => img.getAttribute('alt'))
    );
    expect(brokenImageAlts).toEqual([]);
  });

  test('locked_out_user receives explicit lockout banner and stays on login page @smoke', async ({ loginPage }) => {
    await loginPage.goto();
    await loginPage.login('locked_out_user', DEMO_PASSWORD);

    await expect(loginPage.page).toHaveURL(/\/$/);
    await loginPage.expectErrorMessage('Sorry, this user has been locked out.');
  });

  test('empty and invalid credentials display field-specific validation alerts', async ({ loginPage }) => {
    await loginPage.goto();

    await loginPage.login('', DEMO_PASSWORD);
    await loginPage.expectErrorMessage('Username is required');

    await loginPage.login('standard_user', '');
    await loginPage.expectErrorMessage('Password is required');

    await loginPage.login('standard_user', 'wrong_password');
    await loginPage.expectErrorMessage('Username and password do not match any user in this service');
  });

  test('unauthenticated route access is denied and logout invalidates session', async ({
    page,
    loginPage,
    inventoryPage,
  }) => {
    await page.goto('/inventory.html');
    await expect(page).toHaveURL(/\/$/);
    await loginPage.expectErrorMessage("You can only access '/inventory.html' when you are logged in.");

    await loginPage.login('standard_user', DEMO_PASSWORD);
    await inventoryPage.expectLoaded();
    await inventoryPage.logout();

    await page.goto('/cart.html');
    await expect(page).toHaveURL(/\/$/);
    await loginPage.expectErrorMessage("You can only access '/cart.html' when you are logged in.");
  });
});
