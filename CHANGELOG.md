# Changelog

All notable changes to this project are documented in this file.

## [1.4.1] — 2026-12-24

### Self-PR Dogfooding Fixes & End-to-End Wiring
- **Eliminated `dict.get()` AST False Positives & Fixed Context-Aware SARIF Lines (`diff_risk.py`):**
  - Dogfooding `qa-diff-risk` across our own merged PRs (#2–#7) exposed 195+ bogus `api_contract_ast` advisory warnings triggered by normal `payload.get()` / `arguments.get()` calls; restricted Python AST route detection to actual route decorators (`@app`/`@router`/`@bp`), `Depends()`, and router registration calls (`232 -> 36` advisory findings across PRs #2–#7, `-84.5%` noise).
  - Updated unified diff hunk mapping so AST/JS-TS lexer passes inspect context+added hunk code while mapping line numbers strictly back onto added `+` file lines (`_remap_hunk_items`), keeping SARIF 2.1.0 locations accurate.
  - Upgraded the JS/TS lexer (`_strip_js_ts_comments_and_strings`) to track regex literals (`/pattern/flags`) and arbitrarily nested `${`${...}`}` template expressions.
- **Self-PR Dogfood Benchmark & Live Action Gate (`examples/self-dogfood/`, `ci.yml`):**
  - Added [`examples/self-dogfood/run_self_pr_benchmark.py`](examples/self-dogfood/run_self_pr_benchmark.py) and [`SELF_PR_AUDIT.md`](examples/self-dogfood/SELF_PR_AUDIT.md) verifying `qa-diff-risk`, SARIF 2.1.0, PR comments, and `qa-onboard` across merged PRs `#3`–`#7` (with `--live-gh` parity and explicit offline LLM caveat).
  - Wired root [`action.yml`](action.yml) directly into [`.github/workflows/ci.yml`](.github/workflows/ci.yml) (`self-pr-dogfood` job on `pull_request` events).
- **Live OpenAPI Vector Execution, Multi-Line YAML & Polyglot Onboarding (`contract_diff.py`, `onboard.py`, `cli.py`):**
  - Added literal (`|`/`|-`/`|+`) and folded (`>`/`>-`) block scalar support to the zero-dependency OpenAPI YAML parser, plus `execute_contract_vectors()` (`--execute-url`, `--execute-header`) stripping auth headers strictly for `MISSING_AUTH_401` checks while sending supplied credentials on validation/boundary tests.
  - Extended `onboard.py` with FastAPI `APIRouter(prefix=...)` / Flask `Blueprint(url_prefix=...)` AST route resolution, NestJS `@Controller(prefix)` propagation, Next.js App Router (`app/**/route.ts`), and GraphQL/Protobuf schema extraction.
- **Runtime Contract Enforcement, OTel Propagation & Portable Wheel Install (`cli.py`, `server.py`, `installer.py`, `base.fixture.ts`):**
  - Enforced `models.validate_contract()` and `QA_OTEL_LOG`-backed `qa_span()` tracing across CLI entrypoints and MCP `tools/call`; injected W3C `traceparent` HTTP headers + test annotations into [`templates/playwright-ts/tests/fixtures/base.fixture.ts`](templates/playwright-ts/tests/fixtures/base.fixture.ts).
  - Updated `installer.py` `.mcp.json` generation to emit portable `"qa-toolbox-mcp"` console entrypoints for wheel installs (`--portable-mcp`) or `sys.executable`, and mirrored synthesized `--auto` domain skills across Claude/Cursor/Copilot/Codex directories.

## [1.4.0] — 2026-12-24

### SOTA Architecture, Bug Fixes & Packaging
- **Single-Source CLI & Out-of-Tree Wheel Packaging (`cli.py`, `pyproject.toml`, `setup.py`, `_paths.py`):**
  - Eliminated CLI drift between `tools/qa-*` wrappers and installed `pipx`/`uvx` entrypoints (`--fail-on-blocking`, `--use-cache`, `--sarif`, `--out`, `--generate-vectors`), added `qa-flake-tracker`, `qa-onboard`, `qa-install`, `qa-validate-output`, and `qa-toolbox-mcp` scripts, removed `--omit="tools/qa_toolbox/cli.py"` from CI coverage, synced version `1.4.0`, and verified wheel installs outside git checkouts in CI.
- **Fixed Hook Target Rewriting & CI Concurrency (`installer.py`, `demo-tests.yml`):**
  - Rewrote `.agents/hooks.json` command paths cleanly from `./hooks/qa_guard.py` to `./.agents/hooks/qa_guard.py` and verified live installed-hook execution inside target directories.
  - Enabled `cancel-in-progress` on `pull_request` events, `timeout-minutes: 15`, and npm dependency caching inside [`.github/workflows/demo-tests.yml`](.github/workflows/demo-tests.yml).
- **Polyglot Per-Hunk AST + JS/TS Lexer + SARIF 2.1.0 (`diff_risk.py`, `sarif.py`, `action.yml`):**
  - Switched unified diff analysis to per-hunk Python AST parsing (with optional full-file docstring suppression on disk), added a comment/string-aware JS/TS/Playwright lexer (`waitForTimeout`, `innerHTML`, `eval`, SQL `${...}`, routes), and exported SARIF 2.1.0 via `--sarif` / `action.yml`.
- **OpenAPI YAML + `allOf`/`oneOf` + Negative Test Generator (`contract_diff.py`):**
  - Added built-in zero-dependency YAML subset parsing (and optional `PyYAML` support), `allOf` flattening, `oneOf`/`anyOf` removal detection, and deterministic negative/boundary API test vector synthesis (`--generate-vectors`).
- **Pydantic v2 + Stdlib Validation & OpenTelemetry Correlation (`models.py`, `telemetry.py`, `reports.py`, `flake_tracker.py`):**
  - Added Pydantic v2 + stdlib fallback contracts (`schemas/project_context.schema.json`, `schemas/agent_output.schema.json`) and W3C `traceparent` extraction/correlation linking failing tests to HAR captures, JSONL spans, and SQLite flake history.
- **Universal Codebase Onboarding, Plugin SPI, Upgraded MCP & 7-Skill Evals (`onboard.py`, `plugins.py`, `server.py`, `evals/llm_evaluations/`):**
  - Added deep endpoint/model/command extraction and automatic domain skill + rule generation for Healthcare/PII, Magento, Booking SPAs, Automotive DMS, and Insurance stacks.
  - Upgraded `qa-toolbox-mcp` to support dual `Content-Length` + NDJSON framing, strict `inputSchema` validation, `resources/list` + `prompts/list`, and `onboard_repository`; expanded `golden_dataset.json` to 18 cases across all 7 Agent Skills.

## [Unreleased / Merged PR #6] — `day1` / `day2` / `day3`

### Tool Quality & False-Positive Fixes
- **Fixed `AUTHORS` false positive in `diff_risk.py` (`CRITICAL auth_rbac`):** Tightened token boundary anchors after multi-PR OSS dogfooding revealed `pytest-dev/pytest#15707` (`AUTHORS`) wrongly matched unanchored `auth` rules; also added `routing`/`routers` matching so `tiangolo/fastapi#17000` detects `api_contract`.
- **Eliminated docstring/comment false positives for Python diffs (`diff_risk.py`):** Added Python stdlib `ast` inspection checking real `.execute(f"...")` SQLi, `subprocess(..., shell=True)`, `os.system(...)`, `time.sleep(...)`, auth decorators, and billing float `round()` calls instead of matching text inside docstrings or comments.
- **Honest residual limits documented ([`examples/external-dogfood/BENCHMARK_REPORT.md`](examples/external-dogfood/BENCHMARK_REPORT.md)):** Measured `75.0%` Precision, `75.0%` Recall, and `25.0%` Clean-PR FPR across 8 real public OSS PRs (`flask#6176` docstring edits inside `.py` files and `flask#6133` non-`route`-named `scaffold.py` remain known partial-hunk limits).
- **CI Badge Accuracy ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):** Moved `verify-macos` to manual `workflow_dispatch` so 15-minute GitHub free-tier macOS queue timeouts no longer cancel and fail the `QA Toolkit CI` workflow status badge.

