# Skill Evaluations (`evals/`)

Validating YAML frontmatter proves a skill *parses*, not that an agent *triggers* or catches real defects. This suite verifies both deterministically on every PR, and provides multi-model adapter configs for live A/B comparison.

## Latest Observed Results (`tools/eval-skills`)

| Suite | Coverage | Result |
| :--- | :--- | :--- |
| **Trigger Routing (`evals/triggers/`)** | 7 skills × 2 prompts (14 cases) | **14 / 14 passed (100%)** |
| **Quality Diff Fixtures (`evals/quality_evals/`)** | Billing refund, checkout race, auth/IDOR + OpenAPI drift, secret leak + untracked skip | **4 / 4 fixtures passed (100%)** |

## Multi-Model Provider Matrix ([`model_adapters.py`](model_adapters.py))

| Provider Config | Model / Engine | Execution Mode | Reproducible Cost | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `deterministic-baseline` | Token + `diff_risk` rubric | CI offline (default) | `$0.00` | Runs on every PR in ~100ms (`14/14` triggers, `4/4` fixtures) |
| `anthropic-claude` | `claude-sonnet-4` | Live A/B CLI + `qa-budget` | Tracked via [`cost_tracker.py`](../tools/qa_toolbox/cost_tracker.py) | Compare skill OFF vs ON before skill rewrites |
| `google-gemini` | `gemini-2.5-flash` | Live A/B CLI + `qa-budget` | Tracked via [`cost_tracker.py`](../tools/qa_toolbox/cost_tracker.py) | Low-latency vendor parity check |
| `ollama-local` | `ollama/qwen2.5-coder:14b` | Local / air-gapped | `$0.00` | Swappable open-weights fallback |

## Run Evaluations

```bash
python3 tools/eval-skills
```
