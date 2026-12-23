# Test Case Design — SauceDemo Checkout & Access Control

Structured black-box test design artifacts covering equivalence partitions, boundary values, decision logic, and state transitions.

## 1. Equivalence Partitioning & Boundary Value Analysis (BVA)

### Cart Item Count (`standard_user` catalog = 6 distinct SKUs)

| Partition / Boundary | Input Action | Expected Cart Badge | Checkout Allowed? | Automated Coverage |
| :--- | :--- | :--- | :--- | :--- |
| Empty (`0`) | Fresh login, remove only item | Badge hidden (`0` in DOM) | Navigates to empty Step 1 | [`catalog-and-cart.spec.ts`](tests/catalog-and-cart.spec.ts) |
| Minimum non-empty (`1`) | Add `Sauce Labs Backpack` | `1` | Yes (`$29.99 + $2.40 = $32.39`) | [`checkout.spec.ts`](tests/checkout.spec.ts) |
| Multi-item (`2`) | Add `Backpack` + `Bike Light`, remove 1 | `2 -> 1` | Yes (`$39.98 + $3.20 = $43.18`) | [`catalog-and-cart.spec.ts`](tests/catalog-and-cart.spec.ts) |
| Maximum catalog (`6`) | Add all 6 available items | `6` | Yes | Covered via BVA extension |

### 8% Sales Tax Rounding Boundary

- **Single item:** `$29.99 * 0.08 = 2.3992` -> rounds up half-even/half-up to **`$2.40`** (`Total: $32.39`).
- **Combined basket:** `($29.99 + $9.99) = $39.98`; `$39.98 * 0.08 = 3.1984` -> rounds up to **`$3.20`** (`Total: $43.18`).
- Both cases catch naïve `Math.floor` (`$2.39` / `$3.19`) or unrounded float drift (`32.3892`) bugs.

### Checkout Step 1 Required Fields

| First Name | Last Name | Postal Code | Expected Outcome |
| :--- | :--- | :--- | :--- |
| `""` (empty) | `""` | `""` | Blocks on `Error: First Name is required` |
| `"Vlad"` (valid) | `""` (empty) | `""` | Blocks on `Error: Last Name is required` |
| `"Vlad"` | `"Kuts"` | `""` (empty) | Blocks on `Error: Postal Code is required` |
| `"Vlad"` | `"Kuts"` | `"01001"` | Transitions to `/checkout-step-two.html` |

---

## 2. Decision Table — Persona & Checkout Submission

| Condition / Rule | R1 | R2 | R3 | R4 | R5 | R6 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Authenticated Session Valid | N | Y | Y | Y | Y | Y |
| User Persona Locked Out | - | Y | N | N | N | N |
| User Persona `problem_user` | - | N | N | Y | N | N |
| User Persona `error_user` | - | N | N | N | Y | N |
| Checkout Form Complete & Valid | - | - | N | Y | Y | Y |
| **Expected Result** | Redirect `/` w/ route error | Stay `/` w/ lockout banner | Stay Step 1 w/ field error | Last Name bug (`BUG-03`) | `Finish` throws TypeError (`BUG-05`) | Order complete confirmation |

---

## 3. State Transition Model

```mermaid
stateDiagram-v2
    [*] --> LoggedOut
    LoggedOut --> Inventory: Valid login
    LoggedOut --> LoggedOut: Locked/invalid creds OR direct URL block
    Inventory --> Cart: Click shopping cart
    Cart --> Inventory: Continue Shopping
    Cart --> CheckoutStep1: Checkout
    CheckoutStep1 --> Cart: Cancel
    CheckoutStep1 --> CheckoutStep2: Continue (valid fields)
    CheckoutStep2 --> Inventory: Cancel (keeps cart)
    CheckoutStep2 --> OrderComplete: Finish (clears cart)
    Inventory --> LoggedOut: Menu -> Logout
```
