# Proposed AI Enablement Metrics & ROI Model

> **Status: Proposed Economic Model (Illustrative Scenario — Not Customer Telemetry).**  
> The worked 30-developer / 5-QA scenarios in Section 3 are illustrative financial sensitivity models showing how review overhead and false positives dominate AI ROI. Only the tool metrics (`tools/qa-llm-eval`, `tools/qa-budget`, `examples/e2e-workflow/perf/`) reflect executed local/CI runs in this repository.

Measuring AI in QA purely by *"we write tests 40% faster"* misleads leadership. Faster authoring that floods reviewers with verbose boilerplate, misses real bugs, or introduces noisy PR alerts destroys engineering velocity and produces **negative ROI**.

---

## 1. Complete ROI Model (Factoring Review Overhead & Escaped Defects)

Net weekly value of the AI QA platform is defined as:

$$\text{Net Weekly Value} = \Delta V_{\text{escaped}} + \Delta V_{\text{eng\_time}} - C_{\text{review}} - C_{\text{fp\_triage}} - C_{\text{llm}} - C_{\text{maint}}$$

Where each term measures real organizational cost or savings over a reporting period:

| Term | Formula / Measurement | Why It Matters |
| --- | --- | --- |
| **$\Delta V_{\text{escaped}}$ (Avoided Incident Cost)** | $(\text{Baseline Escaped P1/P2 Bugs} - \text{Current}) \times \text{Avg Incident Cost}$ | Catching one payment/auth defect pre-merge often pays for months of tooling. |
| **$\Delta V_{\text{eng\_time}}$ (Cycle & Authoring Gain)** | $\text{Hours Saved in PR Risk Triage & Test Scaffolding} \times \text{Blended Hourly Cost}$ | Real time returned to product engineering and exploratory QA. |
| **$C_{\text{review}}$ (Human Review Overhead)** | $\text{PRs Reviewed} \times \text{Avg Minutes Inspecting/Editing AI Output} / 60 \times \text{Rate}$ | Unedited AI verbosity slows senior engineers down; must stay tightly bounded. |
| **$C_{\text{fp\_triage}}$ (False Positive Tax)** | $\text{False Positive Warnings} \times \text{Avg Minutes Investigated} / 60 \times \text{Rate}$ | High FPR erodes developer trust AND burns paid engineering hours. |
| **$C_{\text{llm}}$ (Inference & Runner Spend)** | $\sum (\text{Input/Output Tokens} \times \text{Model Rate}) + \text{CI Compute}$ | Enforced via `qa-budget` per-PR caps (`<= $0.15/PR`) and `qa-cache` deduplication. |
| **$C_{\text{maint}}$ (Suite Maintenance Delta)** | Hours/week repairing brittle AI-generated tests or eval golden datasets | Ensures short-term generation speed does not become long-term suite debt. |

---

## 2. Core Metric Definitions & Release Thresholds

### A. Business & Product Quality Outcomes
| KPI | Operational Definition | Baseline Target / SLA | Source |
| --- | --- | --- | --- |
| **Defect Containment Rate** | $\frac{\text{Pre-Prod Caught Defects}}{\text{Pre-Prod} + \text{Prod Escaped Defects}} \times 100\%$ | `>= 92%` on tracked flows | Issue tracker |
| **Escaped P1/P2 Defects** | Customer-impacting bugs found in prod per 100 merged PRs | Trending downward QoQ | Incident tracker |
| **PR Wait-on-QA Time** | Median hours from PR ready to QA risk/test verification | `-30%` vs. Week 0 baseline | Git / CI logs |
| **Flake Disruption Rate** | % of PR CI runs delayed by non-product test flakiness | `< 2.0%` via quarantine | `qa-flake-tracker` |

### B. AI System Quality Metrics (Measured by `tools/qa-llm-eval`)
| KPI | Formula | Production Gate | Why Required |
| --- | --- | --- | --- |
| **Precision** | $\frac{\text{TP}}{\text{TP} + \text{FP}}$ | **`>= 0.80`** | Prevents developers from ignoring noisy PR warnings |
| **Recall** | $\frac{\text{TP}}{\text{TP} + \text{FN}}$ | **`>= 0.80`** | Ensures real auth/boundary/concurrency regressions are caught |
| **False Positive Rate (FPR)** | $\frac{\text{Clean PRs/Claims Flagged Incorrectly}}{\text{Total Negative Ground-Truth Cases}}$ | **`<= 0.15`** | Directly protects developer focus and trust |
| **False Negative Rate (FNR)** | $1 - \text{Recall}$ | **`<= 0.20`** | Tracks dangerous misses on critical business logic |
| **Hallucination / Grounding Violation Rate** | $\frac{\text{Claims Citing Non-Existent File/Line/Symbol}}{\text{Total Emitted Claims}}$ | **`<= 0.05`** | Catches fabricated file paths or invented API behaviors |
| **Run-to-Run Consistency** | Agreement ratio across $N \ge 3$ repeated runs on identical diff | **`>= 0.85`** | Prevents flaky, non-deterministic AI guidance |

