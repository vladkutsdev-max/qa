# API Contract & Security Audit Checklist

## Validation & Error Contracts
- Missing required fields, wrong JSON types, `null` for non-nullable fields, empty strings `""`, whitespace-only `"   "`.
- Numeric boundaries: `0`, `-1`, `MAX_SAFE_INTEGER`, decimal precision/rounding.
- Malformed JSON body, wrong `Content-Type` header (`text/plain` vs `application/json`), oversized payload.
- Unknown fields rejected or ignored safely (no mass-assignment of `role`, `is_admin`, `tenant_id`, `price`).

## Auth, RBAC & Multi-Tenancy
- Missing `Authorization` header -> `401`.
- Expired/tampered token -> `401`.
- Wrong role (viewer attempting admin mutation) -> `403`.
- Cross-tenant resource ID access (IDOR) -> `403` or `404`.

## Pagination, Filtering & Idempotency
- `page=0`, `page=-1`, `limit=0`, `limit=999999`, invalid cursor string.
- Duplicate `POST` or `Idempotency-Key` replay with identical vs conflicting payload (`409`/`422`).
- Consistent error schema across all `4xx`/`5xx` endpoints.
