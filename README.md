# qa-toolbox

[![QA Toolkit CI](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml)
[![Demo Suites & Pages Report](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Polyglot QA CI toolkit, SARIF/OpenAPI/HAR analyzers, Pydantic + OpenTelemetry schemas, universal codebase onboarding, MCP server, guard hooks, and Playwright/pytest starters.

**Problem:** Raw HAR traces leak tokens into prompts, single-line regex scanners break on TS/JS code and docstrings, uncalibrated PR bots create noise, and onboarding AI agents onto legacy/compliance codebases relies on empty templates.

**Solution:** Deterministic Python CLIs (`qa-diff-risk` with per-hunk Python AST + JS/TS lexer + SARIF 2.1.0, `qa-contract-diff` with OpenAPI YAML/JSON + negative vector generation, `har-sanitizer`, `report-summary` with OpenTelemetry `traceparent` correlation, `qa-flake-tracker`, `qa-onboard`) handle parsing and gating first; optional Pydantic v2/OpenTelemetry runtime validation, Agent Skills (`skills/`), and rewritten-path `qa_guard.py` hooks attach to any stack with zero required external dependencies in stdlib mode.

---

## Quick Start (Choose One Path)

### Path A: CLI, Python Library, SARIF, or GitHub Action (Zero Agent Setup)

```bash
pipx install "git+https://github.com/vladkutsdev-max/qa.git"
# Optional extras: .[full] installs pydantic, opentelemetry-api, and pyyaml

qa-diff-risk --repo . --base origin/main --fail-on-blocking --sarif-out qa.sarif.json
qa-contract-diff --base openapi-base.yaml --pr openapi-pr.yaml --generate-vectors --execute-url http://localhost:8000 --fail-on-breaking
har-sanitizer --in capture.har --out capture.sanitized.har --inspect
report-summary --input junit.xml --har capture.sanitized.har --markdown --fail-on-error
qa-flake-tracker --report junit.xml --db .qa-history.db --quarantine-check --json
qa-onboard --target . --write --generate-missing-skills
```

```python
# Clean Python library API
from qa_toolbox import analyze_diff_risk, check_contract_diff, diff_risk_to_sarif, onboard_repository

risk = analyze_diff_risk(repo_path=".", base_ref="origin/main")
sarif = diff_risk_to_sarif(risk)
ctx = onboard_repository("/path/to/product-repo", write_artifacts=True, generate_missing_skills=True)
```

Or drop [`action.yml`](action.yml) into `.github/workflows/`: `uses: vladkutsdev-max/qa@v1` (exports Markdown PR summary + `sarif-path` for GitHub Code Scanning; dogfooded directly on PRs in [`ci.yml`](.github/workflows/ci.yml)).

### Path B: Playwright Starter or Full Multi-Agent Onboarding

```bash
# Minimal standalone Playwright + @axe-core/playwright + W3C traceparent starter
cp -r templates/playwright-ts /path/to/your-app-e2e && cd /path/to/your-app-e2e && npm ci && npx tsc --noEmit

# Or install skills, guard hooks, MCP config, grounded .agents/qa-context.md, and domain skills into any repo
python3 bin/install.py --auto --agent all --target /path/to/your-repo
# (or after pipx install: qa-install --auto --agent all --target /path/to/your-repo)
```

---

## Architecture & Honest Boundaries

- **Polyglot static engine + known partial-hunk limits:** `diff_risk.py` runs per-hunk Python AST checks (route decorators + `Depends()`, SQLi, `shell=True`, sleeps, float billing), a comment/string/regex/nested-template-aware JS/TS lexical scanner (`waitForTimeout`, `innerHTML`, `eval`, SQL `${...}`, routes), plus custom `.agents/qa-rules/*.json` / Python `entry_points` plugins (`plugins.py`). When `repo_path` is passed on disk, full-file AST checks suppress pure docstring-only `.py` edits; partial offline diffs without disk access preserve baseline blind spots (recorded in the 8-PR OSS benchmark).
- **Guardrails are not full sandboxing:** `qa_guard.py` stops common accidents (`.env`/raw `.har` staging, force-push flags, prompt injections), while determined bypasses require ephemeral containers ([`Dockerfile`](Dockerfile)) and read-only DB credentials ([`SECURITY.md`](SECURITY.md)).
- **Protocol-complete MCP server ([`server.py`](mcp/servers/qa-toolbox-mcp/server.py)):** Supports dual `Content-Length` + newline-delimited JSON-RPC framing, strict `inputSchema` validation (`-32602`), runtime `validate_contract()` checks + `qa_span` telemetry (`QA_OTEL_LOG`), `10` tools (including `onboard_repository`), `resources/list` (`qa://skills/*`, `qa://schemas/*`), and `prompts/list`.
- **Automated CI covers Linux & Windows:** `verify (ubuntu-latest)`, `verify (windows-latest)`, `self-pr-dogfood` (`action.yml` on PRs), and external wheel packaging tests run automatically; `verify-macos` runs on manual `workflow_dispatch` ([`TROUBLESHOOTING.md`](TROUBLESHOOTING.md#6-why-verify-macos-is-non-blocking-in-github-actions-ci)).
- **Org docs are reference frameworks, not customer case studies:** Strategy/ROI docs in `docs/` are proposed models clearly separated from measured benchmarks below.

---

## What Is Measured & Executed Here (`examples/` & `evals/`)

| Suite / Tool | Measured Scope | Reproduce / Output |
| :--- | :--- | :--- |
| [**Self-PR Dogfood Benchmark (PRs #3–#7)**](examples/self-dogfood/SELF_PR_AUDIT.md) | `5/5` repo PR snapshots + `--live-gh` parity: **0 `dict.get()` false positives** (-84.5% advisory noise across PRs #2–#7), valid SARIF 2.1.0, live `action.yml` gate on PRs | `python3 examples/self-dogfood/run_self_pr_benchmark.py` |
| [**8-PR Open-Source Benchmark**](examples/external-dogfood/BENCHMARK_REPORT.md) | Independent `qa-diff-risk` test across 8 real PRs (`httpx`, `flask`, `pytest`, `fastapi`): **75.0% Precision, 75.0% Recall, 25.0% Clean FPR** (1 documented FP + 1 FN) | `python3 examples/external-dogfood/run_oss_benchmark.py` |
| [**End-to-End Checkout Workflow**](examples/e2e-workflow/README.md) | Live Python HTTP + direct SQLite `orders.db` CRUD, `401`/`400`/`403` IDOR tests, `1,500`-row synthetic seeding + `16`-worker concurrency check | `python3 examples/e2e-workflow/run_workflow.py` ([`LOAD_TEST_REPORT.md`](examples/e2e-workflow/perf/LOAD_TEST_REPORT.md)) |
| [**SauceDemo Playwright + a11y**](examples/saucedemo-playwright/README.md) | `18` Playwright TypeScript + `@axe-core/playwright` specs, Page Objects, `5` verified bug reports (`BUG-01`–`BUG-05`), live HTML report | `cd examples/saucedemo-playwright && npm test` ([GitHub Pages](https://vladkutsdev-max.github.io/qa/)) |
| [**Flake-Healing Check**](examples/flake-healing/README.md) | Before-vs-after fix for 3 flake classes keeping exact assertions (`30/30` via `--repeat-each=10`) | `cd examples/flake-healing && npm run test:after` |
| [**Restful-Booker + Shadow Ledger**](examples/restful-booker-api/README.md) | `10` API contract checks against Restful-Booker + local SQLite shadow-ledger demo *(app-owned SQL lives in `e2e-workflow`)* | `pytest -v examples/restful-booker-api/tests` |
| [**LLM Evaluation Harness**](evals/llm_evaluations/README.md) | 18-case golden set across **all 7 Agent Skills** (11 bug cases + 7 clean negatives), per-skill F1, hallucination check, `AI ON` vs `AI OFF`, `--check-regression` | `python3 tools/qa-llm-eval` |
| [**Deterministic Routing & Heuristic Checks**](evals/README.md) | Non-LLM keyword trigger coverage (`14/14`) and static `diff_risk` diff fixtures (`4/4`) | `python3 tools/eval-skills` |
| [**Mutation Check**](examples/mutation-check/README.md) | `4/4` injected bug checks killing auth/boundary/rounding mutants | `python3 tools/qa-mutation-check` |

![SauceDemo Playwright Demo](examples/saucedemo-playwright/demo.gif)

---

## Reference Docs & Security

- **Security & Limitations:** [`SECURITY.md`](SECURITY.md), [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md)
- **Plugin & Rule Authoring:** [`CONTRIBUTING.md`](CONTRIBUTING.md), [`packs/rules/README.md`](packs/rules/README.md)
- **Proposed Frameworks (Reference Only):** [`docs/AI_ENABLEMENT_STRATEGY.md`](docs/AI_ENABLEMENT_STRATEGY.md), [`docs/AI_METRICS.md`](docs/AI_METRICS.md), [`docs/TEAM_TRAINING_AND_GOVERNANCE.md`](docs/TEAM_TRAINING_AND_GOVERNANCE.md)
- **Technical Write-Up & Career Notes:** [`docs/LAUNCH_POST.md`](docs/LAUNCH_POST.md), [`docs/career/INTERVIEW_NOTES.md`](docs/career/INTERVIEW_NOTES.md)
- **Project Lifecycle:** [`CHANGELOG.md`](CHANGELOG.md), [`ROADMAP.md`](ROADMAP.md)
