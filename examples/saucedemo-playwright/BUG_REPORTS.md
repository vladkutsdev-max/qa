# Bug Reports — SauceDemo Live Defect Log

All defects below were reproduced directly against `https://www.saucedemo.com` in headless Desktop Chrome (`1280x800`), with evidence captured directly from the live DOM and console.

---

<a id="bug-01"></a>
## [BUG-01] `problem_user`: All Catalog Product Images Replaced by Placeholder Photo

- **Severity / Priority:** High / P1 (Customer Trust & Conversion)
- **Persona:** `problem_user`
- **Environment:** Desktop Chrome (`1280x800`), `https://www.saucedemo.com/inventory.html`
- **Regression Spec:** [`tests/known-bugs-quarantine.spec.ts`](tests/known-bugs-quarantine.spec.ts)

### Steps to Reproduce
1. Navigate to `https://www.saucedemo.com`.
2. Sign in with username `problem_user` and demo password `secret_sauce`.
3. Inspect the rendered product cards on `/inventory.html`.

### Expected Result
Each SKU renders its own distinct product photograph matching the card `alt` attribute (e.g., backpack, bike light, t-shirt).

### Actual Result
All 6 product cards point `src` to `/assets/sl-404-Cq1a9k9X.jpg` (`naturalWidth: 600`), rendering the dog placeholder image on every item.

![All six SauceDemo product cards display the same placeholder dog image](./screenshots/bug-01-problem-user-broken-images.png)

---

<a id="bug-02"></a>
## [BUG-02] `problem_user`: Inventory Add/Remove Cart State Silently Breaks on Multiple SKUs

- **Severity / Priority:** High / P1 (Broken Core Shopping Flow)
- **Persona:** `problem_user`
- **Environment:** Desktop Chrome (`1280x800`), `/inventory.html`
- **Regression Spec:** [`tests/known-bugs-quarantine.spec.ts`](tests/known-bugs-quarantine.spec.ts)

### Steps to Reproduce
1. Sign in as `problem_user` (`secret_sauce`).
2. Add **Sauce Labs Backpack** (`[data-test="add-to-cart-sauce-labs-backpack"]`) — badge updates to `1` and CTA flips to **Remove**.
3. Click **Remove** on **Sauce Labs Backpack** directly from `/inventory.html`.
4. Click **Add to cart** on **Sauce Labs Bolt T-Shirt**.

### Expected Result
Backpack leaves the cart (`badge = 0`, button reverts to **Add to cart**); Bolt T-Shirt enters the cart (`badge = 1`, button flips to **Remove**).

### Actual Result
Clicking **Remove** on Backpack is a silent no-op (`remove-sauce-labs-backpack` count remains `1`), and clicking **Add to cart** on Bolt T-Shirt fails to add the SKU (`remove-sauce-labs-bolt-t-shirt` count remains `0`).

---

<a id="bug-03"></a>
## [BUG-03] `problem_user`: Last Name Input Overwrites First Name, Permanently Blocking Checkout

- **Severity / Priority:** Critical / P0 (Checkout Blocker — Revenue Loss)
- **Persona:** `problem_user`
- **Environment:** Desktop Chrome (`1280x800`), `/checkout-step-one.html`
- **Regression Spec:** [`tests/known-bugs-quarantine.spec.ts`](tests/known-bugs-quarantine.spec.ts)

### Steps to Reproduce
1. Sign in as `problem_user`.
2. Add **Sauce Labs Backpack** to the cart and click **Checkout**.
3. Fill `First Name` with `Alice`.
4. Fill `Last Name` with `Smith` and `Zip/Postal Code` with `90210`.
5. Click **Continue**.

### Expected Result
`First Name` stays `Alice`, `Last Name` holds `Smith`, and checkout proceeds to `/checkout-step-two.html`.

### Actual Result
Typing in `Last Name` updates the `First Name` input (`"Smith"`) while leaving `Last Name` empty (`""`), preventing form submission with `Error: Last Name is required`.

![Last Name input overwrote First Name leaving Last Name blank with validation error](./screenshots/bug-02-problem-user-lastname-overwrites-firstname.png)

---

<a id="bug-04"></a>
## [BUG-04] `visual_user`: Shopping Cart Icon Overlaps Sort Control & Prices Drift

- **Severity / Priority:** Medium / P2 (Visual / Layout Regression + Price Integrity)
- **Persona:** `visual_user`
- **Environment:** Desktop Chrome (`1280x800`), `/inventory.html`

### Steps to Reproduce
1. Sign in as `visual_user` (`secret_sauce`).
2. Inspect the top navigation bar, catalog titles, and product prices on `/inventory.html`.

### Expected Result
The shopping cart icon stays right-aligned in the top navigation bar, product card headings align consistently, and prices match catalog pricing (`$29.99`, `$9.99`, `$15.99`, `$49.99`).

### Actual Result
- Cart icon (`x=1034, y=39`) drops downward and collides with the top border of the **Name (A to Z)** sort `<select>`.
- **Sauce Labs Bolt T-Shirt** and **Sauce Labs Fleece Jacket** titles shift off-alignment.
- **Sauce Labs Backpack** shows placeholder photo `sl-404` and drifted prices (`$54.06`, `$30.01`, `$81.54`, `$29.67`).

![Shopping cart icon colliding with sort control and drifted pricing in visual_user](./screenshots/bug-03-visual-user-misaligned-cart-and-cta.png)

---

<a id="bug-05"></a>
## [BUG-05] `error_user`: Clicking Finish Throws Uncaught `TypeError` and Silently Aborts Order Completion

- **Severity / Priority:** Critical / P0 (Silent Checkout Failure)
- **Persona:** `error_user`
- **Environment:** Desktop Chrome (`1280x800`), `/checkout-step-two.html`
- **Regression Spec:** [`tests/known-bugs-quarantine.spec.ts`](tests/known-bugs-quarantine.spec.ts)

### Steps to Reproduce
1. Sign in as `error_user` (`secret_sauce`).
2. Add **Sauce Labs Backpack** to the cart, open Cart, click **Checkout**.
3. Enter `Vlad`, `Kuts`, `01001` and click **Continue**.
4. On `/checkout-step-two.html`, click **Finish** while monitoring console / `pageerror`.

### Expected Result
User completes checkout cleanly and lands on `/checkout-complete.html` (`Thank you for your order!`).

### Actual Result
Clicking **Finish** fails silently in the UI—browser remains on `/checkout-step-two.html` with zero error feedback to the customer—while two uncaught runtime exceptions fire:
1. `Cannot read properties of undefined (reading 'value')`
2. `sl.cesetRart is not a function`

![Checkout overview stays stuck after Finish throws uncaught runtime TypeError](./screenshots/bug-04-error-user-finish-button-noop.png)
