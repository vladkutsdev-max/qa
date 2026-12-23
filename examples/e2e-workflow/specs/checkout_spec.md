# Checkout API Specification (`specs/checkout_spec.md`)

## Functional Requirements
- **REQ-001 (Authentication & UI Shell):** Every `/api/orders*` call must present a valid Bearer token (`401` on missing/unknown token). `GET /` exposes an accessible checkout form (`Place Order`).
- **REQ-002 (Input Boundary Enforcement):** `quantity` must be an integer `1..20`, `item_sku` must exist in the catalog, and unknown `promo_code` values must return `400 Bad Request` without inserting DB rows.
- **REQ-003 (Exact Discount, Tax & DB Persistence):** `VIP10` applies 10% off **pre-tax**, rounded half-up to integer cents. Sales tax (8.00%) applies to the discounted subtotal using `Decimal ROUND_HALF_UP`, and the persisted row in `orders.db` must enforce `total_cents = subtotal_cents + tax_cents`.
- **REQ-004 (Tenant Ownership Guard):** `GET /api/orders/{order_id}` must verify `order.user_id == actor.id` and return `403 Forbidden` (not `200` and not `404`) when queried by a different authenticated user.

## Ambiguities Flagged & Resolved During AI Requirement Audit
- **AMB-01 (Discount vs. Tax Order):** Original ticket stated "10% VIP discount and 8% tax" without order of operations -> **Resolved:** Discount applies pre-tax using `ROUND_HALF_UP` to nearest cent (`REQ-003`).
- **AMB-02 (Cross-Tenant Read Status Code):** Unclear whether reading another user's order returns `403` vs `404` -> **Resolved:** Return `403 Forbidden` consistently for authenticated cross-tenant reads (`REQ-004`).
