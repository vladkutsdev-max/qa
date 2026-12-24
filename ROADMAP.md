# Roadmap

## Shipped

- [x] **`v0.1.0`:** Core Agent Skills (`requirements-review`, `pr-test-review`, `bug-report-writer`, `playwright-e2e`), HAR sanitizer, diff-risk analyzer, report summarizer, `qa-toolbox-mcp`, cross-platform installer, and starter templates.
- [x] **`v0.2.0`:** Flag-order-independent force-push & bulk `git add` guardrails (`hooks/qa_guard.py`), committed template lockfiles + strict `tsconfig.json`, split unit test suite, and Windows SQLite handle closing.
- [x] **`v1.0.0`:** Live SauceDemo E2E + `@axe-core/playwright` + bug reports (`18` specs), live Restful-Booker API + SQL checks (`10` checks), before/after flake-healing demo, GitHub Pages HTML report deployment, OpenAPI `contract_diff`, AI `cost_tracker`, `pr_comment`, `SECURITY.md`, `CHANGELOG.md`, `.pre-commit-config.yaml`, and `pyproject.toml` packaging.
- [x] **`v1.1.0`:** Formal Draft 2020-12 JSON Schemas (`schemas/`), SHA-256 analyzer caching (`cache.py`), synthetic PII audit (`testdata.py`), quarantine/promotion lifecycle (`flake_tracker.py`), `4/4` mutation-testing proof (`examples/mutation-check/`), real external OSS PR dogfooding (`encode/httpx`, `pallets/flask`), multi-model eval config (`evals/model_adapters.py`), `Dockerfile`/Devcontainer, coverage CI enforcement, and `TROUBLESHOOTING.md`.
- [x] **`v1.2.0`:** Organizational AI Enablement suite (`docs/AI_ENABLEMENT_STRATEGY.md`, `AI_METRICS.md`, `TEAM_TRAINING_AND_GOVERNANCE.md`), production LLM evaluation harness (`evals/llm_evaluations/`, `tools/qa-llm-eval`), end-to-end PR workflow with direct `orders.db` SQL checks (`examples/e2e-workflow/`), 3-class `30/30` flake healing, and formal threat model in `SECURITY.md`.
- [x] **`v1.3.0`:** Staging-scale 1,500-row seeding + 16-worker concurrent load/IDOR/WAL benchmark (`examples/e2e-workflow/perf/`), `verify-macos` CI trade-off docs, and QA Lead architectural/STAR interview defense kit (`docs/LAUNCH_POST.md`).
- [x] **`v1.4.0` (SOTA Platform Upgrade):** Single-source CLI + wheel asset bundling (`share/qa-toolbox` verified out-of-tree in CI), fixed target `.agents/hooks/qa_guard.py` hook installer, per-hunk Python AST + comment-safe JS/TS lexer + SARIF 2.1.0 (`sarif.py` + `action.yml`), OpenAPI YAML/`allOf`/`oneOf` + negative vector generator (`contract_diff.py`), Pydantic v2 + stdlib dual contracts (`models.py`), OpenTelemetry W3C `traceparent` correlation (`telemetry.py`), universal `qa-onboard` + custom plugin SPI (`onboard.py`, `plugins.py`), protocol-complete MCP server (dual framing, `inputSchema` validation, resources, prompts, `onboard_repository`), and `18`-case all-7-skill LLM eval suite.

## Next Planned Milestones

- [ ] **PyPI & GitHub Marketplace Publication:** Tag `v1.4.0`, publish `qa-toolbox` to PyPI for `uvx qa-toolbox`, and list `action.yml` on GitHub Marketplace.
- [ ] **Optional Native Tree-Sitter Grammar Extra:** Add optional `tree-sitter` language packs (`qa-toolbox[ast]`) for Go, Java, and C# method-body AST analysis alongside built-in Python AST + JS/TS lexical parsing.
