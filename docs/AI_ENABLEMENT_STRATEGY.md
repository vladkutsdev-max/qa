# Proposed AI Enablement Strategy (Reference Framework)

> **Status: Proposed Reference Framework — Not an Audited Commercial Case Study.**  
> This document describes a structured rollout model (`30–100` engineers) inferred from QA engineering patterns and paired with tools in this repository. Numbers labeled as pilot targets or org timelines are *proposals* to adapt to your company—only CLI/eval benchmarks in [`examples/`](../examples/) and [`evals/`](../evals/) were executed in this repo.

| Element | What Was Actually Measured Here | What Is Proposed Organizational Design |
| --- | --- | --- |
| **Guardrails & Parsing** | `qa-diff-risk`, `qa-contract-diff`, `har-sanitizer`, `qa-budget` run deterministically in CI | Embedding those CLI checks before agent execution across squads |
| **Model Quality** | 12-case golden dataset Precision/Recall/FPR/Hallucination harness (`tools/qa-llm-eval`) | Calibrating org-specific historical PR golden sets per squad |
| **Team Adoption** | *Not measured against external commercial teams yet* | 30/60/90-day rollout gates, RACI, training labs, change management |

---

## 1. Pre-Rollout Baseline Assessment (Week 0 Audit)

Before introducing AI tooling to any squad, the QA Lead establishes a 2-week empirical baseline across five dimensions so process bottlenecks—not AI novelty—drive automation priorities:

| Dimension | Baseline Signal Collected | Target Pain Point It Exposes |
| --- | --- | --- |
| **PR QA Cycle Time** | Median hours from PR ready-for-review to QA/test sign-off | Slow manual diff reading and missing test-impact awareness |
| **CI Flake Burden** | % of CI builds retried or failing on non-product flakiness | Selector fragility, async timing races, shared test state |
| **Review & Maintenance Overhead** | Engineering hours/week spent updating brittle E2E suites | Locator rot, duplicated scaffolding, weak abstractions |
| **Defect Containment & Escapes** | Pre-release defects caught vs. P1/P2 production incidents per release | Missing negative/auth/boundary cases and contract drift |
| **Test Intent Clarity** | % of PRs with linked requirement IDs and negative-path assertions | Ambiguous specs entering development untested |

**Prioritization Rule:** Never start by asking AI to "generate a full E2E suite from scratch." Target high-volume, deterministic-verifiable bottlenecks first: PR risk scoping, requirement ambiguity review, API contract drift detection, and flaky failure triage.

---

## 2. Target Operating Model: Deterministic vs. AI vs. Human Ownership

Every QA activity falls into one of three strict execution tiers. Separating **parsing/gating** (deterministic), **reasoning/drafting** (AI), and **accountability/sign-off** (human) prevents fragile prompts from owning release safety.

| Process Area | Deterministic Tooling (Zero LLM) | AI-Assisted (Draft / Triage Only) | Human Engineering Owner (Mandatory Gate) |
| --- | --- | --- | --- |
| **PR Change Analysis** | `qa-diff-risk` file & path risk scoring; `qa-contract-diff` breaking OpenAPI schema check | Summarize business logic risk; list candidate negative & boundary scenarios | Developer + QA review top risks; confirm scope of regression tests |
| **Requirements Review** | Schema lint for acceptance criteria completeness | Flag ambiguous terms ("fast", "valid"), missing error codes, state gaps | Product Manager + QA Lead resolve ambiguity before implementation |
| **Test Authoring** | Project templates (`playwright-ts`, `api-pytest`), synthetic fixture validator (`qa-testdata`) | Draft Playwright/pytest tests from accepted spec + diff context | Engineer runs locally, applies mutation/repro check, and approves PR |
| **Flake Management** | `qa-flake-tracker` repeated-failure detection & `@quarantine` lifecycle | Propose patch from sanitized trace (e.g., locator + network wait) | QA Engineer verifies `10/10` repeat stability; prohibits assertion weakening |
| **Artifact & PII Safety** | `har-sanitizer` stripping tokens/cookies/emails; `qa_guard.py` hook; `.pre-commit` | Summarize sanitized failure logs for PR comments | Security/QA audits bypasses against threat model ([`SECURITY.md`](../SECURITY.md)) |
| **Release Governance** | CI workflow (`verify`, coverage floor, `qa-budget` spend check) | Consolidate PR risk, contract drift, and test pass rates into draft summary | **QA Lead / Release Manager owns final Go/No-Go sign-off** |

### Processes Explicitly Prohibited from Autonomous AI Execution