### C. Human Effort & Adoption Health
| KPI | Definition & Target | Warning Signal |
| --- | --- | --- |
| **Human Review Effort / PR** | Self-reported / PR-timer median minutes spent reviewing AI QA report + drafted tests (`<= 8 min`). | Spike `> 15 min` means prompts are too verbose or ungrounded. |
| **AI Suggestion Acceptance Rate** | $\frac{\text{AI Test Cases/Risks Kept or Edited}}{\text{Total Proposed}}$ — Healthy band: **`55% – 80%`**. | `< 40%` = noisy model; **`> 95%` = danger of blind rubber-stamping!** |
| **Weekly Active Adoption** | % of active squads running `qa-diff-risk` + PR QA workflow weekly (Day 60: `>= 60%`, Day 90: `>= 85%`). | Drop-off triggers immediate squad retrospective + FP audit. |
| **Cache Hit Ratio & Token Cost** | `qa-cache` skip rate (`>= 30%` on active PR pushes); median cost `<= $0.08/PR` (cap `$0.15/PR`). | Uncapped retries or non-diff prompts inflating spend. |

---

## 3. Worked Organizational Scenario (30 Developers, 5 QAs, 120 PRs/Week)

Assuming a blended engineering cost of **$90/hr** (`$1.50/min`), average avoided P1/P2 production incident cost of **$4,500** (engineering hotfix + rollback + QA verification + support triage), and average PR volume of **120 PRs/week** (~480 PRs/month).

### Scenario A: Well-Governed Rollout (Healthy Equilibrium)
- **Diff gating & caching (`qa-cache`):** Only 80 of 120 weekly PRs touch logic/API code (`$0.06/PR` avg via tiered routing) -> **$4.80/week (`~$20/mo`) LLM spend**.
- **Cycle & Authoring Gain ($\Delta V_{\text{eng\_time}}$):** Saves avg 22 min/PR across 80 code PRs (`29.3 hrs/wk` returned) = **+$2,640/wk**.
- **Human Review Overhead ($C_{\text{review}}$):** Avg 6 min/PR reviewing AI diff & suggested assertions (`8.0 hrs/wk`) = **-$720/wk**.
- **False Positive Triage ($C_{\text{fp\_triage}}$):** 10% FPR -> ~8 false flags/wk × 10 min triage (`1.3 hrs/wk`) = **-$120/wk**.
- **Maintenance ($C_{\text{maint}}$):** 3 hrs/wk updating golden evals & skills = **-$270/wk**.
- **Escaped Defect Impact ($\Delta V_{\text{escaped}}$):** Catches 1 P2 authorization/boundary defect every 2 weeks (`0.5 incident/wk` avoided) = **+$2,250/wk**.

$$\text{Net Weekly Value (Scenario A)} = \$2{,}250 + \$2{,}640 - \$720 - \$120 - \$5 - \$270 = \mathbf{+\$3{,}775/\text{week}\ (\sim\$15{,}100/\text{month})}$$

### Scenario B: Ungoverned "Prompt Everything" Rollout (Negative ROI Warning)
- Unfiltered verbose prompts run on all 120 PRs (`$0.35/PR`) -> **-$42/wk LLM**.
- High noise (`FPR = 38%`): 45 false warnings/wk × 12 min developer interruption (`9 hrs/wk`) -> **-$810/wk FP tax**.
- Bloated multi-hundred-line generated specs take 16 min/PR to clean (`32 hrs/wk`) -> **-$2,880/wk review overhead** exceeding authoring gains (`$2,200/wk`).
- Net productivity drops **-$1,490/week** even *before* developer disengagement and suite flakiness.

**Lead Takeaway:** The difference between **+$15k/month** and **negative ROI** is not which foundation model you buy—it is **deterministic pre-filtering, low FPR via golden evals, tight review standards, and per-PR cost governance**.

---

## 4. Prohibited "Vanity Metrics"

This toolkit explicitly forbids measuring team or AI performance using:
1. **Total number of AI-generated tests** (encourages redundant assertions that slow CI).
2. **Line coverage % alone without assertion/mutation validation** (green tests with missing checks give false confidence).
3. **Zero-edit AI acceptance rate** (nearly 100% blind acceptance signals reviewer fatigue, not model perfection).
