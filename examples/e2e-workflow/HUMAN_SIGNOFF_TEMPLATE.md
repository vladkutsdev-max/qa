# Human QA Release Sign-Off Checklist

**Rule (`AGENTS.md` #6):** Automated risk scores and AI-drafted QA reports advise engineers—they NEVER auto-approve or auto-merge PRs.

## Pull Request Metadata
- **PR / Feature:** `Checkout VIP10 Promo + Order IDOR Ownership Guard`
- **Spec Reviewed:** [`specs/checkout_spec.md`](specs/checkout_spec.md)
- **Generated Report:** [`qa_report_sample.md`](qa_report_sample.md)

## Mandatory Human Verification Gates
- [x] **Requirements Ambiguities Resolved:** Confirmed `AMB-01` (pre-tax `VIP10` rounding `HALF_UP`) and `AMB-02` (`403` cross-tenant status) with Product before merge.
- [x] **API Contract Compatibility:** `qa-contract-diff` confirmed zero breaking schema removals or narrowed types.
- [x] **Direct DB & Security Coverage:** Verified negative bounds (`400`), unauthenticated (`401`), cross-user IDOR (`403`), and direct `orders.db` persistence assertions passed cleanly.
- [x] **Zero Weakened Assertions / Flake Hacks:** Confirmed diff contains no `waitForTimeout`, broad wildcard status tolerance, or suppressed failures.
- [x] **Spend & Security Telemetry:** Confirmed `qa-budget <= $0.15/PR` and zero unredacted secrets in artifacts.

## Final Decision
- **Decision:** `[x] APPROVE MERGE`  `[ ] REQUEST CHANGES`  `[ ] BLOCK RELEASE`
- **Human Owner:** QA Lead / Service Owner
- **Notes:** Approved only after verifying real `orders.db` persistence and `403` ownership boundary in CI.
