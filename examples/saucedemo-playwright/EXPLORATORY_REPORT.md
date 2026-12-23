# Exploratory Testing Session Report (SBTM)

## Session Metadata

| Field | Value |
| :--- | :--- |
| **Charter** | Explore catalog integrity, cart mutations, visual layout, and checkout completion across non-standard SauceDemo personas (`problem_user`, `visual_user`, `error_user`) |
| **Target** | `https://www.saucedemo.com` (Desktop Chrome 1280x800, headless & interactive DOM probe) |
| **Duration / Timebox** | 45 minutes (~75% exploration/repro, ~15% documentation, ~10% regression verification) |
| **Scope Covered** | Login, Inventory catalog & sorting, Inventory Add/Remove buttons, Checkout Steps 1–2, Console & `pageerror` telemetry |

---

## Areas Explored & Findings

### 1. `problem_user` — Catalog & Checkout Integrity
- **Catalog images:** All 6 items render the exact same placeholder file (`/assets/sl-404-Cq1a9k9X.jpg`) despite different `alt` attributes (`NaturalWidth: 600` dog image). Logged as **BUG-01**.
- **Add / Remove toggles:** Clicking `Remove` on `Sauce Labs Backpack` from the inventory page does not revert state (`remove-sauce-labs-backpack` button remains visible, cart stays at `1`). Clicking `Add to cart` on `Sauce Labs Bolt T-Shirt` leaves `remove-sauce-labs-bolt-t-shirt` missing (`count = 0`). Logged as **BUG-02**.
- **Catalog sorting:** Selecting `Price (low to high)` renders `[$29.99, $9.99, $15.99, $49.99, $7.99, $15.99]` — completely unsorted.
- **Checkout form input binding:** Typing `"Alice"` into `First Name` followed by `"Smith"` into `Last Name` overwrites `First Name` with `"Smith"` and leaves `Last Name` empty, triggering `Error: Last Name is required`. Logged as **BUG-03**.

### 2. `visual_user` — Header Alignment & Dynamic Pricing Drift
- **Header layout regression:** The shopping cart icon (`x=1034, y=39`) drops out of the top header bar and overlaps the sort `<select>` container border.
- **Card typography & imagery:** Product titles on Bolt T-Shirt and Fleece Jacket shift off-grid (`text-align` defect), Sauce Labs Backpack displays the `sl-404` placeholder image, and item prices display drifted values (`$54.06`, `$81.54`, `$29.67`). Logged as **BUG-04**.

### 3. `error_user` — Checkout Completion Failure
- Users can add Backpack, fill Shipping Info, and reach `/checkout-step-two.html` showing `Total: $32.39`.
- Clicking **Finish** fails silently in the UI (no user-facing alert banner) while emitting two uncaught runtime exceptions in console:
  1. `Cannot read properties of undefined (reading 'value')`
  2. `sl.cesetRart is not a function`
- Browser stays stuck on `/checkout-step-two.html` with item unpurchased. Logged as **BUG-05**.

---

## Explicitly Not Tested in This Timebox (Next Charter Candidates)

1. Mobile touch viewports (`375x812` / `iPhone 13` orientation flips) and burger-menu keyboard focus trap.
2. Client-side storage tampering (`session-username` cookie modification / replay after logout).
3. Slow 3G network throttling behavior on initial JS bundle hydration and image lazy loading.
