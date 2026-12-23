# Career & Interview Preparation Notes

Portfolio walkthrough notes, CV bullets, and structured Lead interview talking points moved here so technical docs remain focused strictly on tools, benchmarks, and engineering guardrails.

---

## Short Architectural Summary (2-Minute Explanation)

> *"When teams adopt AI coding agents in QA, they repeatedly hit five failure modes: raw HAR/env leaks, noisy uncalibrated PR comments, brittle `waitForTimeout` tests, silent assertion weakening, and unverified LLM cost/latency. I built `qa` as a lightweight CLI + 9-tool MCP toolkit wrapped in safety hooks (`qa_guard.py`) and backed it with verifiable execution suites—18 SauceDemo Playwright + `axe-core` tests on GitHub Pages, 30/30 multi-class flake healing, 4/4 mutation checks, direct SQLite `orders.db` persistence + 1,500-row concurrency tests, and an offline/live LLM evaluation harness tracking Precision, Recall, Hallucination Rate, and Blind A/B lift."*

## CV Bullet Examples (Every Metric Verifiable in Repo/CI)

- Built a Playwright TypeScript E2E & WCAG accessibility suite (`18` automated checks, Page Objects, and `4` `test.fail()` defect reproducers covering `5` documented bugs) with HTML reports published to GitHub Pages.
- Engineered deterministic Python QA CLI & 9-tool stdio MCP server (`har-sanitizer`, OpenAPI breaking-change `contract_diff`, SHA-256 cached `diff_risk`, SQLite flake quarantine tracker, and token/latency budget guard) verified across unit, schema, adversarial security, and workflow tests.
- Added mutation verification (`4/4` injected bugs killed), direct SQLite CRUD + 1,500-row 16-worker concurrent load tests, and a 12-case golden LLM evaluation harness (`Precision`, `Recall`, `FPR`, `Hallucination Rate`, and regression gating).

---

## 7 Core QA Lead — AI Enablement Questions

1. **How do you roll out AI in QA for 50 engineers in 90 days?** ([`../AI_ENABLEMENT_STRATEGY.md`](../AI_ENABLEMENT_STRATEGY.md))
   - **Days 1–30:** Audit Week-0 bottlenecks (PR cycle time, escaped defects, flake burden), deploy `qa_guard.py` + `har-sanitizer`, build a 10+ case org golden dataset (`qa-llm-eval`), run AI PR risk scoping in *advisory/shadow mode* in 1 squad until Precision/Recall ≥ 0.80.
   - **Days 31–60:** Expand to 3–4 squads with collapsible cached PR comments (`qa-cache` + `qa-pr-comment`), deliver 2-hour hands-on workshops, hold weekly FP calibration Office Hours. Exit gate: ≥60% adoption and ≤15% FPR.
   - **Days 61–90:** Standardize across all 50 engineers, gate `skills/` edits on prompt regression checks, audit net ROI vs. Day-0 baseline.

2. **How do you prove AI generates *quality* tests, not just *more* tests?** ([`../TEAM_TRAINING_AND_GOVERNANCE.md`](../TEAM_TRAINING_AND_GOVERNANCE.md))
   - Reject test count as a KPI; enforce negative/boundary/auth coverage (`401`/`403`/`404`) linked to `REQ-*` IDs, and require **red-phase / mutation proof** (`qa-mutation-check` or failing defect reproducer) demonstrating assertions fail on broken code.

