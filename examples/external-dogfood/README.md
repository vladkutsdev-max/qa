# External Open-Source Repo Dogfooding

Real diffs fetched directly from public open-source repositories via GitHub CLI (`gh pr diff`) and benchmarked deterministically with [`qa_toolbox.analyze_diff_risk`](../../tools/qa_toolbox/diff_risk.py) and [`tools/qa-pr-comment`](../../tools/qa-pr-comment).

## 8-PR Multi-Repo Benchmark ([`BENCHMARK_REPORT.md`](BENCHMARK_REPORT.md))

Measures real Precision, Recall, Clean-PR False Positive Rate, and explicit false negatives across 8 unmodified PR diffs from `encode/httpx`, `pallets/flask`, `pytest-dev/pytest`, and `tiangolo/fastapi` (4 risky PRs + 4 clean negative-control PRs):

- **Run Benchmark:** `python3 examples/external-dogfood/run_oss_benchmark.py`
- **Honest Results Summary:** Caught `httpx#3699` (`CRITICAL auth_rbac`), `fastapi#17000` (`HIGH api_contract`), and `httpx#3872` (`MEDIUM ci_infra`); kept `httpx#3834`, `flask#6096`, and `pytest#15707` cleanly `LOW` after fixing an unanchored `AUTHORS -> auth_rbac` bug; still documented 1 clean false positive (`flask#6176` docstring edit inside `.py`) and 1 false negative (`flask#6133` decorator added inside `sansio/scaffold.py`).

## Single-Diff Quick Reproduce

```bash
python3 tools/qa-diff-risk --diff-file examples/external-dogfood/httpx-pr-3699.diff
python3 tools/qa-pr-comment --diff-risk examples/external-dogfood/httpx-pr-3699-risk.json
```
