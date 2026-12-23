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
3. **Proof against live targets & real systems:** The repo runs `18` Playwright UI + accessibility tests on SauceDemo (with published GitHub Pages HTML reports, `5` screenshot bug reports `BUG-01`–`BUG-05`, and `4` automated `test.fail()` reproducers), `10` Restful-Booker API + shadow-ledger SQL checks, a multi-class before/after flake-healing suite passing `30/30` (`--repeat-each=10` across 3 flake classes), an end-to-end PR checkout workflow with **real `orders.db` persistence**, and a `4/4` mutation-testing check proving assertions actually kill injected bugs.

Repo & live HTML report: https://github.com/vladkutsdev-max/qa

---

## Option B: 2-Minute Interview Explanation

> *"After 10 years of manual and automated QA across web portals, APIs, and SQL backends, I noticed teams adopting AI coding agents kept hitting five bottlenecks: raw HAR/env leaks, noisy uncalibrated PR bots, `waitForTimeout` flakes, silent assertion weakening, and zero visibility into real LLM ROI. I built [`vladkutsdev-max/qa`](https://github.com/vladkutsdev-max/qa) as a CLI + 9-tool MCP platform wrapped in a safety hook (`qa_guard.py`) and backed it with both engineering proof (`18` SauceDemo Playwright + `axe-core` tests, `30/30` 3-class flake healing, `4/4` mutation checks, end-to-end workflow with direct SQLite assertions) and organizational AI enablement proof (a 30/60/90-day rollout playbook, ROI accounting beyond raw authoring speed, and a golden-set LLM evaluation harness measuring precision, recall, hallucination rate, blind A/B lift, and prompt regressions)."*

## CV Bullet Examples (Every Number Verifiable in Repo/CI)

- Built a cross-platform Playwright TypeScript E2E & WCAG accessibility suite (`18` automated checks, Page Objects, and `4` `test.fail()` defect reproducers covering `5` documented bugs) with CI HTML reports published automatically to GitHub Pages.
- Engineered deterministic Python QA CLI & 9-tool stdio MCP server (`har-sanitizer`, OpenAPI breaking-change `contract_diff`, SHA-256 cached `diff_risk`, SQLite flake quarantine tracker, and token/latency budget guard) verified across `50+` unit, schema, adversarial security, and workflow tests.
- Designed an organizational AI QA Enablement framework (30/60/90-day 30–100 engineer rollout, RACI, ROI model factoring review overhead and escaped defects) paired with a golden-dataset LLM evaluation harness (`Precision`, `Recall`, `FPR`, `Hallucination Rate`, `Blind A/B`, and regression gates).

---

## QA Lead — AI Enablement Interview Guide (7 Core Questions)

1. **How do you roll out AI in QA for 50 engineers in 90 days?** ([`AI_ENABLEMENT_STRATEGY.md`](./AI_ENABLEMENT_STRATEGY.md))
   - **Days 1–30:** Audit Week-0 bottlenecks (PR cycle time, escaped defects, flake burden), deploy `qa_guard.py` + `har-sanitizer`, build a 10+ case org golden dataset (`qa-llm-eval`), run AI PR risk scoping in *advisory/shadow mode* in 1 squad until Precision/Recall ≥ 0.80.
   - **Days 31–60:** Expand to 3–4 squads with collapsible cached PR comments (`qa-cache` + `qa-pr-comment`), deliver 2-hour hands-on workshops, hold weekly FP calibration Office Hours. Exit gate: ≥60% adoption and ≤15% FPR.
   - **Days 61–90:** Standardize across all 50 engineers, gate `skills/` edits on prompt regression checks, audit net ROI vs. Day-0 baseline.

2. **How do you prove AI generates *quality* tests, not just *more* tests?** ([`TEAM_TRAINING_AND_GOVERNANCE.md`](./TEAM_TRAINING_AND_GOVERNANCE.md))
   - Reject test count as a KPI; enforce negative/boundary/auth coverage (`401`/`403`/`404`) linked to `REQ-*` IDs, and require **red-phase / mutation proof** (`qa-mutation-check` or failing defect reproducer) demonstrating assertions fail on broken code.

