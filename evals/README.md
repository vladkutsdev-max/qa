# Skill Evaluations (`evals/`)

Validating YAML frontmatter proves a skill *parses*, not that an agent *triggers* or *performs better* with it. This directory tests both:

1. **Deterministic Trigger Routing (`trigger_evals.json`):**
   - Verifies every skill in `skills/` has positive and contrastive prompts.
   - Scores prompt-to-frontmatter (`name` + `description`) alignment so weak or overlapping skill descriptions fail CI early.
2. **Deterministic Quality Fixtures (`quality_evals/`):**
   - Seeded buggy artifacts (e.g., `buggy_pr_sample.diff`) paired with expected detection rubrics (`pr_review_rubric.json`) verifying our deterministic QA analyzers catch auth/billing risks, missing tests, and anti-patterns.
3. **Optional Live LLM A/B Benchmarks:**
   - Run the prompts in `trigger_evals.json` and `quality_evals/` through your preferred agent CLI (`claude -p`, `codex`, or Antigravity CLI) with skill **OFF** vs **ON** to measure defect detection lift before merging major skill rewrites.

## Run Evaluations

```bash
./tools/eval-skills
```