1. **Production release Go/No-Go decisions and hotfix approvals.**
2. **Weakening, deleting, or skipping assertions (`test.skip`, loosening status codes)** without a linked human-approved bug ticket.
3. **Production data inspection or un-sanitized PII/HAR ingestion** by external LLMs.
4. **Auto-merging PRs or closing security/authorization (IDOR/RBAC) tickets.**
5. **Evaluating business risk tolerance** (e.g., shipping a known checkout rounding bug during a high-traffic release).

---

## 3. 30 / 60 / 90-Day Rollout Plan

Designed for a **30–100 engineer organization** (modeled below as 5–8 product squads with 1 embedded or shared QA engineer per squad).

### Days 1–30: Guardrails, Calibration & Single-Squad Shadow Pilot
- **Scope:** 1 pilot squad (~6 developers, 1 senior QA champion, 1 cooperative EM).
- **Technical Actions:**
  - Wire [`SECURITY.md`](../SECURITY.md) guardrails (`qa_guard.py`, `har-sanitizer`, read-only DB rules) and per-PR spend cap (`qa-budget <= $0.15/PR`).
  - Curate 10–15 historical organization PRs + bugs into [`evals/llm_evaluations/`](../evals/llm_evaluations/) to establish model Precision/Recall/FPR baselines before turning CI comments on.
  - Enable `qa-diff-risk` + AI Risk Report in **advisory/shadow mode** (logged to artifacts/channel only—no blocking PR checks and no noisy bot spam yet).
- **Organizational Actions:** Run Week 0 baseline audit; partner with pilot EM to agree on non-vanity success metrics ([`AI_METRICS.md`](./AI_METRICS.md)).
- **Day-30 Exit Gate (Go/No-Go to expand):**
  - Golden-set evaluation achieves **Precision ≥ 0.80**, **Recall ≥ 0.80**, **Hallucination Rate ≤ 0.05**.
  - Added CI wall-clock time `< 120 seconds` per PR.
  - Pilot QA champion and 2 developers sign off that advisory comments surface actionable gaps rather than boilerplate noise.

### Days 31–60: Multi-Squad Expansion & Developer Enablement
- **Scope:** 3–4 squads (~30 developers, 4–5 QAs).
- **Technical Actions:**
  - Turn on collapsible `qa-pr-comment` on PRs across participating squads (triggered only on code/API paths via `qa-cache` hash checks to avoid duplicate runs on doc-only edits).
  - Introduce requirement ambiguity auditing during backlog refinement and `qa-flake-tracker` quarantine workflow for intermittent CI specs.
  - Mandate mutation verification (`qa-mutation-check` or manual defect injection check) for AI-drafted tests on critical flows (auth, payments, state transitions).
- **Organizational Actions:**
  - Deliver 2-hour hands-on onboarding workshop ([`TEAM_TRAINING_AND_GOVERNANCE.md`](./TEAM_TRAINING_AND_GOVERNANCE.md)).
  - Hold weekly 30-minute **AI QA Calibration Office Hours** reviewing real false positives and poor generated tests—converting misses directly into updated golden eval cases.
- **Day-60 Exit Gate:**
  - **≥ 60% weekly active usage** across pilot squads.
  - **False Positive Rate ≤ 15%** in real developer feedback on PR comments.
  - Zero production incidents caused by unreviewed or weakened AI-generated tests.

### Days 61–90: Org-Wide Standardization, Governance & Executive ROI Review
- **Scope:** Full engineering org (50–100 engineers).
- **Technical Actions:**
  - Standardize repository starter pack (`qa-init` / reusable GitHub Actions workflow) and centralized QA Knowledge Base (`skills/`, org-specific domain rules, regression traceability schema).
  - Enforce automated prompt regression checks (`qa-llm-eval`) before any change to `skills/*/SKILL.md` or model version merges to `main`.
  - Publish automated bi-weekly ROI & quality telemetry dashboard per [`AI_METRICS.md`](./AI_METRICS.md).
- **Organizational Actions:**
  - Conduct **Day-90 Executive & EM Review** comparing Day 0 vs. Day 90 baseline: net engineering hours saved *after* review overhead, escaped defect deltas, and total AI compute cost.
  - Decide explicitly for each workflow: **Scale**, **Re-tune Prompts**, or **Deprecate**.

---

## 4. Roles & RACI Matrix

