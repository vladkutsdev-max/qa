# Evaluations (`evals/`)

Evaluating AI QA systems requires two **separate layers** that must never be conflated:

1. **Deterministic Routing & Static Rule Evals (`tools/eval-skills`)** — fast, `$0.00` checks validating keyword skill-routing coverage and static `qa-diff-risk` heuristic fixtures on every PR.
2. **Production LLM Evaluations ([`llm_evaluations/`](llm_evaluations/) / `tools/qa-llm-eval`)** — ground-truth precision/recall/F1, clean-PR false positive rate, artifact citation hallucination detection, repeat-run consistency (`N=3`), blind `AI ON` vs `AI OFF` A/B lift, and prompt regression gates.

---

## Section 1: Deterministic Heuristic Checks (`tools/eval-skills`)

| Heuristic Suite | What It Actually Checks (Non-LLM) | Current Result |
| :--- | :--- | :--- |
| **Keyword Routing Rules (`evals/triggers/`)** | Token/stem overlap routing across 7 skills × 2 prompts (14 rules) | **14 / 14 rules passed** |
| **Static Diff Heuristic Fixtures (`evals/quality_evals/`)** | Deterministic `diff_risk` / guard patterns on 4 diff fixtures | **4 / 4 fixtures passed** |

> **Important Distinction:** `14/14` and `4/4` above verify deterministic routing and rule heuristics—**not** live LLM accuracy. See Section 2 for actual model evaluation.

```bash
python3 tools/eval-skills
```

---

## Section 2: Production LLM Evaluation Framework ([`llm_evaluations/`](llm_evaluations/))

Scores model outputs against a 12-case ground-truth dataset (8 defect-bearing code/spec cases + 4 clean negative controls) using [`scoring_rubric.json`](llm_evaluations/scoring_rubric.json):

```bash
python3 tools/qa-llm-eval
python3 tools/qa-llm-eval --check-regression evals/llm_evaluations/sample_runs/prompt_regression_candidate.json
```

See [`llm_evaluations/README.md`](llm_evaluations/README.md) for recorded benchmark results across `baseline-ai-off-rules`, `claude-sonnet-4`, `gemini-2.5-flash`, and `ollama/qwen2.5-coder:14b`, plus optional `--live-command` invocation instructions using [`model_adapters.py`](model_adapters.py).