### Added & Refactored
- Partitioned `analyze_diff_risk()` output into explicit `blocking_findings` vs. `advisory_findings` (`schemas/diff_risk.schema.json`) with `tools/qa-diff-risk --fail-on-blocking`.
- Exposed clean public Python library API (`from qa_toolbox import analyze_diff_risk, check_contract_diff, sanitize_har, summarize_report`).
- Added reusable composite GitHub Action [`action.yml`](action.yml) at repository root.
- Added per-skill Precision/Recall/F1 metrics table inside `evals/llm_evaluations/runner.py`.
- Refocused [`README.md`](README.md) into tool-first style with two quick-start paths and explicit `Proposed Reference Framework` banners on org/ROI docs; moved interview notes to [`docs/career/INTERVIEW_NOTES.md`](docs/career/INTERVIEW_NOTES.md).

## [1.3.0] — 2026-12-23

### Added & Hardened
- **Staging-Scale Data Seeding & 16-Worker Concurrency Proof ([`examples/e2e-workflow/perf/`](examples/e2e-workflow/perf/LOAD_TEST_REPORT.md)):**
  - Seeded `120` synthetic non-PII users (`@example.com`) and `1,500` historical orders into `orders.db` (audited cleanly by `audit_synthetic_payload`).
  - Enabled SQLite `WAL` mode, `synchronous = NORMAL`, `busy_timeout = 10000`, and `idx_orders_user_id` in [`examples/e2e-workflow/app.py`](examples/e2e-workflow/app.py), eliminating lock contention stalls (`p95` improved from `606.08ms` to `420.03ms` under 16-worker concurrent mixed write/read/IDOR bursts, `0` 5xx errors, `0` IDOR leaks, exact `+120` row delta).
  - Included companion [`k6-checkout.js`](examples/e2e-workflow/perf/k6-checkout.js) staging script, documented production Postgres migration limits, and gated concurrency/scale integrity in [`tests/test_llm_evals_and_workflow.py`](tests/test_llm_evals_and_workflow.py) & `.github/workflows/demo-tests.yml`.
