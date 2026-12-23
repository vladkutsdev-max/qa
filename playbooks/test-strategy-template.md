# Test Strategy (1-Page Template)

> Keep test strategies short enough to read in 5 minutes and specific enough to guide real decisions.

## 1. Overview & Context
* **Feature / Service:** `<Name>`
* **Owner(s):** `<Eng / PM / QA>`
* **Architecture Summary:** `<Web SPA + REST API + Postgres + Async Queue>`
* **Critical Business Flows (Must Never Break):**
  1. `<e.g., User signup, login, password reset>`
  2. `<e.g., Checkout & idempotent payment confirmation>`

## 2. Risk Assessment (Risk = Likelihood x Impact)
| Risk Area | Failure Mode | Impact | Planned Mitigation |
| :--- | :--- | :--- | :--- |
| Auth / RBAC | Horizontal privilege escalation (IDOR) | Critical | API integration tests checking 403 across roles/tenants |
| Concurrency | Double charge on retry/double-click | High | Idempotency-key API test + parallel request check |
| External Webhook | Delayed or duplicate webhook delivery | High | Contract & replay tests with mocked provider payload |
| UI State | Race condition on slow 3G network | Medium | Playwright network-throttled E2E test without fixed sleeps |

## 3. Scope & Test Pyramid
* **Unit / Component (Developer-owned, reviewed by QA):** Business calculations, validators, reducers, UI component states.
* **API / Contract / Integration (Shared):** Schema validation, auth boundaries, error codes, DB persistence, queue consumers.
* **Browser E2E (Lean & High-Signal):** Only critical cross-page journeys and smoke checks on realistic rendered DOM.
* **Non-Functional:**
  * **Performance:** `<k6 smoke thresholds: p95 < 400ms, error rate < 1%>`
  * **Accessibility:** `<axe-core zero critical/serious violations on core flows>`
  * **Security Hygiene:** `<No tokens in URLs/logs, rate limiting on auth endpoints>`
* **Explicitly Out of Scope:** `<e.g., Cross-browser visual pixel diffs on IE11, third-party SaaS internals>`

## 4. Environments & Test Data
* **Target Environments:** Local PR ephemeral / Staging (prod-like seed)
* **Test Data Strategy:** API-seeded ephemeral users/entities per test run (`test+<uuid>@example.test`); zero shared mutable accounts; zero production PII.

## 5. CI/CD Quality Gates & Exit Criteria
* **PR Merge Gate:** Unit + API integration + Critical E2E Smoke (`< 8 min`), 0 flaky retries masked.
* **Pre-Release / Nightly:** Full regression, contract fuzzing, performance smoke, accessibility audit.
* **Release Exit Criteria:**
  * 100% pass on PR & release smoke suites
  * 0 open P0/P1 defects; P2 defects have documented owner & workaround
  * Rollback / feature-flag toggle verified
