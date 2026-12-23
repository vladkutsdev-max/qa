# Skill Evaluations (`evals/`)

Validating YAML frontmatter proves a skill *parses*, not that an agent *triggers* or catches real defects. This suite tests both deterministically on every PR:

## Latest Observed Results (`tools/eval-skills`)

| Suite | Coverage | Result |
| :--- | :--- | :--- |
| **Trigger Routing (`evals/triggers/`)** | 7 skills × 2 prompts (14 cases) | **14 / 14 passed (100%)** |
| **Quality Diff Fixtures (`evals/quality_evals/`)** | Billing refund (`buggy_pr_sample.diff`), Checkout race (`checkout_race_sample.diff`), Auth/IDOR + OpenAPI (`auth_idor_api_sample.diff`), Hardcoded Stripe key + untracked skip (`secret_leak_skip_sample.diff`) | **4 / 4 fixtures passed (100%)** |

## Components

1. **Modular Trigger Routing (`evals/triggers/<skill-name>.json`):** Scores prompt-to-frontmatter alignment across all 7 skills so overlapping or weak descriptions fail CI early.
2. **Quality Defect Fixtures (`evals/quality_evals/*_rubric.json`):** Seeded buggy PR diffs paired with expected risk domain, anti-pattern, secret-leak, missing-test, and skill-routing rubrics.
3. **Optional Live LLM A/B Benchmarks:** Run the prompts in `evals/triggers/` and diffs in `evals/quality_evals/` through your agent CLI with skills OFF vs. ON before major skill rewrites.

## Run Evaluations

```bash
python3 tools/eval-skills
```
