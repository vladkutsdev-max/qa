# High-Risk QA Edge Cases Catalog

A reference list of the bug patterns most frequently missed during development and happy-path testing.

## 1. Authentication, Sessions & Authorization (RBAC / IDOR)
- **Object-level access (IDOR):** User A requests `/api/orders/<userB_order_id>` or mutates a child resource via guessed/sequential UUID or integer ID.
- **401 vs 403 vs 404 consistency:** Unauthenticated returns `401`; authenticated without permission returns `403` (or `404` when hiding resource existence) without leaking internal stack traces or object data.
- **Role downgrade / revocation:** User's session/JWT still works after admin revokes role or disables account until token expires.
- **Token in URL / Referer leak:** Password reset tokens, magic links, or API keys placed in query params instead of headers/POST bodies.

## 2. Payments, Counters & Concurrency
- **Double-submit / rapid click:** Clicking "Pay", "Submit", or "Redeem" twice within 100ms creates two charges or consumes two coupons.
- **Idempotency key reuse:** Replaying the same request with an identical payload vs a *different* payload under the same `Idempotency-Key`.
- **Precision & rounding:** Floating-point drift (`0.1 + 0.2`), zero-decimal currencies (JPY, KRW), negative quantities, discount > subtotal, partial refunds exceeding captured total.
- **Webhook ordering & duplicates:** `payment_succeeded` arrives before `checkout_created`, or arrives twice, or arrives with stale signature.

## 3. Dates, Timezones & Internationalization (i18n)
- **UTC vs local browser timezone:** Date-only picker (`2026-03-08`) shifted backward by a day when converted to UTC midnight (`T00:00:00Z` -> `Mar 7 16:00 PST`).
- **DST transitions & leap days:** Scheduling across 23-hour / 25-hour DST days, `Feb 29`, and `Dec 31 -> Jan 1` week-year boundaries.
- **Unicode & RTL:** Accented characters, CJK, emoji/surrogate pairs (`👨‍👩‍👧‍👦`), RTL layout (`ar`, `he`) breaking flexbox/icons, long German/Finnish strings overflowing fixed-width buttons.

## 4. Pagination, Search & Filtering
- **Boundary pages:** `page=0`, `page=-1`, `limit=0`, `limit=100000`, requesting past the final page.
- **Unstable sort during cursor/offset pagination:** Ties in `created_at` causing items to disappear or repeat across pages.
- **Special characters in search:** `%`, `_`, `\`, `'`, `"`, `+`, `#`, leading/trailing whitespace, empty query.

## 5. File Uploads & External Integrations
- **Spoofed extension vs MIME/magic bytes:** `.exe` renamed to `.png`; oversized payloads exceeding reverse-proxy body limit (`413`).
- **Filename hazards:** Path traversal (`../../etc/passwd`), spaces, Unicode filenames, duplicate filenames overwriting prior uploads.
- **Slow / timeout / 429 upstream:** Third-party API hangs for 30s or returns `429 Too Many Requests`—does the UI lock up or recover gracefully?
