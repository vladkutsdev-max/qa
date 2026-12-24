# Roadmap

## Shipped

- [x] **`v0.1.0`:** Core Agent Skills (`requirements-review`, `pr-test-review`, `bug-report-writer`, `playwright-e2e`), HAR sanitizer, diff-risk analyzer, report summarizer, `qa-toolbox-mcp`, cross-platform installer, and starter templates.
- [x] **`v0.2.0`:** Flag-order-independent force-push & bulk `git add` guardrails (`hooks/qa_guard.py`), committed template lockfiles + strict `tsconfig.json`, split unit test suite, and Windows SQLite handle closing.
- [x] **`v1.0.0`:** Live SauceDemo E2E + `@axe-core/playwright` + bug reports (`17` specs), live Restful-Booker API + SQL checks (`10` checks), before/after flake-healing `10/10` demo, GitHub Pages HTML report deployment, OpenAPI `contract_diff`, AI `cost_tracker`, `pr_comment`, `SECURITY.md`, `CHANGELOG.md`, `.pre-commit-config.yaml`, and `pyproject.toml` packaging.
- [x] **`v1.1.0`:** Formal Draft 2020-12 JSON Schemas (`schemas/`), SHA-256 analyzer caching (`cache.py`), synthetic PII audit (`testdata.py`), quarantine/promotion lifecycle (`flake_tracker.py`), `4/4` mutation-testing proof (`examples/mutation-check/`), real external OSS PR dogfooding (`encode/httpx`, `pallets/flask`), multi-model eval config (`evals/model_adapters.py`), `Dockerfile`/Devcontainer, coverage CI enforcement, and `TROUBLESHOOTING.md`.
- [x] **`v1.2.0`:** Organizational AI Enablement suite (`docs/AI_ENABLEMENT_STRATEGY.md`, `AI_METRICS.md`, `TEAM_TRAINING_AND_GOVERNANCE.md`), production LLM evaluation harness (`evals/llm_evaluations/`, `tools/qa-llm-eval`), end-to-end PR workflow with direct `orders.db` SQL checks (`examples/e2e-workflow/`), 3-class `30/30` flake healing, consistent `18`-test / `5`-bug SauceDemo docs, and formal threat model in `SECURITY.md`.
- [x] **`v1.3.0`:** Staging-scale 1,500-row seeding + 16-worker concurrent load/IDOR/WAL benchmark (`examples/e2e-workflow/perf/`), `verify-macos` CI trade-off docs, and QA Lead architectural/STAR interview defense kit (`docs/LAUNCH_POST.md`).
- [x] **Staged Unreleased (`day1`–`day3`):** Tool-first `README` & `docs/career/` split, `verify-macos` `workflow_dispatch` fix, Python AST `blocking`/`advisory` checks in `diff_risk.py`, clean Python API (`qa_toolbox`), composite `action.yml`, 8-PR OSS dogfood benchmark, and per-skill eval breakdown.

## Next Planned Milestones

- [ ] **Optional Local-Model Eval Runner Integration:** Add optional Ollama REST runner preset to verify open-weights model latency & rubric parity alongside cloud CLIs.
- [ ] **SAST / Dependency Risk Enrichment:** Optional integration mapping CVE advisories in lockfile diffs inside `diff_risk.py` to security test checklists.
