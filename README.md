# Universal QA Engineering Toolkit (v2)

A modular, open-source Quality Engineering engine designed to drop into **any software project** across **Linux, macOS, and Windows**—from **Healthcare PII/HIPAA portals** and **Sync SaaS backends** to **Desktop + Web Insurance suites**, **Auto-Repair DMS lifecycles**, **Magento 2 e-commerce**, and **Angular/React ticket booking SPAs**.

It combines **deep multi-domain codebase discovery**, **AI placeholder hydration & missing-skill synthesis**, **auto-generated per-project MCP servers**, **strict Pydantic v2 agent output schemas**, **OpenTelemetry tracing + requirement traceability**, **deterministic guardrail hooks**, and **modular Agent Skills (`SKILL.md`)**.

## Repository Structure

```text
qa/
├── AGENTS.md                   # Single source of truth for QA engineering rules
├── CONTRIBUTING.md             # Contributor guide for adding skills, packs, templates & tools
├── pyproject.toml              # Package metadata & Pydantic v2 / OpenTelemetry deps
├── plugin.json & .claude-plugin/ # Native Antigravity, Gemini & Claude Code plugin manifests
├── hooks.json & hooks/         # Deterministic PreToolUse & Stop QA guardrails
├── skills/                     # 13 open-standard SKILL.md workflows (agentskills.io)
│   ├── repo-qa-onboarding/     # Deep Day-1 discovery, hydration & project MCP setup
│   ├── requirements-review/    # Ambiguities, edge cases & acceptance criteria before dev
│   ├── pr-test-review/         # PR diff coverage, races, & security review
│   ├── bug-report-writer/      # Sanitized, developer-ready defect reports
│   ├── api-contract-audit/     # OpenAPI/GraphQL/REST contract & RBAC audit
│   ├── playwright-e2e/         # Accessibility-first Playwright patterns (CLI-first)
│   ├── flaky-test-triage/      # Root-cause triage for CI flakiness
│   ├── pii-healthcare-qa/      # HIPAA/PII minimization, audit logs & synthetic fixtures
│   ├── sync-saas-qa/           # Eventual consistency, webhooks, idempotency & DLQ
│   ├── desktop-web-portal-qa/  # Hybrid Desktop (WPF/WinUI/Electron) + Web parity
│   ├── dms-lifecycle-qa/       # Auto-repair DMS RO/VIN/estimate/parts/invoice flows
│   ├── ecommerce-magento-qa/   # Magento 2 cart/checkout/MSI/GraphQL/webapi.xml
│   └── booking-concurrency-qa/ # Ticket booking seat locks, TTL races & venue timezones
├── packs/                      # 10 domain bundles installable via --pack
├── mcp/
│   ├── presets/                # cli-first (minimal), web-qa, and api-qa MCP presets
│   └── servers/qa-toolbox-mcp/ # 9-tool stdio MCP server (Pydantic + OpenTelemetry)
├── templates/                  # Day-1 starters (Playwright TS, Pytest/Schemathesis, k6, CI)
├── tools/                      # CLIs: install/hydrate, validate-output, qa-trace, new-skill, etc.
├── evals/triggers/             # Per-skill trigger routing evals + quality benchmarks
├── playbooks/                  # Battle-tested QA strategy, release & edge-case checklists
└── tests/                      # Automated unit, domain, Pydantic, OTel, hook & MCP tests
```

## Fast Apply on Any Project (1 Command)

### 1. Install Dependencies Once
```bash
git clone https://github.com/vladkutsdev-max/qa.git ~/qa
cd ~/qa && pip install -e ".[otel]"   # or: uv pip install -e ".[otel]"
```

*(For skills-only zero-clone install without hydration/MCP, run `npx skills add vladkutsdev-max/qa` or `gh skill install vladkutsdev-max/qa <skill>`.)*

### 2. Drop Into Any Product Repo & Hydrate
```bash
cd /path/to/any-product-repo

# Deep-scan codebase, install matching domain pack/skills/hooks/AGENTS.md,
# generate tailored `.agents/mcp/project_mcp.py`, and hydrate placeholders via AI CLI:
python3 ~/qa/bin/install.py --hydrate --cli auto --agent all --target .
```

Supported `--cli` options: `auto`, `claude`, `codex`, `gemini`, `copilot`, or `prompt-only` (generates `.agents/hydration-prompt.md` so you can inspect or paste it into any agent and apply the structured output with `python3 ~/qa/tools/qa-hydrate apply --target . --bundle out.json`).

What `--auto` / `--hydrate` creates inside your target project:
* `.agents/discovery.json` — Pydantic-validated `ProjectDiscoveryReport` (languages, frameworks, surfaces, domains, PII signals, routes, entities, `uncovered_technologies`)
* `.agents/qa-context.md` — Hydrated product QA cheat sheet (or explicit `{{PLACEHOLDERS}}` ready for AI fill)
* `.agents/mcp/project_mcp.py` + `.mcp.json` — Auto-generated **project-specific MCP server** (`get_project_qa_profile`, `list_project_routes_and_entities`, `run_project_smoke_tests`, `generate_domain_test_fixtures`, `record_project_traceability`) alongside `qa-toolbox`
* `.agents/skills/` (+ `.claude/`, `.cursor/`, `.github/`, `.codex/` links) — Including newly synthesized `SKILL.md` files for any non-standard technology
* `.agents/hooks.json` + `.agents/hooks/qa_guard.py` — Deterministic secret/HAR & test anti-pattern gates
* `.agents/telemetry/traces.jsonl` + `.agents/traceability.db` — OpenTelemetry W3C traces (plus optional `OTEL_EXPORTER_OTLP_ENDPOINT` export) and requirement-to-test traceability

## Pydantic Validation & OpenTelemetry Traceability

```bash
# Export any strict QA JSON Schema for structured agent output (--json-schema)
python3 ~/qa/tools/qa-validate-output --list-schemas
python3 ~/qa/tools/qa-validate-output --json-schema BugReport

# Validate an agent's JSON output (blocks unmasked JWTs/tokens/secrets in BugReport!)
python3 ~/qa/tools/qa-validate-output --schema BugReport --input bug.json

# Record & query requirement-to-test traceability links (with OTel trace_id)
python3 ~/qa/tools/qa-trace record --req PROJ-104 --risk dms-autorepair --tests test_ro_checkout --status passed
python3 ~/qa/tools/qa-trace query --req PROJ-104
```

## Verify This Toolkit

```bash
python3 -m unittest discover -s tests -v
python3 tools/validate-skills skills
python3 tools/eval-skills
python3 tools/qa-doctor --target .
```
