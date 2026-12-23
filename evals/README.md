# Skill Evaluations (`evals/`)

Validating YAML frontmatter proves a skill *parses*, not that an agent *triggers* or *performs better* with it. This directory tests both:

1. **Modular Trigger Routing (`evals/triggers/<skill-name>.json`):**
   - Each skill keeps its own trigger eval file so contributors never collide on a single shared JSON file.
   - Scores prompt-to-frontmatter (`name` + `description`) alignment so weak or overlapping skill descriptions fail CI early.
2. **Deterministic Quality Fixtures (`quality_evals/`):**
   - Seeded buggy artifacts (e.g., `buggy_pr_sample.diff`) paired with expected detection rubrics (`pr_review_rubric.json`) verifying our deterministic QA analyzers catch auth/billing risks, missing tests, and anti-patterns.
3. **Optional Live LLM A/B Benchmarks:**
   - Run the prompts in `evals/triggers/` and `quality_evals/` through your preferred agent CLI with skill **OFF** vs **ON** to measure defect detection lift before merging major skill rewrites.

## Run Evaluations

```bash
python3 tools/eval-skills
```
