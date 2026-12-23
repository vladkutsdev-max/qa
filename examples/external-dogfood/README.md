# External Open-Source Repo Dogfooding

Real diffs fetched directly from public open-source repositories via GitHub CLI (`gh pr diff`) and analyzed deterministically with [`tools/qa-diff-risk`](../../tools/qa-diff-risk) and [`tools/qa-pr-comment`](../../tools/qa-pr-comment).

## 1. [`encode/httpx#3699`](https://github.com/encode/httpx/pull/3699) — *Expose `FunctionAuth` in `__all__`*

- **Diff Snapshot:** [`httpx-pr-3699.diff`](httpx-pr-3699.diff)
- **Raw Analyzer Output:** [`httpx-pr-3699-risk.json`](httpx-pr-3699-risk.json)
- **Generated PR Comment:** [`httpx-pr-3699-comment.md`](httpx-pr-3699-comment.md)
- **What the Toolkit Caught:**
  - Flagged `httpx/_auth.py` as **`CRITICAL` (`auth_rbac`)**
  - Flagged **`missing_test_changes: true`** (public API `__all__` export added without a corresponding test file update) -> Gate emitted **`REVIEW REQUIRED`** recommending `pr-test-review`.

## 2. [`pallets/flask#6133`](https://github.com/pallets/flask/pull/6133) — *Add `app.query` route decorator*

- **Diff Snapshot:** [`flask-pr-6133.diff`](flask-pr-6133.diff)
- **Raw Analyzer Output:** [`flask-pr-6133-risk.json`](flask-pr-6133-risk.json)
- **Generated PR Comment:** [`flask-pr-6133-comment.md`](flask-pr-6133-comment.md)
- **What the Toolkit Observed:**
  - Detected `src/flask/sansio/scaffold.py` paired cleanly with `tests/test_basic.py` -> `missing_test_changes: false`, **`PASS`**.

## Reproduce Locally

```bash
python3 tools/qa-diff-risk --diff-file examples/external-dogfood/httpx-pr-3699.diff
python3 tools/qa-pr-comment --diff-risk examples/external-dogfood/httpx-pr-3699-risk.json
```
