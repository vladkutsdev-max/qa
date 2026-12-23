# PR Test Review Checklist

## Application Risk Checks
- [ ] **Auth & RBAC:** New endpoints verify both authentication (`401`) and resource/tenant ownership (`403`/`404`).
- [ ] **Input Validation:** Server-side validation enforces types, lengths, bounds, and enums (do not rely on frontend-only validation).
- [ ] **Concurrency & Retries:** State transitions and financial/counter mutations handle concurrent requests safely.
- [ ] **Migrations:** Schema changes are backward-compatible with running instances during zero-downtime deployment.
- [ ] **Error Paths:** External HTTP/DB failures return clean, non-leaking errors and preserve user data.

## Test Diff Quality Checks
- [ ] **Determinism:** No `sleep()` / `waitForTimeout()`, random unseeded inputs without logging seed, or reliance on system clock without mocking.
- [ ] **Isolation:** Tests create/clean their own data and can run in parallel in any order.
- [ ] **Assertions:** Assertions verify concrete domain behavior rather than weak truthy checks or snapshots of unstable timestamps.
- [ ] **No Masked Bugs:** Existing tests were not weakened or skipped without a linked issue explaining why.
