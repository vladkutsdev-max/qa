---
name: api-contract-audit
description: >-
  Audit REST, OpenAPI/Swagger, or GraphQL APIs and specifications for contract drift,
  validation gaps, auth/IDOR vulnerabilities, pagination edge cases, and error-handling
  inconsistencies. Use when reviewing API designs, writing API tests, or validating endpoints.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.1.0"
  status: experimental
---

# API Contract & Edge-Case Audit

> **Status: Experimental** — Actively maintained, secondary to the four core QA skills (`requirements-review`, `pr-test-review`, `bug-report-writer`, `playwright-e2e`). For concrete tested API coverage in the source repository, see `examples/restful-booker-api/`.

Evaluate an OpenAPI spec, route handler, or API test suite to surface contract mismatches, missing negative test cases, and authorization or idempotency gaps.

## Workflow

1. **Verify Schema & Contract Completeness**
   - Check required fields, types, formats (`uuid`, `date-time`, `email`), min/max bounds, enums, and `additionalProperties`.
   - Confirm documented status codes match actual code (`200` vs `201` vs `204`, `400`/`422` validation details, `401` vs `403` vs `404`, `409` conflicts, `429` rate limits).

2. **Run Domain & Security Probes**
   - Review [the API audit checklist](references/api-audit-checklist.md) for systematic checks on auth/IDOR, pagination, mass assignment, and idempotency.
   - Use `generate_edge_case_inputs` (from `qa-toolbox-mcp`) when crafting boundary and malformed payload suites.

3. **Recommend Automated Contract Tests**
   - Pair schema fuzzing (e.g., Schemathesis against OpenAPI) with targeted integration tests for RBAC, state transitions, and concurrent mutations.
   - Ensure error responses never expose SQL traces, stack traces, or internal hostnames.

## Output Format

Group findings by **Contract / Schema Gaps**, **Security & Auth Risks**, **Missing Negative / Boundary Cases**, and **Recommended Automated Checks**.