| Activity | QA Lead (Enablement) | Squad QA Engineers | Developers | DevOps / Platform | Eng. Managers / PM |
| --- | --- | --- | --- | --- | --- |
| AI QA Architecture, Skills & Evals Governance | **A / R** | C | C | C | I |
| CI Pipelines, Caching, Cost Caps & Secret Scanning | C | I | I | **A / R** | I |
| Requirement Ambiguity Audit in Refinement | C | **R** | C | — | **A** (PM) |
| PR Risk Review & Authoring Negative/Boundary Tests | I | **C / R** | **A / R** | — | I |
| Reviewing & Approving AI-Generated Test Diffs | C | **A / R** | **R** | — | I |
| Quarantine Promotion / Flake Root-Cause Fixes | **A** | **R** | **R** (app race fixes) | I | C (capacity) |
| Release Go/No-Go & Risk Acceptance | **R** | C | C | I | **A** (EM/Release) |
| Adoption Metrics, Training & Quarterly ROI Audit | **A / R** | C | I | I | **C / I** |

*(**A** = Accountable, **R** = Responsible, **C** = Consulted, **I** = Informed)*

---

## 5. Change Management & Managing Team Resistance

In real engineering teams, initial resistance usually comes from four valid concerns rather than stubbornness:

| Failure / Resistance Pattern | Underlying Root Cause | Concrete Mitigation |
| --- | --- | --- |
| **"The PR bot is noisy spam I immediately collapse."** | Uncalibrated prompts flagging style issues or already-tested paths (`FPR > 20%`). | Hard **FPR ≤ 15% SLA**: if a skill crosses 20% noisy comments over two weeks, switch it back to silent logging until golden eval precision recovers. |
| **"AI generates huge bloated test files nobody wants to read."** | Unbounded prompts optimizing for line count instead of risk boundaries. | Limit AI drafts to concise high-risk scenarios mapped to `REQ-*` IDs; **ban** measuring "tests generated" or "lines added" as KPIs. |
| **"Senior QA feels replaced or turned into prompt janitor."** | Positioning AI as a QA replacement instead of leverage. | Elevate QA engineers into **Risk Architects & Eval Owners**: QAs define domain invariants, adversarial boundaries, and golden datasets that AI cannot invent independently. |
| **"Devs blindly accept green AI tests that pass with broken code."** | Treating `git diff` + green CI as sufficient proof. | Enforce human review checklist (`AGENTS.md` Rule #6): every new AI-drafted test on high-risk logic requires verifying a failure against a broken state or mutation. |

---

## 6. QA Organization Maturity Model & Release Governance

### Maturity Progression

| Level | Stage | Characteristics | Exit Criteria to Advance |
| --- | --- | --- | --- |
| **L1** | **Ad-Hoc Prompting** | Individuals copy code/logs into chat UIs; inconsistent locators; leakage risk; zero metrics. | Adopt `har-sanitizer`, `qa_guard.py`, and shared coding rules. |
| **L2** | **Guardrailed Copilot** | Versioned `skills/`, repo templates, safe synthetic fixtures, deterministic CI checks (`qa-diff-risk`). | Golden dataset eval harness live; pilot squad positive feedback. |
| **L3** | **Integrated CI Risk Engine** | Diff-aware PR comments with caching & budget caps; requirements traceability; systematic flake quarantine. | Multi-squad adoption ≥ 60%; measurable containment & turnaround gains. |
| **L4** | **Closed-Loop Quality Platform** | Prompt/model upgrades gated by automated regression evals; escaped defects automatically feed back into new golden cases and CI invariants. | Sustained net-positive ROI audited quarterly across the org. |

### Technical Debt Prioritization & Release Governance

- **Test Debt Triage Rule:** Rank flaky/missing coverage using **2×2 Risk Impact = (Weekly Module Churn) × (Customer/Revenue Blast Radius)**. Address top-right modules (auth, checkout, data migrations) with dedicated 15% sprint capacity before optimizing low-churn UI chrome.
- **Standard Release Readiness Gate:** Every production release requires:
  1. `0` unresolved `HIGH`/`CRITICAL` findings on `qa-diff-risk` or `qa-contract-diff` without explicit human risk acceptance.
  2. `0` newly introduced un-quarantined flakes; quarantine age `< 14 days` or backed by a scheduled fix ticket.
  3. Direct traceability coverage verified on all `REQ-*` items tagged `release-critical`.
  4. Named human engineer sign-off recorded in PR/release ticket (illustrated in [`examples/e2e-workflow/HUMAN_SIGNOFF_TEMPLATE.md`](../examples/e2e-workflow/HUMAN_SIGNOFF_TEMPLATE.md)).
