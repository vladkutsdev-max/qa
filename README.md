# QA Engineering Portfolio & Reusable Toolkit

[![CI](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/ci.yml)
[![Demo Suites](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml/badge.svg)](https://github.com/vladkutsdev-max/qa/actions/workflows/demo-tests.yml)
[![Live Playwright Report](https://img.shields.io/badge/Playwright_Report-GitHub_Pages-2ea44f)](https://vladkutsdev-max.github.io/qa/)

Built by **[vladkutsdev-max](https://github.com/vladkutsdev-max)** — a QA engineer with 10 years of manual and automated testing experience across web portals, REST APIs, and relational backends.

Instead of shipping standalone checklists, this repo pairs **real Playwright E2E, API, accessibility, and SQL tests** running in CI with a practical, zero-dependency QA toolkit (Playwright/pytest templates, HAR secret sanitizer, report failure clustering, safety hooks, and focused Agent Skills).

![SauceDemo Playwright End-to-End Flow](examples/saucedemo-playwright/assets/demo.gif)

---

## Real Testing Proof (`examples/`)

| Showcase | Target App | Coverage & Artifacts |
| :--- | :--- | :--- |
| **[SauceDemo UI E2E](examples/saucedemo-playwright/README.md)** | `https://www.saucedemo.com` | **17 Playwright TypeScript tests** (auth & lockout guards, sorting, cart persistence, 8% tax checkout math, `@axe-core/playwright` WCAG checks, and 3 quarantined `test.fail()` defect reproducers) + **[Live CI HTML Report](https://vladkutsdev-max.github.io/qa/)** |
| **[QA Design & Defects](examples/saucedemo-playwright/BUG_REPORTS.md)** | SauceDemo (`problem_user`, `visual_user`, `error_user`) | [1-Page Test Strategy](examples/saucedemo-playwright/TEST_STRATEGY.md) · [BVA, Decision Table & State Diagram](examples/saucedemo-playwright/TEST_CASE_DESIGN.md) · [45-Min Exploratory Session](examples/saucedemo-playwright/EXPLORATORY_REPORT.md) · [5 Bug Reports w/ Screenshots](examples/saucedemo-playwright/BUG_REPORTS.md) |
| **[Restful-Booker API + SQL](examples/restful-booker-api/README.md)** | `https://restful-booker.herokuapp.com` | **10 Python checks**: `/auth` tokens, `POST`/`GET`/`PUT`/`PATCH`/`DELETE` contract schemas, `403` RBAC & negative payloads, plus SQLite relational integrity & ledger reconciliation |

---

## Focused Agent Skills (`skills/`)

Core skills kept tight and prioritized for day-to-day testing (canonical `.agents/skills/` plus Claude Code & GitHub Copilot symlinks):

- **[`requirements-review`](skills/requirements-review/SKILL.md)** — Surface ambiguous acceptance criteria, auth boundaries, and edge cases before implementation.
- **[`pr-test-review`](skills/pr-test-review/SKILL.md)** — Audit diffs for missing tests, race conditions, and insecure patterns.
- **[`bug-report-writer`](skills/bug-report-writer/SKILL.md)** — Convert logs, screenshots, and sanitized HAR captures into developer-ready repro steps.
- **[`playwright-e2e`](skills/playwright-e2e/SKILL.md)** — Enforce accessibility-first locators, isolated state, and zero `waitForTimeout` sleeps.

> **Experimental Skills:** [`api-contract-audit`](skills/api-contract-audit/SKILL.md), [`flaky-test-triage`](skills/flaky-test-triage/SKILL.md), and [`repo-qa-onboarding`](skills/repo-qa-onboarding/SKILL.md) are marked experimental while the core four remain in focus.

---

## Toolkit Quick Start (Linux, macOS, Windows)

Everything in [`tools/`](tools), [`hooks/`](hooks), and [`mcp/`](mcp) runs on standard Python 3.11+ with zero external pip dependencies.

```bash
# 1. Install skills from GitHub without cloning
npx skills add vladkutsdev-max/qa

# 2. Or clone once and bootstrap any repo (.agents/, Claude Code, Copilot, templates, hooks)
git clone https://github.com/vladkutsdev-max/qa.git ~/qa
python3 ~/qa/bin/install.py --auto --target /path/to/your-app

# 3. Deterministic utilities
python3 tools/har-sanitizer --in raw.har --out clean.sanitized.har --inspect
python3 tools/report-summary --input examples/saucedemo-playwright/test-results/results.json --markdown
python3 tools/qa-diff-risk --repo .
```

### Guardrails & Templates Included

- **QA Guard Hook ([`hooks/qa_guard.py`](hooks/qa_guard.py)):** Blocks force-pushes targeting `main`/`master` regardless of flag order, stops bulk `git add .` / `-A` when untracked `.env` or raw `.har` files exist, flags hardcoded secrets, and catches fixed sleeps / `.only()` on stop.
- **Day-1 Starters ([`templates/`](templates)):** Lockfile-pinned Playwright TypeScript template (`package-lock.json` + `tsconfig.json`), pytest API starter, and GitHub Actions gate workflows.
- **Zero-Dependency MCP Server ([`mcp/servers/qa-toolbox-mcp/`](mcp/servers/qa-toolbox-mcp/README.md)):** Exposes HAR sanitization, report clustering, diff-risk analysis, edge-case input generation, and SQLite flake tracking over stdio JSON-RPC.

---

## Contributing & Verification

Direct pushes to `main` are blocked by branch ruleset checks; open a PR after running local verification:

```bash
python3 -m unittest discover -s tests -v
ruff check tools hooks tests mcp bin examples
cd examples/saucedemo-playwright && npm ci && npm run typecheck && npm test
cd ../../examples/restful-booker-api && python3 -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).
