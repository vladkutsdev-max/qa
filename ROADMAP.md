# Roadmap

## Shipped

- [x] **`v0.1.0`:** Core Agent Skills (`requirements-review`, `pr-test-review`, `bug-report-writer`, `playwright-e2e`), HAR sanitizer, diff-risk analyzer, report summarizer, `qa-toolbox-mcp`, cross-platform installer, and starter templates.
- [x] **`v0.2.0`:** Flag-order-independent force-push & bulk `git add` guardrails (`hooks/qa_guard.py`), committed template lockfiles + strict `tsconfig.json`, split unit test suite, and Windows SQLite handle closing.
- [x] **`v1.0.0`:** Live SauceDemo E2E + `@axe-core/playwright` + bug reports (`17` specs), live Restful-Booker API + SQL checks (`10` checks), before/after flake-healing `10/10` demo, GitHub Pages HTML report deployment, OpenAPI `contract_diff`, AI `cost_tracker`, `pr_comment`, `SECURITY.md`, `CHANGELOG.md`, `.pre-commit-config.yaml`, and `pyproject.toml` packaging.
- [x] **`v1.1.0`:** Formal Draft 2020-12 JSON Schemas (`schemas/`), SHA-256 analyzer caching (`cache.py`), synthetic PII audit (`testdata.py`), quarantine/promotion lifecycle (`flake_tracker.py`), `4/4` mutation-testing proof (`examples/mutation-check/`), real external OSS PR dogfooding (`encode/httpx`, `pallets/flask`), multi-model eval config (`evals/model_adapters.py`), `Dockerfile`/Devcontainer, coverage CI enforcement, and `TROUBLESHOOTING.md`.

## Next Planned Milestones

- [ ] **Optional Local-Model Eval Runner Integration:** Add optional Ollama REST runner preset to verify open-weights model latency & rubric parity alongside cloud CLIs.
- [ ] **SAST / Dependency Risk Enrichment:** Optional integration mapping CVE advisories in lockfile diffs inside `diff_risk.py` to security test checklists.
- [ ] **GitHub Action Composite Wrapper:** Package `qa-diff-risk` + `qa-contract-diff` + `qa-pr-comment` as a reusable one-line `uses: vladkutsdev-max/qa@v1` PR gate action.
