# JSON Schemas (`schemas/`)

Formal JSON Schema (Draft 2020-12) contracts for machine-readable QA platform CLI outputs:

| Schema File | Producing Tool / Function |
| :--- | :--- |
| [`diff_risk.schema.json`](diff_risk.schema.json) | `tools/qa-diff-risk --json` / `analyze_git_diff_risk` |
| [`report_summary.schema.json`](report_summary.schema.json) | `tools/report-summary` / `summarize_report` |
| [`flake_history.schema.json`](flake_history.schema.json) | `query_flake_history` / `track_flaky_tests` |
| [`contract_diff.schema.json`](contract_diff.schema.json) | `tools/qa-contract-diff --json` / `compare_openapi_specs` |
| [`budget.schema.json`](budget.schema.json) | `tools/qa-budget --json` / `evaluate_run_budget` |

Every schema is validated against live outputs inside [`tests/test_schemas_and_enterprise.py`](../tests/test_schemas_and_enterprise.py).
