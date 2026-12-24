# Production LLM Evaluation Harness (`evals/llm_evaluations/`)

Unlike deterministic keyword routing (`tools/eval-skills`), this harness evaluates **model defect detection, hallucination grounding, repeat-run stability, and prompt regressions** against an 18-case ground-truth corpus covering **all 7 Agent Skills** ([`golden_dataset.json`](golden_dataset.json)).

---

## 1. Important Statistical & Offline Fixture Transparency

> **Synthetic Fixture vs. Live Model Runs:** Default CI runs [`sample_runs/*.json`](sample_runs/) **synthetic offline fixtures (`execution_mode: synthetic_harness_fixture`)** at `$0.00` network cost so the scoring math, file/symbol hallucination detector, per-skill table, `N=3` Jaccard stability, Blind A/B slots, and `--check-regression` gate are verified deterministically.  
> **Do not treat fixture F1 scores on 18 seeded cases as statistically significant benchmarks of Claude vs. Gemini:** 18 cases (11 buggy + 7 clean controls) have wide confidence intervals and risk overfitting if tuned manually. Run `--live-command` against a larger org-specific PR dataset (`>= 50` PRs) with real multi-rater human review before calculating inter-rater Cohen's kappa (`scoring_rubric.json` target `>= 0.75`).

---

## 2. What the Harness Measures

- **18 Tagged Cases (`golden_dataset.json`):** 11 defect-bearing cases (17 seeded defects across all 7 skills: `pr-test-review`, `api-contract-audit`, `playwright-e2e`, `requirements-review`, `bug-report-writer`, `flaky-test-triage`, `repo-qa-onboarding`) + 7 clean negative controls (`expected_defects: []`) to catch clean-PR noise.
- **Deterministic Hallucination Audit:** Every finding citing a file absent from `valid_files` or a symbol absent from `artifact_text` earns zero TP credit, increments `hallucination_rate`, and counts as a **False Positive**.
- **Blind `AI ON` vs `AI OFF` Slots & Stability:** Computes deterministic blinded slots (`blind_ab_slots`) and `N=3` pairwise Jaccard similarity across repeat runs.
- **Per-Skill Breakdown & Prompt Regression Gate:** `--check-regression` rejects any candidate whose `F1` drops `> 0.03` or breaks thresholds in [`scoring_rubric.json`](scoring_rubric.json), while printing per-skill Precision/Recall/F1 (`requirements-review` currently surfaces weaker `0.750` F1 on fixture checks).

---

## 3. CLI Usage

```bash
# Run offline scoring harness + per-skill breakdown over synthetic fixtures
python3 tools/qa-llm-eval

# Verify regression gate rejects an ungrounded/hallucinating candidate (exits 1)
python3 tools/qa-llm-eval --check-regression evals/llm_evaluations/sample_runs/prompt_regression_candidate.json

# Run live evaluation against your installed model CLI (replace fixtures with live outputs)
python3 tools/qa-llm-eval --live-command "claude -p '{prompt}'"
```
