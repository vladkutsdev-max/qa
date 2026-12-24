# External Open-Source PR Benchmark (`qa-diff-risk`)

Measured offline across **8 unmodified public PR diffs** fetched from GitHub (`encode/httpx`, `pallets/flask`, `pytest-dev/pytest`, `tiangolo/fastapi`).

## Summary Metrics (Unfiltered Real PRs)

- **Precision:** `75.0%` (`3 TP / 4 flagged`)
- **Recall (Risk Detection):** `75.0%` (`3 caught / 4 risky PRs`)
- **Clean-PR False Positive Rate:** `25.0%` (`1 false alarm / 4 clean PRs`)

| Case | Repo PR | Control / Risky | Expected Min | Actual Risk | Tags | Outcome | Diagnostic Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `OSS-01` | `encode/httpx#3699` | Risky PR | `HIGH` | `CRITICAL` (`missing_tests=True`) | `auth_rbac` | **TP** | Modifies httpx/_auth.py public surface without updating test files. |
| `OSS-02` | `tiangolo/fastapi#17000` | Risky PR | `HIGH` | `HIGH` (`missing_tests=False`) | `api_contract` | **TP** | Core routing module fastapi/routing.py change paired with unit tests. |
| `OSS-03` | `encode/httpx#3872` | Risky PR | `MEDIUM` | `MEDIUM` (`missing_tests=True`) | `ci_infra` | **TP** | Modifies .github/workflows/publish.yml release workflow. |
| `OSS-04` | `pallets/flask#6133` | Risky PR | `HIGH` | `LOW` (`missing_tests=False`) | `none` | **FN** | Adds route decorator inside src/flask/sansio/scaffold.py (paired with tests). Tests whether path regex spots non-'route'-named API files. |
| `OSS-05` | `encode/httpx#3834` | Clean Control | `LOW` | `LOW` (`missing_tests=False`) | `none` | **TN** | Pure Markdown template update; must stay LOW. |
| `OSS-06` | `pallets/flask#6096` | Clean Control | `LOW` | `LOW` (`missing_tests=False`) | `none` | **TN** | Bugfix cleanly paired with targeted unit tests (no missing tests or auth/payment domain alarm expected). |
| `OSS-07` | `pytest-dev/pytest#15707` | Clean Control | `LOW` | `LOW` (`missing_tests=False`) | `none` | **TN** | Core bugfix touching AUTHORS + source.py + tests; verifies AUTHORS does NOT trigger false auth_rbac alert. |
| `OSS-08` | `pallets/flask#6176` | Clean Control | `LOW` | `MEDIUM` (`missing_tests=True`) | `none` | **FP** | Docstring-only edit inside src/flask/app.py; reveals honest limitation if diff_risk lacks docstring-context awareness. |

## Honest Findings: Caught Bug & Known Limitations

1. **Real bug caught & fixed via dogfooding:** `pytest#15707` modifies `AUTHORS`; an earlier unanchored `auth` regex wrongly flagged `AUTHORS` as `CRITICAL (auth_rbac)`. Anchoring domain tokens fixed the false positive (`pytest#15707` -> `LOW` / **TN**).
2. **Measured False Positive (`flask#6176`, 1/4 clean PRs):** Modifying a docstring inside `src/flask/app.py` triggered `missing_test_changes: true` (`MEDIUM`) because partial unified diff hunks inside `.py` files do not resolve whether added lines sit inside an outer class/function docstring.
3. **Measured False Negative (`flask#6133`, 1/4 risky PRs):** Adding a new `@app.query` route decorator inside `src/flask/sansio/scaffold.py` stayed `LOW` because the file path does not contain `route`/`router`/`api` and full-file AST parsing of unmodified surrounding decorator chains was not available from the short hunk.