3. **How do you prevent AI from silently weakening tests?** ([`../../SECURITY.md`](../../SECURITY.md))
   - Technical hooks (`qa_guard.py` blocks unlinked `test.skip`, `.only()`, `waitForTimeout`) + process gate (`AGENTS.md` Rule #6 requires human approval on any healer diff) + `--repeat-each=10` verification preserving original strict assertions ([`../../examples/flake-healing/`](../../examples/flake-healing/)).

4. **How do you measure AI QA ROI (beyond "writes tests 40% faster")?** ([`../AI_METRICS.md`](../AI_METRICS.md))
   - Full net-value formula: $\Delta V_{\text{escaped}} + \Delta V_{\text{eng\_time}} - C_{\text{review}} - C_{\text{fp\_triage}} - C_{\text{llm}} - C_{\text{maint}}$. Track avoided P1/P2 production incidents, PR wait time, human review minutes/PR (`<= 8 min`), false positive investigation tax (`FPR <= 15%`), `55–80%` healthy edit-and-keep acceptance (flagging `>95%` as blind rubber-stamping), and per-PR LLM cost caps (`<= $0.15/PR` with `qa-cache`).

5. **How do you architect a multi-agent QA workflow?** ([`../../examples/e2e-workflow/`](../../examples/e2e-workflow/))
   - Keep parsing/gating **deterministic** (`qa-diff-risk`, `qa-contract-diff`, SQL/API runners, `qa-budget`), restrict LLMs to scoped reasoning (requirement ambiguity -> risk scoping -> test drafting -> consolidated risk summary), track structured handoffs via `traceability.json`, and end with an explicit human Go/No-Go sign-off gate.

6. **What do you do when the team distrusts AI and refuses adoption?**
   - Address real root causes rather than forcing usage: run advisory-only until `FPR <= 15%`, cap PR noise via concise diff-filtered summaries, keep QAs in charge of golden datasets and domain invariants rather than prompt-janitoring, and celebrate catching AI hallucinations during weekly Office Hours.

7. **Which QA processes must NEVER be delegated autonomously to AI?**
   - Production release Go/No-Go sign-off, production hotfix approval, deleting/skipping failing assertions without a ticket, assessing customer/compliance risk tolerance, and analyzing unsanitized production PII/HAR logs.

---

## Defending Architectural Choices & Commercial Experience

### A. "How much was designed manually vs. AI-generated?"
Be transparent: **AI accelerated scaffolding/docs, while all constraints, guardrails, and trade-offs are engineering-owned:**
- **Why `cli-first.mcp.json` instead of dumping files/logs into prompts?** Deterministic tools (`har-sanitizer`, `diff_risk`, `contract_diff`) parse/redact at `$0.00` token cost and do not hallucinate lines.
- **Why explicit bypass disclosures in [`../../SECURITY.md`](../../SECURITY.md)?** Regex and `shlex` parsing stop accidental force-pushes and `.har`/`.env` staging, while sandboxing and human PR gates provide the real security boundary.
- **Why distinguish Restful-Booker's SQLite shadow ledger from `orders.db` in `examples/e2e-workflow/`?** Third-party public APIs don't expose backend tables; owning `orders.db` allows direct SQLite CRUD + 1,500-row WAL concurrency testing.
- **Why `workflow_dispatch` on macOS CI?** Free-tier `macos-latest` runners queued >15m and got cancelled by GitHub (failing the overall workflow badge), while Ubuntu Linux + Windows verify stdlib behavior on every commit.

### B. Commercial Rollout Story (STAR Template)
A solo repo does not prove organizational leadership by itself—pair it in interviews with one commercial STAR case:
- **Situation & Baseline:** Team size, quantified pain point before intervention (CI flake rate, regression duration, escaped bugs).
- **Task & Process Change:** Phased pilot rollout, how noisy checks were pruned when devs complained, and QA/Dev pairing.
- **Result:** Measured before/after delta and concrete lesson learned.

---

## High-Signal Skeptical Follow-Up Answers

- **"F1 `0.923` on 12 synthetic cases (`sample_runs`) — what does that prove?"**
  - *Honest answer:* Statistically nothing about Claude vs. Gemini rankings. Confidence intervals on `N=12` (8 positive, 4 negative) are huge, and offline `sample_runs` are **synthetic fixtures** validating the Python scorer, hallucination detector, and regression gate—NOT live benchmarks. Real validation requires `--live-command` on `>= 50` real historical PRs plus blind multi-rater human review before calculating any inter-rater kappa.
- **"`qa_guard.py` / `diff_risk.py` misses `Slack/GCP/passwords`, payment code hidden in `utils.py`, or paraphrased prompt injections?"**
  - *Honest answer:* Yes. As [`SECURITY.md`](../../SECURITY.md) explicitly notes, regex and AST heuristics are **advisory speed bumps**, not SAST/DLP boundaries. Even after anchoring `AUTHORS`/`author_bio.py` false positives out of `auth_rbac`, unhinted logic in `utils.py` or obfuscated commands bypass static scanners—requiring container isolation, read-only DB credentials, and human PR review.
- **"`mutation-check` `4/4` vs. real `mutmut` / `Stryker`?"**
  - *Honest answer:* `examples/mutation-check/` injects 4 targeted high-risk domain bugs (RBAC bypass, off-by-one boundary, negative subtotal, tax truncation) to prove assertions kill common business defects without adding heavy external plugins; on real TS/Python production repos, pair CI with automated AST-level mutators (`mutmut` / `Stryker`).
- **"1,500 SQLite rows in WAL mode vs. real production PostgreSQL?"**
  - *Honest answer:* SQLite WAL eliminates read/write blocking and caught real single-writer contention (`p95 ~606ms -> ~420ms`), **but** it still serializes all writes on one host lock and lacks Postgres MVCC row-level locking, connection-pool starvation, deadlocks across transactions, and read-replica lag.
- **"SauceDemo vs. chaotic production SPAs + releasing under PM pressure?"**
  - *Honest answer:* SauceDemo has fixed data/DOM. Real SPAs break on feature-flag combinations, AB tests, and dirty shared environments—requiring ephemeral tenant seeding, API setup helpers, and contract stubs. If a medium severity bug surfaces 2 hours before release: quantify blast radius + workaround, present facts (not fear) to PM/EM, ship only with explicit owner risk sign-off and hotfix plan if impact stays localized, or hold if data corruption/auth risk exists.

