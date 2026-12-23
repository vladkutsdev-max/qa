# Technical Post Draft & Interview Walkthrough Kit

Ready-to-publish post + 2-minute interview explanation backed directly by files and verified CI results in this repository.

---

## Option A: LinkedIn / Dev.to Article — *Why I Built Deterministic Guardrails Around AI QA Tools*

In 2026, anyone can paste a Playwright prompt into an LLM and get a green smoke test. The problem teams actually hit in production is everything around it:

- **Agents leak secrets:** Passing raw browser `.har` captures into an LLM prompt exposes session cookies, JWTs, and API keys.
- **Runaway CI token bills:** Re-analyzing unchanged PR diffs or dumping 5,000-line DOM snapshots on every turn burns budget fast.
- **Fake green tests:** An AI "healer" that silently weakens `expect(total).toHaveText('$32.00')` to `toBeVisible()` hides real regressions instead of fixing flakes.

So instead of building another prompt pack, I treated AI QA like platform engineering in **[`vladkutsdev-max/qa`](https://github.com/vladkutsdev-max/qa)**:

1. **Deterministic Python CLI + MCP first, LLM reasoning second:** File parsing (`har-sanitizer`), OpenAPI breaking-change detection (`qa-contract-diff`), diff risk scoring + SHA-256 caching (`qa-diff-risk --use-cache`), report clustering (`report-summary`), and token/latency caps (`qa-budget`) run locally with zero LLM calls and strict JSON Schemas (`schemas/`).
2. **Hard lifecycle guardrails (`hooks/qa_guard.py`):** Blocks force-pushes to `main`/`master` regardless of flag order, prevents `git add .` when `.env` or raw `.har` files exist, stops destructive shell wipes/exfiltration, catches embedded prompt injections, and rejects `waitForTimeout` / `.only()` / unlinked `test.skip` before code finishes—verified by adversarial unit tests (`tests/test_qa_guard.py`).
3. **Proof against live targets, not just checklists:** The repo runs 17 Playwright UI + accessibility tests on SauceDemo (with published GitHub Pages HTML reports and 5 screenshot bug reports), 10 Restful-Booker API + SQL integrity checks, a before/after flake-healing proof passing `--repeat-each=10`, and a `4/4` mutation-testing check proving assertions actually kill injected bugs.

Repo & live HTML report: https://github.com/vladkutsdev-max/qa

---

## Option B: 2-Minute Interview Explanation

> *"After 10 years of manual and automated QA across web portals, APIs, and SQL backends, I noticed teams adopting AI coding agents kept hitting the same four failure modes: raw HAR/env leaks, brittle `waitForTimeout` tests, silent assertion weakening, and zero visibility into API contract drift. I built [`vladkutsdev-max/qa`](https://github.com/vladkutsdev-max/qa) as a lightweight CLI + 9-tool MCP toolkit wrapped in safety hooks (`qa_guard.py`), and backed it with real execution proof in GitHub Actions—17 Playwright + axe-core tests against SauceDemo with a live Pages HTML report, 10 Restful-Booker API + SQL checks, `10/10` repeat-each flake healing, `4/4` mutation testing, and dogfooded diff analysis on real PRs from `encode/httpx` and `pallets/flask`."*

## CV Bullet Examples (Every Number Verifiable in Repo/CI)

- Built a cross-platform Playwright TypeScript E2E & WCAG accessibility suite (`17` automated checks, Page Objects, and `test.fail()` defect reproducers) with CI HTML reports published automatically to GitHub Pages.
- Engineered deterministic Python QA CLI & 9-tool stdio MCP server (`har-sanitizer`, OpenAPI breaking-change `contract_diff`, SHA-256 cached `diff_risk`, SQLite flake quarantine tracker, and token/latency budget guard) tested across `30+` unit, schema, and adversarial security tests.
- Added mutation verification (`4/4` injected bugs killed) and API/SQL verification (`10` checks against Restful-Booker + SQLite) plus dogfooding validation on open-source PRs (`encode/httpx`, `pallets/flask`).
