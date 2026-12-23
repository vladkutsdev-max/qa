# QA Toolkit & AI Enablement Platform

[![QA Toolkit CI](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml)
[![Demo Suites & Pages Report](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/vladkutsdev-max/qa)](https://github.com/vladkutsdev-max/qa/releases)

Production QA engineering toolkit, organizational **AI Enablement Operating System**, **LLM Evaluation Harness**, and **live CI proof suites**—maintained by a QA Engineer with 10+ years of manual, automation, API, and SQL backend testing experience.

**Live Test Report:** [SauceDemo Playwright + Accessibility HTML Report (GitHub Pages)](https://vladkutsdev-max.github.io/qa/)

![SauceDemo Playwright CI Demo](examples/saucedemo-playwright/demo.gif)

---

## Why This Exists (Architecture & Non-Goals)

- **Deterministic CLI & MCP first, LLM reasoning second:** File sanitizing (`har-sanitizer`), OpenAPI breaking-change detection (`qa-contract-diff`), SHA-256 cached risk scoring (`qa-diff-risk`), report clustering (`report-summary`), and cost/latency caps (`qa-budget`) execute deterministically with formal JSON Schemas ([`schemas/`](schemas/)) at `$0.00` token cost. LLMs focus only on requirement ambiguity, test design drafting, and PR risk synthesis.
- **Measurable org adoption over prompt hype:** [`docs/AI_ENABLEMENT_STRATEGY.md`](docs/AI_ENABLEMENT_STRATEGY.md) and [`docs/AI_METRICS.md`](docs/AI_METRICS.md) treat AI as an organizational change-management initiative for 30–100 engineers—factoring human review overhead, false-positive triage tax, and escaped defect cost into ROI.
- **Explicit Non-Goals:** Does *not* replace deterministic unit/integration tests; does *not* allow autonomous agent PR merges (`AGENTS.md` #6 requires named human sign-off); regex hooks are *advisory layers* backed by container isolation and lease scoping in [`SECURITY.md`](SECURITY.md).

---

## Proof of Execution (`examples/` & `evals/`)

| Suite / Artifact | Scope & Real Proof | Command / Evidence |
| :--- | :--- | :--- |
| [**End-to-End PR Workflow**](examples/e2e-workflow/README.md) | 6-stage PR lifecycle (`checkout_spec.md` ambiguities -> `diff_risk` + OpenAPI drift -> live HTTP `401`/`400`/`201`/`403` IDOR -> **direct `orders.db` SQLite persistence** + **1,500-row concurrent load proof** -> traceability -> human gate) | `python3 examples/e2e-workflow/run_workflow.py` ([`qa_report_sample.md`](examples/e2e-workflow/qa_report_sample.md), [`LOAD_TEST_REPORT.md`](examples/e2e-workflow/perf/LOAD_TEST_REPORT.md)) |
| [**Production LLM Evaluations**](evals/llm_evaluations/README.md) | 12-case golden set (8 bug cases + 4 clean negatives), hallucination citation checks, `N=3` stability, Blind `AI ON` vs `AI OFF` lift, prompt regression gate | `python3 tools/qa-llm-eval` (`0.923` F1 recorded on `claude-sonnet-4` vs `0.353` AI OFF) |
| [**Deterministic Routing & Heuristic Rules**](evals/README.md) | Non-LLM keyword trigger coverage + static `diff_risk` rule checks on seeded diffs | `python3 tools/eval-skills` (`14/14` routing rules, `4/4` static heuristics) |
| [**SauceDemo Playwright + a11y**](examples/saucedemo-playwright/README.md) | `18` Playwright TypeScript + `@axe-core/playwright` specs, Page Objects, BVA/decision/state test matrix, `5` verified bug reports (`BUG-01`–`BUG-05`, 4 screenshots, `4` `test.fail()` reproducers) | `cd examples/saucedemo-playwright && npm test` ([Live Report](https://vladkutsdev-max.github.io/qa/)) |
| [**Flake-Healing Proof**](examples/flake-healing/README.md) | Before-vs-after fix for **3 distinct flake classes** (async race, hydration re-render, shared state) keeping strict exact assertions | `cd examples/flake-healing && npm run test:after` (`30/30` via `--repeat-each=10`) |
| [**Restful-Booker API + Shadow Ledger**](examples/restful-booker-api/README.md) | `10` live API contract, RBAC, and local **shadow-ledger** SQLite reconciliation checks *(direct app-DB checks live in `examples/e2e-workflow/`)* | `pytest -v examples/restful-booker-api/tests` |
| [**Mutation & External OSS Dogfood**](examples/mutation-check/README.md) | `4/4` injected mutations killed + real PR diffs verified on [`encode/httpx` & `pallets/flask`](examples/external-dogfood/README.md) | `python3 tools/qa-mutation-check` |

---

## AI Enablement & Leadership Documentation (`docs/` & `SECURITY.md`)

| Guide | Purpose |
| :--- | :--- |
| [**`docs/AI_ENABLEMENT_STRATEGY.md`**](docs/AI_ENABLEMENT_STRATEGY.md) | 30/60/90-day rollout plan for 30–100 engineers, Week-0 baseline audit, Deterministic/AI/Human ownership matrix, RACI, resistance playbook, `L1–L4` maturity & release governance |
| [**`docs/AI_METRICS.md`**](docs/AI_METRICS.md) | Full ROI formula ($\Delta V_{\text{escaped}} + \Delta V_{\text{eng\_time}} - C_{\text{review}} - C_{\text{fp}} - C_{\text{llm}} - C_{\text{maint}}$), AI precision/recall/FPR/hallucination gates, worked 30-dev / 5-QA regimes |
| [**`docs/TEAM_TRAINING_AND_GOVERNANCE.md`**](docs/TEAM_TRAINING_AND_GOVERNANCE.md) | 2-hour hands-on onboarding curriculum, 7-point AI test review checklist, model/MCP governance policy, versioned traceability standard |
| [**`SECURITY.md`**](SECURITY.md) | Threat model, known regex bypasses of `qa_guard.py`, untrusted PR diff prompt-injection boundaries, least-privilege MCP permissions, and container isolation controls |
| [**`docs/LAUNCH_POST.md`**](docs/LAUNCH_POST.md) | Technical write-up, 2-minute summary, verifiable CV metrics, and answers to 7 core QA Lead AI Enablement interview questions |

---

## Skills, CLI Tools, Guardrails & Cross-Platform Setup

- **Core Production Skills (`skills/`):** [`requirements-review`](skills/requirements-review/SKILL.md), [`pr-test-review`](skills/pr-test-review/SKILL.md), [`bug-report-writer`](skills/bug-report-writer/SKILL.md), [`playwright-e2e`](skills/playwright-e2e/SKILL.md) *(Domain / Experimental extensions: `api-contract-audit`, `release-readiness`, `test-data-privacy`)*.
- **Deterministic CLI & 9-Tool MCP Server (`tools/` & [`mcp/servers/qa-toolbox-mcp/`](mcp/servers/qa-toolbox-mcp/server.py)):**
  - `qa-doctor`, `qa-diff-risk` (with SHA-256 cache), `har-sanitizer`, `report-summary`, `qa-contract-diff`, `qa-budget`, `qa-flake-tracker`, `qa-pr-comment`, `validate-skills`, `eval-skills`, `qa-llm-eval`, `qa-mutation-check`.
- **Cross-Platform Install (Linux / macOS / Windows):**

```bash
# Detect stack and install skills, hooks, AGENTS.md, and MCP config into a target repo
python3 bin/install.py --auto --agent all --target /path/to/your-repo

# Or run standalone CLI tools cleanly via uvx / pipx (pyproject.toml)
pipx install .
```

See [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md), [`CONTRIBUTING.md`](CONTRIBUTING.md), [`CHANGELOG.md`](CHANGELOG.md), and [`ROADMAP.md`](ROADMAP.md) for failure modes, contribution workflow, and release milestones.
