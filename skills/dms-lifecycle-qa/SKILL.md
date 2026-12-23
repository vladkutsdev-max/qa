---
name: dms-lifecycle-qa
description: >-
  Verify Dealership Management System (DMS) and auto-repair shop full-cycle workflows:
  appointment booking, VIN check-in, multi-point inspection, customer estimate approval,
  parts allocation, bay scheduling, invoicing, and payment/delivery. Use when testing DMS
  or multi-role service order lifecycles.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.2.0"
---

# Auto-Repair & DMS Full-Cycle QA

Validate end-to-end state transitions across Customer, Service Advisor, Technician, Parts Counter, and Cashier roles.

## Domain Context (Hydrate Per Project)
- **Lifecycle State Machine:** `{{STATE_MACHINES}}`
- **Core Entities (RO / VIN / Parts):** `{{CRITICAL_ENTITIES}}`

## Full-Cycle Verification Gates

1. **Multi-Role State Machine & Guarded Transitions**
   - Verify invalid jumps (e.g., invoicing before estimate approval or closed RO mutation without reopen permission) return `409`/`403`.
2. **Customer Estimate Approval & Mid-Repair Revisions**
   - Test partial line-item approval (customer approves brake pads, declines alignment), additional findings (`add-on line`), and tax/labor-rate recalculation.
3. **Parts Inventory & Backorder Edge Cases**
   - Confirm parts reservation decrements stock atomically when assigned to an RO, releases stock on cancel/decline, and handles backordered parts gracefully.
4. **VIN, Odometer & Split-Billing**
   - Validate 17-char VIN check-digit handling, non-decreasing odometer checks, and warranty vs customer-pay split invoices.
