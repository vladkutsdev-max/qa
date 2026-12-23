---
name: ecommerce-magento-qa
description: >-
  Test Magento 2 / Adobe Commerce and complex e-commerce storefronts across catalog
  pricing, cart/quote rules, guest-to-customer merge, GraphQL/webapi.xml contracts,
  inventory reservations, and payment webhooks. Use when auditing Magento or retail checkouts.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.2.0"
---

# E-Commerce & Magento 2 QA

Verify high-risk storefront, pricing, GraphQL/REST (`webapi.xml`), and checkout invariants.

## Domain Context (Hydrate Per Project)
- **Storefront & API Routes:** `{{SAMPLE_ROUTES}}`
- **Catalog / Checkout Entities:** `{{CRITICAL_ENTITIES}}`

## Critical Test Scenarios

1. **Cart, Guest Merge & Pricing Rules**
   - Add configurable/bundle SKUs as guest, log in, and confirm cart merge preserves quantities, tax, and coupon eligibility without duplicating lines.
   - Verify stacking limits, expired coupons, minimum spend thresholds, and currency rounding.
2. **Checkout & Inventory Reservation (MSI)**
   - Test last-item-in-stock concurrent checkout so overselling is rejected cleanly before capture.
3. **Payment Provider Redirects & Webhooks**
   - Simulate user closing the tab after 3DS/payment capture; verify asynchronous webhook reconciles order status idempotently.
4. **GraphQL & `webapi.xml` ACL**
   - Verify guest tokens cannot query customer orders, admin REST endpoints, or manipulate `grand_total` / `price` fields.
