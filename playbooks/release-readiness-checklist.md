# Release Readiness Checklist (Go / No-Go)

Run this checklist before tagging a release or enabling a high-risk feature flag in production.

## 1. Functional & Regression Confidence
- [ ] All PR smoke and release regression suites passed on the exact release commit SHA.
- [ ] New failure paths, empty states, and permission boundaries were verified (not just happy paths).
- [ ] Exploratory testing session completed on changed user journeys with findings triaged.
- [ ] Zero open **Blocker / P0** or **Critical / P1** bugs; any accepted P2/P3 has an explicit sign-off and ticket.

## 2. API, Data & Backward Compatibility
- [ ] Database migrations tested on production-like volume and verified **backward-compatible** with the currently running app version during rolling deploy.
- [ ] OpenAPI / GraphQL / event payload changes do not break existing mobile clients or downstream consumers.
- [ ] Idempotency and retry safety verified for payment, webhook, and async job endpoints.

## 3. Security, Privacy & Accessibility
- [ ] Role-based access control (RBAC) and object-level ownership checks verified for every new or modified endpoint.
- [ ] No secrets, tokens, or sensitive PII leaked in browser console, network responses, URLs, or server logs.
- [ ] Automated accessibility scan (`axe-core`) + keyboard navigation check passed on updated UI flows.

## 4. Operational Readiness & Rollback
- [ ] Feature flag / kill switch verified (behavior tested both **ON** and **OFF**).
- [ ] Rollback procedure documented and safe (no irreversible destructive migration without fallback).
- [ ] Logs, error tracking, and latency/error-rate alerts cover the new endpoints or background workers.
- [ ] Smoke check script/checklist ready for immediate post-deploy verification in production.
