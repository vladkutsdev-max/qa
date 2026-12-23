---
name: booking-concurrency-qa
description: >-
  Test ticket booking, seat-map selection, and reservation flows in Angular/React SPAs
  for concurrent seat locks, hold-timer expiration races, double-booking prevention,
  venue timezones, and cancellation/refund rules. Use when testing ticketing or scheduling apps.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.2.0"
---

# Ticket Booking & Reservation Concurrency QA

Catch race conditions, stale seat maps, timezone mismatches, and double-charge bugs in reservation platforms.

## Domain Context (Hydrate Per Project)
- **Booking Routes & SPAs:** `{{SAMPLE_ROUTES}}`
- **Hold / Lock State Rules:** `{{STATE_MACHINES}}`

## High-Risk Test Matrix

1. **Concurrent Seat Lock Race**
   - Two parallel sessions attempt to reserve the same seat/slot simultaneously; verify exactly one succeeds and the second receives a clean conflict update (`409`) with live seat-map refresh.
2. **Hold Timer Expiration Mid-Checkout**
   - Let the reservation hold TTL expire on the payment confirmation screen, then submit payment; verify payment is blocked or automatically voided/refunded without issuing an orphan ticket.
3. **Venue Timezone vs Browser Timezone**
   - Verify event start times, booking cutoffs, and DST transitions display in the **venue's timezone** (or clearly labeled local timezone) regardless of CI/browser timezone.
4. **Partial Cancellation & Promo Edge Cases**
   - Cancel 1 of 3 seats, test fee rounding, and verify released seats immediately become available again.
