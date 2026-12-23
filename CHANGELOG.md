# Changelog

All notable changes to this project are documented in this file.

## [1.1.0] — 2026-12-23

### Added
- **Machine-Readable Output Contracts (`schemas/`):** Formal Draft 2020-12 JSON Schemas for `diff_risk`, `report_summary`, `flake_history`, `contract_diff`, and `budget`, validated against real tool outputs in [`tests/test_schemas_and_enterprise.py`](tests/test_schemas_and_enterprise.py).
- **Deterministic Diff Caching, Privacy Audit & Quarantine Lifecycle:**
  - SHA-256 caching (`tools/qa_toolbox/cache.py` + `tools/qa-diff-risk --use-cache`) avoiding duplicate re-runs on unchanged diffs.
  - Synthetic test data PII privacy auditor (`audit_synthetic_payload` in `tools/qa_toolbox/testdata.py`).
  - Automated flake quarantine & promotion lifecycle (`suggest_quarantine_actions` in `tools/qa_toolbox/flake_tracker.py`).
  - `schema_version` manifest validator (`validate_manifest_schemas`) across `plugin.json` and `packs/*.json`.
- **Assertion Quality & External Proof:**
  - [`examples/mutation-check/`](examples/mutation-check/README.md) (`tools/qa-mutation-check`) proving `4/4` (`100%`) injected bugs fail the unit suite.
  - [`examples/external-dogfood/`](examples/external-dogfood/README.md): real public PR diff runs against `encode/httpx#3699` and `pallets/flask#6133`.
- **Containerized Sandbox, Docs & Coverage Gate:** Added [`Dockerfile`](Dockerfile), [`.devcontainer/devcontainer.json`](.devcontainer/devcontainer.json), [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md), [`ROADMAP.md`](ROADMAP.md), [`docs/LAUNCH_POST.md`](docs/LAUNCH_POST.md), multi-model provider config ([`evals/model_adapters.py`](evals/model_adapters.py)), visual diff threshold defaults in `templates/playwright-ts/playwright.config.ts`, and `>=80%` statement coverage enforcement (`86%` measured) in CI.

## [1.0.0] — 2026-12-23

### Added
- **Real Test Showcases (`examples/`):**
  - [`examples/saucedemo-playwright/`](examples/saucedemo-playwright/README.md): 17 Playwright TypeScript tests, 1-page test strategy, BVA/decision/state test design matrix, 45-minute exploratory report, and 5 verified bug reports with screenshots and `demo.gif`.
  - [`examples/restful-booker-api/`](examples/restful-booker-api/README.md): 10 live API contract, RBAC (`403`/`404`), and SQLite relational integrity checks.
  - [`examples/flake-healing/`](examples/flake-healing/README.md): Before-vs-after flaky test healing artifact verified across 10 consecutive `--repeat-each=10` runs.
- **QA Platform Modules (`tools/qa_toolbox/` & MCP Server):**
  - `contract_diff.py` (`tools/qa-contract-diff`) for OpenAPI breaking-change detection.
  - `cost_tracker.py` (`tools/qa-budget`) for AI token, USD cost, and wall-clock latency budget enforcement.
  - `pr_comment.py` (`tools/qa-pr-comment`) rendering unified collapsible PR gate summaries, wired into `templates/github-actions/qa-pr-gate.yml`.
- **Adversarial Guardrails & Security Docs:** [`SECURITY.md`](SECURITY.md), expanded shell/exfiltration/prompt-injection checks in [`hooks/qa_guard.py`](hooks/qa_guard.py), and [`tests/test_qa_guard.py`](tests/test_qa_guard.py).
- **Packaging, Quality Evals & CI:** Expanded `evals/quality_evals/` to 4 realistic diff fixtures, added [`pyproject.toml`](pyproject.toml) console entry points (`pipx`/`uvx`), [`.pre-commit-config.yaml`](.pre-commit-config.yaml), Ruff + `tsc` CI checks, and GitHub Pages Playwright HTML report publishing ([`.github/workflows/demo-tests.yml`](.github/workflows/demo-tests.yml)).

## [0.2.0] — 2026-12-23

### Fixed & Refactored
- Replaced regex push/add matching in `hooks/qa_guard.py` with `shlex.split` segment inspection handling arbitrary flag ordering and bulk `git add` when `.env`/`.har` exist.
- Committed `package-lock.json` and `tsconfig.json` for `templates/playwright-ts/` and pinned dependencies across templates.
- Split monolithic tests into focused feature modules and closed SQLite handles explicitly in `flake_tracker.py` for Windows compatibility.
- Narrowed core focus to 4 primary skills (`requirements-review`, `pr-test-review`, `bug-report-writer`, `playwright-e2e`) and marked secondary skills experimental.

## [0.1.0] — 2026-12-23

### Added
- Initial release of Agent Skills, HAR sanitizer, report summarizer, diff-risk analyzer, flake tracker, `qa-toolbox-mcp`, cross-platform installer, and starter templates.
