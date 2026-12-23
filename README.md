# QA Engineering Portfolio & Reusable Toolkit

[![CI](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml)
[![Demo Suites](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml)
[![Live Playwright Report](https://img.shields.io/badge/Playwright_Report-GitHub_Pages-2ea44f)](https://vladkutsdev-max.github.io/qa/)
[![Coverage](https://img.shields.io/badge/coverage-86%25-brightgreen)](.github/workflows/ci.yml)
[![Release](https://img.shields.io/badge/release-v1.1.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Built by **[vladkutsdev-max](https://github.com/vladkutsdev-max)** — a QA engineer with 10 years of manual and automated testing experience across web portals, REST APIs, and relational backends.

Instead of shipping standalone prompts or checklists, this repository pairs **real Playwright E2E, API, accessibility, SQL, and mutation tests** running in CI with deterministic Python CLI/MCP tools, safety guardrails, JSON Schemas, and focused Agent Skills.

![SauceDemo Playwright End-to-End Flow](examples/saucedemo-playwright/assets/demo.gif)

---

## Real Testing Proof (`examples/`)

| Showcase | Target | Coverage & Artifacts |
| :--- | :--- | :--- |
| **[SauceDemo UI E2E](examples/saucedemo-playwright/README.md)** | `https://www.saucedemo.com` | **17 Playwright TypeScript tests** (auth & lockout guards, sorting, cart persistence, 8% tax checkout math, `@axe-core/playwright` WCAG checks, 3 `test.fail()` defect reproducers) + **[Live HTML Report](https://vladkutsdev-max.github.io/qa/)** |
| **[QA Design & Defects](examples/saucedemo-playwright/BUG_REPORTS.md)** | SauceDemo (`problem_user`, `visual_user`, `error_user`) | [1-Page Test Strategy](examples/saucedemo-playwright/TEST_STRATEGY.md) · [BVA, Decision Table & State Diagram](examples/saucedemo-playwright/TEST_CASE_DESIGN.md) · [45-Min Exploratory Session](examples/saucedemo-playwright/EXPLORATORY_REPORT.md) · [5 Bug Reports w/ Screenshots](examples/saucedemo-playwright/BUG_REPORTS.md) |
| **[Restful-Booker API + SQL](examples/restful-booker-api/README.md)** | `https://restful-booker.herokuapp.com` | **10 Python checks**: `/auth` tokens, `POST`/`GET`/`PUT`/`PATCH`/`DELETE` contract schemas, `403` RBAC & negative payloads, plus SQLite relational integrity & reconciliation |
| **[Before vs. After Flake Healing](examples/flake-healing/README.md)** | Local async quote harness | Race-condition + brittle selector failure log (`flaky-before.spec.ts`), unified `healer.patch`, and **10/10** `--repeat-each=10` passing run (`healed-after.spec.ts`) |
| **[Mutation Assertion Check](examples/mutation-check/README.md)** | Order & RBAC module | Injects 4 deliberate bugs (RBAC bypass, off-by-one, negative subtotal, floor rounding) -> **4 / 4 killed (`100%`)** |
| **[External OSS Dogfooding](examples/external-dogfood/README.md)** | `encode/httpx#3699` & `pallets/flask#6133` | Real third-party PR diffs run through `qa-diff-risk` and `qa-pr-comment` flagging missing auth export tests as `REVIEW REQUIRED` |

---

## Verified Eval, Coverage & Guardrail Metrics

| Suite | Scope | Latest Result |
| :--- | :--- | :--- |
| **Skill Trigger Routing** | `tools/eval-skills` across 7 skills (14 prompts) | **14 / 14 passed (100%)** |
| **PR Defect Quality Fixtures** | Billing refund, checkout race, auth/IDOR + OpenAPI drift, secret leak + untracked skip | **4 / 4 fixtures passed (100%)** |
| **Unit, Schema, Mutation & Security Tests** | `tests/` incl. `test_qa_guard.py`, `schemas/`, and `test_schemas_and_enterprise.py` | **30 / 30 passed (`86%` coverage, `>=80%` CI gate)** |

---

## Focused Agent Skills (`skills/`)

Core skills prioritized for daily testing (canonical `.agents/skills/` plus Claude Code & GitHub Copilot symlinks):

- **[`requirements-review`](skills/requirements-review/SKILL.md)** — Surface ambiguous acceptance criteria, auth boundaries, and edge cases before code is written.
- **[`pr-test-review`](skills/pr-test-review/SKILL.md)** — Audit PR diffs for missing tests, race conditions, and insecure patterns.
- **[`bug-report-writer`](skills/bug-report-writer/SKILL.md)** — Convert logs, screenshots, and sanitized HAR captures into developer-ready repro steps.
- **[`playwright-e2e`](skills/playwright-e2e/SKILL.md)** — Enforce accessibility-first locators, isolated state, and zero fixed sleeps.

> **Experimental Skills:** [`api-contract-audit`](skills/api-contract-audit/SKILL.md), [`flaky-test-triage`](skills/flaky-test-triage/SKILL.md), and [`repo-qa-onboarding`](skills/repo-qa-onboarding/SKILL.md) remain available as experimental workflows.

---

## Architecture, Guardrails & Non-Goals

- **CLI + MCP separation:** Deterministic Python modules ([`tools/qa_toolbox/`](tools/qa_toolbox/)) with formal [JSON Schemas](schemas/README.md) handle OpenAPI breaking-change diffing (`contract_diff.py`), HAR redaction (`har.py`), SHA-256 cached diff risk (`cache.py`), cost/latency budgets (`cost_tracker.py`), synthetic PII audits (`testdata.py`), quarantine/promotion lifecycle (`flake_tracker.py`), and PR comments (`pr_comment.py`); LLMs only handle reasoning over compact sanitized JSON.
- **Human-in-the-loop safety ([`SECURITY.md`](SECURITY.md)):** [`hooks/qa_guard.py`](hooks/qa_guard.py) blocks force-pushes targeting `main`/`master`, bulk `git add` when `.env`/raw `.har` exist, destructive shell commands, secret exfiltration, and embedded prompt injections.
- **Non-goals:** Does **not** replace deterministic unit/integration tests, does **not** weaken assertions or skip broken tests to force green builds, and does **not** auto-merge PRs without human sign-off.

---

## Quick Start & Sandbox (Linux, macOS, Windows)

```bash
# Install skills without cloning, or install CLI commands globally via pipx/uvx
npx skills add vladkutsdev-max/qa
pipx install git+https://github.com/vladkutsdev-max/qa.git

# Or clone and bootstrap an existing repo (.agents/, Claude Code, Copilot, hooks, starters)
git clone https://github.com/vladkutsdev-max/qa.git ~/qa
python3 ~/qa/bin/install.py --auto --target /path/to/your-app

# Or verify in isolated Docker / VS Code Devcontainer
docker build -t qa-toolkit . && docker run --rm qa-toolkit

# Key deterministic platform commands
python3 tools/qa-diff-risk --repo . --use-cache --json
python3 tools/qa-contract-diff --base base.json --pr pr.json --fail-on-breaking
python3 tools/qa-budget --model claude-sonnet-4 --input-tokens 4000 --output-tokens 1000 --duration-ms 1200
python3 tools/qa-mutation-check
```

---

## Docs, License & Data Guarantee

See [CONTRIBUTING.md](CONTRIBUTING.md), [AGENTS.md](AGENTS.md), [SECURITY.md](SECURITY.md), [TROUBLESHOOTING.md](TROUBLESHOOTING.md), [ROADMAP.md](ROADMAP.md), [CHANGELOG.md](CHANGELOG.md), and [Launch Post & Interview Kit](docs/LAUNCH_POST.md).

Released under the [MIT License](LICENSE). **Zero real user or customer telemetry is stored or transmitted by this toolkit; all third-party product names and trademarks belong to their respective owners.**