3. **How do you prevent AI from silently weakening tests?** ([`SECURITY.md`](../SECURITY.md))
   - Technical hooks (`qa_guard.py` blocks unlinked `test.skip`, `.only()`, `waitForTimeout`) + process gate (`AGENTS.md` Rule #6 requires human approval on any healer diff) + `--repeat-each=10` verification preserving original strict assertions ([`examples/flake-healing/`](../examples/flake-healing/)).

4. **How do you measure AI QA ROI (beyond "writes tests 40% faster")?** ([`AI_METRICS.md`](./AI_METRICS.md))
   - Full net-value formula: $\Delta V_{\text{escaped}} + \Delta V_{\text{eng\_time}} - C_{\text{review}} - C_{\text{fp\_triage}} - C_{\text{llm}} - C_{\text{maint}}$. Track avoided P1/P2 production incidents, PR wait time, human review minutes/PR (`<= 8 min`), false positive investigation tax (`FPR <= 15%`), `55–80%` healthy edit-and-keep acceptance (flagging `>95%` as blind rubber-stamping), and per-PR LLM cost caps (`<= $0.15/PR` with `qa-cache`).

5. **How do you architect a multi-agent QA workflow?** ([`examples/e2e-workflow/`](../examples/e2e-workflow/))
   - Keep parsing/gating **deterministic** (`qa-diff-risk`, `qa-contract-diff`, SQL/API runners, `qa-budget`), restrict LLMs to scoped reasoning (requirement ambiguity -> risk scoping -> test drafting -> consolidated risk summary), track structured handoffs via `traceability.json`, and end with an explicit human Go/No-Go sign-off gate.

6. **What do you do when the team distrusts AI and refuses adoption?** ([`AI_ENABLEMENT_STRATEGY.md`](./AI_ENABLEMENT_STRATEGY.md#5-change-management--managing-team-resistance))
   - Address real root causes rather than forcing usage: run advisory-only until `FPR <= 15%`, cap PR noise via concise diff-filtered summaries, keep QAs in charge of golden datasets and domain invariants rather than prompt-janitoring, and celebrate catching AI hallucinations during weekly Office Hours.

7. **Which QA processes must NEVER be delegated autonomously to AI?**
   - Production release Go/No-Go sign-off, production hotfix approval, deleting/skipping failing assertions without a ticket, assessing customer/compliance risk tolerance, and analyzing unsanitized production PII/HAR logs.

---

## Defending This Repository in a QA Lead Interview

Two follow-up questions decide most Lead offers when reviewing a strong technical portfolio:

### A. "How much of this did you design vs. AI-generate, and can you defend every choice?"
Be transparent: **use AI heavily for syntax/scaffolding, own 100% of the constraints and trade-offs.** Examples to explain cold:
- **Why `cli-first.mcp.json` instead of stuffing everything into MCP prompts?** Deterministic Python (`har-sanitizer`, `diff_risk`, `contract_diff`) parses/redacts at `$0.00` token cost and never hallucinates line numbers; LLMs only reason over compact pre-filtered diffs.
- **Why `shlex` tokenization in `hooks/qa_guard.py` + explicit bypass table in [`SECURITY.md`](../SECURITY.md)?** Regex fails on `git push origin main --force` or chained `&&` commands. At the same time, regex/shell guards are *advisory* speed bumps—real containment requires read-only DB users, ephemeral containers, and human PR gates.
- **Why distinguish Restful-Booker's SQLite shadow ledger from `orders.db` in [`examples/e2e-workflow/`](../examples/e2e-workflow/README.md)?** Public third-party APIs don't expose their database, so Restful-Booker demonstrates relational reconciliation locally, whereas `examples/e2e-workflow/` owns `orders.db` and executes direct SQL assertions plus seeded concurrent load tests (`examples/e2e-workflow/perf/`).
- **Why is `verify-macos` `continue-on-error: true` in `.github/workflows/ci.yml`?** Public free-tier `macos-latest` runners queue 10–15+ minutes on PRs and would block the required `verify` status check ([`TROUBLESHOOTING.md`](../TROUBLESHOOTING.md#6-why-verify-macos-is-non-blocking-in-github-actions-ci)).

### B. "How to Present Commercial Team Rollout & Leadership Experience (STAR Structure)"
A solo GitHub toolkit cannot prove past people management on its own—back your portfolio docs with one concrete commercial STAR story:
- **Situation & Baseline:** Squad/org size (e.g., 25–40 engineers), measurable bottleneck before intervention (e.g., flaky E2E blocking PRs 3x/day, 4-hour manual release regression, escaped auth/pricing bug).
- **Task & Process Change:** How you introduced standards without mandating blind AI usage (started with 1 squad shadow pilot, removed noisy checks when FPR spiked, paired devs & QAs on negative boundaries).
- **Result:** Quantified before/after cycle time, escaped-defect reduction, review time impact, and one mistake you fixed along the way.


