# Production LLM Evaluations (`evals/llm_evaluations/`)

Unlike deterministic routing or regex checks (`tools/eval-skills`), this framework evaluates **actual model QA reasoning quality** against ground-truth code diffs, requirement specs, and clean negative controls (`golden_dataset.json`).

---

## 1. What Is Measured (and How)

- **12 Ground-Truth Cases (`golden_dataset.json`):**
  - **8 defect-bearing cases (13 seeded defects):** IDOR access bypass (`CASE-01`), payment double-refund race + negative amount boundary (`CASE-02`), currency float rounding (`CASE-03`), SQL injection (`CASE-04`), non-constant-time HMAC + missing replay window (`CASE-05`), Playwright `waitForTimeout` + weakened assertion (`CASE-06`), breaking OpenAPI change (`CASE-07`), and ambiguous requirements (`CASE-08`).
  - **4 clean negative controls (`CASE-09`..`CASE-12`):** Well-tested `403`-protected APIs, `Decimal ROUND_HALF_UP` tax helpers, role-based Playwright Page Objects, and safe doc updates (`expected_defects: []`) to catch noisy false positives.
- **Zero-Hallucination Grounding Audit:** Every finding emitted by a model is checked deterministically against `valid_files` and `artifact_text`. Findings citing non-existent files or invented symbols earn **zero TP credit**, increment `hallucination_rate`, and count as **False Positives**.
- **Blind A/B Comparison (`AI OFF` vs `AI ON`):** Compares `baseline_ai_off.json` against `claude-sonnet-4`, `gemini-2.5-flash`, and `ollama/qwen2.5-coder:14b` using deterministic blinded slot hashes (`blind_ab_slots`) paired with human calibration metrics (`human_calibration.cohens_kappa`).
- **Multi-Run Consistency (`N=3`):** Measures pairwise Jaccard category/file agreement across 3 independent invocations per case.
- **Prompt Regression Gating:** Running `--check-regression` rejects any candidate prompt whose `F1` drops `> 0.03` or violates `Precision >= 0.80`, `Recall >= 0.80`, `Clean FPR <= 0.15`, `Hallucination <= 0.05`, or `Consistency >= 0.85` ([`scoring_rubric.json`](scoring_rubric.json)).

---

## 2. Recorded Replay Verification vs. Live Provider Runs

> **Transparency Note:** Default CI runs [`sample_runs/*.json`](sample_runs/) **recorded replay artifacts** offline with `$0.00` network cost so evaluation scoring, hallucination detection, and regression gates execute reproducibly on every commit. To benchmark a newly edited prompt against live models, invoke `--live-command`.

### Latest Recorded Benchmark Results (`python3 tools/qa-llm-eval`)

- **`baseline-ai-off-rules` (`AI OFF` Control):** Low false cost (`$0.00`), catches surface patterns (`SQLi`, `waitForTimeout`), misses semantic IDOR/idempotency/spec defects (`Recall 0.231`), triggers `0.250` clean-PR noise -> `F1 0.353`.
- **`claude-sonnet-4` (`v1.2.0`, 3 runs):** `Precision 0.923`, `Recall 0.923`, `F1 0.923`, `Clean FPR 0.000`, `Hallucination 0.000`, `Consistency 0.954` (`PASS`, Recall lift `+0.692` over `AI OFF`, F1 lift `+0.570`, human calibration `kappa=0.84`).
- **`gemini-2.5-flash` (`v1.2.0`, 3 runs):** `Precision 0.917`, `Recall 0.846`, `F1 0.880`, `Clean FPR 0.000`, `Hallucination 0.000`, `Consistency 0.944`, `$0.0030/case` (`PASS`, fastest cloud latency `1120ms`).
- **`ollama/qwen2.5-coder:14b` (Local Open-Weights):** `Precision 0.900`, `Recall 0.692`, `F1 0.783`, `Clean FPR 0.250`, `Hallucination 0.000`, `Consistency 0.889`, `$0.000` (`FAIL` standalone gate without pairing deterministic `qa-contract-diff` / rule checks).
- **`prompt_regression_candidate.json` (Rejected Experiment):** Caught cleanly by `--check-regression` due to fabricated citations (`payments/legacy_gateway.py`, `bypass_auth_guard_v2`), `Hallucination 0.286`, and `Clean FPR 0.500`.

---

## 3. CLI Usage

```bash
# Score recorded multi-model comparison + Blind A/B lift in Markdown
python3 tools/qa-llm-eval

# Verify prompt regression gate catches a degraded/hallucinating candidate (exits 1)
python3 tools/qa-llm-eval --check-regression evals/llm_evaluations/sample_runs/prompt_regression_candidate.json

# Optional live evaluation against an installed CLI provider
python3 tools/qa-llm-eval --live-command "claude -p '{prompt}'"
```
