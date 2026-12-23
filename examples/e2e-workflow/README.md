# End-to-End PR QA Workflow Showcase (`examples/e2e-workflow/`)

Demonstrates the complete developer-to-release AI QA lifecycle on a real Python HTTP checkout service backed directly by a real SQLite application database (`orders.db` — **not** a shadow ledger):

```
1. Spec Ambiguity Audit (specs/checkout_spec.md)
        │  Flags discount-tax order (AMB-01) & cross-tenant 403 code (AMB-02)
        ▼
2. Deterministic Diff & Contract Analysis (qa-diff-risk + qa-contract-diff)
        │  Scores PR risk + checks base_openapi.json -> pr_openapi.json
        ▼
3. Automated Tests + Direct orders.db SQL Verification (tests/test_e2e_workflow.py)
        │  Starts live server on 127.0.0.1:0 + verifies UI, 401/400/403 API & direct SQL rows
        ▼
4. Traceability & Cost Budget Audit (traceability.json + qa-budget)
        │  Verifies every REQ-001..REQ-004 maps to executing tests + spend <= $0.15/PR
        ▼
5. Consolidated AI QA Risk Report (qa_report_sample.md)
        │  Single actionable Markdown summary for PR reviewers
        ▼
6. Human Approval / Merge Gate (HUMAN_SIGNOFF_TEMPLATE.md)
           Mandatory human sign-off before merge or production release
```

## Quick Run

```bash
python3 examples/e2e-workflow/run_workflow.py
```