- **CI Trade-Off Transparency & Lead Interview Defense Kit:**
  - Explicitly documented why `verify-macos` is `continue-on-error: true` in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) and [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md#6-why-verify-macos-is-non-blocking-in-github-actions-ci).
  - Added architectural design defense matrix (AI scaffolding vs. human design trade-offs) and STAR team-adoption framework to [`docs/LAUNCH_POST.md`](docs/LAUNCH_POST.md).

## [1.2.0] — 2026-12-23

### Added
- **Organizational AI QA Enablement & ROI Playbooks (`docs/`):**
  - [`docs/AI_ENABLEMENT_STRATEGY.md`](docs/AI_ENABLEMENT_STRATEGY.md): 30/60/90-day rollout plan for 30–100 engineering orgs, baseline audit framework, deterministic/AI/human execution matrix, RACI across QA/Devs/DevOps/EMs, change management playbook, QA Maturity Model (`L1–L4`), and release governance.
  - [`docs/AI_METRICS.md`](docs/AI_METRICS.md): Full ROI equation factoring human review overhead, false positive triage cost, escaped P1/P2 defects, adoption KPIs, and worked positive vs. negative ROI regimes for a 30-dev / 5-QA organization.
  - [`docs/TEAM_TRAINING_AND_GOVERNANCE.md`](docs/TEAM_TRAINING_AND_GOVERNANCE.md): 2-hour hands-on onboarding curriculum, AI code/test review gate, model/MCP governance policy, and versioned `REQ -> Test -> DB -> BUG` traceability standard.
  - Expanded [`docs/LAUNCH_POST.md`](docs/LAUNCH_POST.md) with 7 concise QA Lead AI Enablement interview answers.
- **Production LLM Evaluation Framework (`evals/llm_evaluations/` & `tools/qa-llm-eval`):**
  - 12-case ground-truth dataset (8 defect-bearing diffs/specs + 4 clean negative controls), weighted rubric (`Precision >= 0.80`, `Recall >= 0.80`, `Clean FPR <= 0.15`, `Hallucination <= 0.05`, `Consistency >= 0.85`), artifact file/symbol citation grounding audit, `N=3` stability scoring, Blind `AI ON` vs `AI OFF` A/B lift, multi-model recorded comparison (`claude-sonnet-4`, `gemini-2.5-flash`, `ollama/qwen2.5-coder:14b`), optional `--live-command` hook, `eval_history.jsonl`, and `--check-regression` gate.
- **End-to-End PR Checkout Workflow (`examples/e2e-workflow/`):**
  - 6-stage PR workflow against a real Python HTTP service backed directly by SQLite `orders.db`: spec ambiguity resolution (`AMB-01`, `AMB-02`), `qa-diff-risk` + `qa-contract-diff`, API (`401`/`400`/`201`/`403` IDOR) + UI HTML + **direct `orders.db` SQL persistence checks**, `traceability.json`, `qa-budget`, `qa_report_sample.md`, and `HUMAN_SIGNOFF_TEMPLATE.md`.

### Changed & Fixed
- **Editorial & Honest Scoping Cleanup:**
  - Standardized SauceDemo defect counts across all READMEs and specs (`BUG-01`–`BUG-05`, 4 screenshots, 4 automated `test.fail()` reproducers, `18` total Playwright specs).
  - Explicitly documented [`examples/restful-booker-api/`](examples/restful-booker-api/README.md) SQLite checks as a local shadow-ledger relational reconciliation demo (paired with direct application-DB verification in [`examples/e2e-workflow/`](examples/e2e-workflow/README.md)).
  - Expanded [`examples/flake-healing/`](examples/flake-healing/README.md) to **3 distinct flake classes** (async timing + CSS fragility, hydration/stale button state, shared session order pollution), verified `30/30` via `--repeat-each=10`.
  - Separated deterministic keyword/rule heuristics (`tools/eval-skills`) cleanly from real model evaluation (`tools/qa-llm-eval`) across [`evals/README.md`](evals/README.md) and [`README.md`](README.md).
  - Added formal threat model, known regex bypasses, trust boundaries, MCP least-privilege permissions, and ephemeral container sandboxing rules to [`SECURITY.md`](SECURITY.md).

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
