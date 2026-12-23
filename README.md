# qa-toolbox

[![QA Toolkit CI](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml)
[![Demo Suites & Pages Report](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

CLI utilities, safety hooks, Playwright/pytest starter templates, and evaluation scripts for QA workflows.

**Problem:** Raw HAR traces leak tokens into prompts, regex-less git hooks miss reordered flags, uncalibrated PR bots create false-positive noise, and starter templates often ship without lockfiles or negative tests.

**Solution:** Deterministic Python CLIs handle parsing, OpenAPI diffing, HAR redaction, and basic static checks first; optional Agent Skills (`skills/`) and guard hooks (`hooks/qa_guard.py`) layer onto Claude Code, Codex CLI, Copilot CLI, or Gemini CLI only if you want agent integration.

---

## Quick Start (Choose One Path)

### Path A: CLI, Python Library, or GitHub Action (Zero Agent Setup)

```bash
pipx install git+https://github.com/vladkutsdev-max/qa.git

qa-diff-risk --repo . --base origin/main --fail-on-blocking
qa-contract-diff --base openapi-base.json --pr openapi-pr.json --fail-on-breaking
har-sanitizer --in capture.har --out capture.sanitized.har --inspect
report-summary --input junit.xml --markdown --fail-on-error
```

```python
# Programmatic Python API
from qa_toolbox import analyze_diff_risk, check_contract_diff, sanitize_har, summarize_report

risk = analyze_diff_risk(repo_path=".", base_ref="origin/main")
print(risk["blocking_findings"], risk["advisory_findings"])
```

Or drop [`action.yml`](action.yml) straight into `.github/workflows/`: `uses: vladkutsdev-max/qa@v1`

### Path B: Playwright Starter or Full Agent Setup

```bash
# Minimal standalone Playwright + @axe-core/playwright starter
cp -r templates/playwright-ts /path/to/your-app-e2e && cd /path/to/your-app-e2e && npm ci && npx tsc --noEmit

# Or install skills, guard hooks, AGENTS.md, and MCP config into a target repo
python3 bin/install.py --auto --agent all --target /path/to/your-repo
```

---

## Limitations & When NOT to Use This

- **Partial diff & heuristic boundaries:** `diff_risk.py` combines Python stdlib `ast` inspection (catching SQLi f-strings, `shell=True`, and `time.sleep` calls without docstring false positives) with path rules split into `blocking_findings` vs `advisory_findings`. Unmodified outer file context is still absent in short unified hunks (see 8-PR OSS benchmark: docstring edits in `.py` files can trigger `missing_test_changes` FP, while non-`route`-named endpoints like `flask/sansio/scaffold.py` miss path detection).
- **Guardrails are not full sandboxing:** `qa_guard.py` stops common mistakes (`.env`/raw `.har` staging, force-push flags, prompt injections), but determined bypasses require OS/container sandboxing and read-only DB credentials ([`SECURITY.md`](SECURITY.md)).
- **Automated CI covers Linux & Windows:** `verify (ubuntu-latest)` and `verify (windows-latest)` run on every push/PR; `verify-macos` runs on manual `workflow_dispatch` because free-tier GitHub macOS queues time out after ~15m ([`TROUBLESHOOTING.md`](TROUBLESHOOTING.md#6-why-automated-ci-gates-linux--windows-while-verify-macos-is-manual)).
- **Org docs are reference frameworks, not customer case studies:** Strategy/ROI docs in `docs/` are proposed models inferred from engineering practice—clearly separated from measured benchmarks below.
- **When NOT to use:** Don't adopt the skill/MCP layer if you only need standard CI checks; use Path A (`pipx install` / `action.yml`) or [`templates/playwright-ts/`](templates/playwright-ts/) standalone instead.

---

## What Is Measured & Executed Here (`examples/` & `evals/`)

| Suite / Tool | Measured Scope | Reproduce / Output |
| :--- | :--- | :--- |
| [**8-PR Open-Source Benchmark**](examples/external-dogfood/BENCHMARK_REPORT.md) | Independent `qa-diff-risk` test across 8 real PRs (`httpx`, `flask`, `pytest`, `fastapi`): **75.0% Precision, 75.0% Recall, 25.0% Clean FPR** (1 documented FP + 1 FN) | `python3 examples/external-dogfood/run_oss_benchmark.py` |
| [**End-to-End Checkout Workflow**](examples/e2e-workflow/README.md) | Live Python HTTP + direct SQLite `orders.db` CRUD, `401`/`400`/`403` IDOR tests, `1,500`-row synthetic seeding + `16`-worker concurrency check | `python3 examples/e2e-workflow/run_workflow.py` ([`LOAD_TEST_REPORT.md`](examples/e2e-workflow/perf/LOAD_TEST_REPORT.md)) |
| [**SauceDemo Playwright + a11y**](examples/saucedemo-playwright/README.md) | `18` Playwright TypeScript + `@axe-core/playwright` specs, Page Objects, `5` verified bug reports (`BUG-01`–`BUG-05`), live HTML report | `cd examples/saucedemo-playwright && npm test` ([GitHub Pages](https://vladkutsdev-max.github.io/qa/)) |
| [**Flake-Healing Check**](examples/flake-healing/README.md) | Before-vs-after fix for 3 flake classes keeping exact assertions (`30/30` via `--repeat-each=10`) | `cd examples/flake-healing && npm run test:after` |
| [**Restful-Booker + Shadow Ledger**](examples/restful-booker-api/README.md) | `10` API contract checks against Restful-Booker + local SQLite shadow-ledger demo *(app-owned SQL lives in `e2e-workflow`)* | `pytest -v examples/restful-booker-api/tests` |
| [**LLM Evaluation Harness**](evals/llm_evaluations/README.md) | 12-case golden set (8 bug cases + 4 clean negatives), per-skill F1 breakdown, hallucination check, `AI ON` vs `AI OFF`, `--check-regression` | `python3 tools/qa-llm-eval` |
| [**Deterministic Routing & Heuristic Checks**](evals/README.md) | Non-LLM keyword trigger coverage (`14/14`) and static `diff_risk` diff fixtures (`4/4`) | `python3 tools/eval-skills` |
| [**Mutation Check**](examples/mutation-check/README.md) | `4/4` injected bug checks killing auth/boundary/rounding mutants | `python3 tools/qa-mutation-check` |

![SauceDemo Playwright Demo](examples/saucedemo-playwright/demo.gif)

---

## Reference Docs & Security

- **Security & Limitations:** [`SECURITY.md`](SECURITY.md) (threat model, known `qa_guard.py` bypasses, untrusted prompt boundaries), [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md)
- **Proposed Frameworks (Reference Only):** [`docs/AI_ENABLEMENT_STRATEGY.md`](docs/AI_ENABLEMENT_STRATEGY.md), [`docs/AI_METRICS.md`](docs/AI_METRICS.md), [`docs/TEAM_TRAINING_AND_GOVERNANCE.md`](docs/TEAM_TRAINING_AND_GOVERNANCE.md)
- **Technical Write-Up & Career Notes:** [`docs/LAUNCH_POST.md`](docs/LAUNCH_POST.md), [`docs/career/INTERVIEW_NOTES.md`](docs/career/INTERVIEW_NOTES.md)
- **Project Lifecycle:** [`CONTRIBUTING.md`](CONTRIBUTING.md), [`CHANGELOG.md`](CHANGELOG.md), [`ROADMAP.md`](ROADMAP.md)
