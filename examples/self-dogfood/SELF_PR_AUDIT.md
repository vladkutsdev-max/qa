# Self-Dogfooding Audit: Running `qa-toolbox` on `vladkutsdev-max/qa` PRs (#3-#7)

- **Validation Backend:** `pydantic-v2` (`models.validate_contract('diff_risk', ...)`)
- **Snapshot Source:** `committed_diff_snapshots`
- **Self-PR Benchmark Passed:** **5/5**
- **Dict `.get()` AST False Positives:** **0** (down from 195 across PRs #3-#7 before fixing `api_contract_ast` to inspect decorators/Depends only)
- **Self-Onboard (`qa-onboard --target .`):** stacks=`['python']`, domains=`['healthcare-pii-qa', 'magento-commerce-qa', 'booking-frontend-qa', 'automotive-dms-qa', 'insurance-platform-qa']`, models=`1`

| Case | PR | Risk | Files | Blocking | Advisory | Dict `.get()` Noise | SARIF | Pass |
|------|----|------|-------|----------|----------|---------------------|-------|------|
| `SELF-PR-3` | #3 | `CRITICAL` | 35 | 0 | 9 | 0 | 9 | PASS |
| `SELF-PR-4` | #4 | `HIGH` | 30 | 2 | 4 | 0 | 6 | PASS |
| `SELF-PR-5` | #5 | `CRITICAL` | 8 | 0 | 3 | 0 | 3 | PASS |
| `SELF-PR-6` | #6 | `HIGH` | 25 | 0 | 2 | 0 | 2 | PASS |
| `SELF-PR-7` | #7 | `CRITICAL` | 50 | 0 | 12 | 0 | 12 | PASS |

## Honest Scope & Reproducibility Notes

- Deterministic analyzers (`qa-diff-risk`, `qa-contract-diff`, `qa-pr-comment`, SARIF 2.1.0, `qa-onboard`, Pydantic/stdlib contracts) executed directly on the real code & workflow diffs of PRs `#3` through `#7`.
- PR `#4` intentionally retains `2` real blocking findings because `examples/flake-healing/` deliberately ships `waitForTimeout` (`flaky-before.spec.ts`) and `innerHTML` (`app-server.mjs`) as before/after remediation targets.
- Live external LLM reasoning (`tools/qa-llm-eval --live-command ...`) is **not** executed in offline CI because no cloud LLM API keys or CLI runtimes are provisioned in GitHub Actions; supply your own CLI/key externally to benchmark live models against `evals/llm_evaluations/`.
