# Reusable QA Engineering Toolkit

A modular, open-source Quality Engineering toolkit designed to drop into any software project on Day 1. It brings together portable AI **Agent Skills** (`SKILL.md`), **agent role definitions**, **MCP presets and a custom zero-dependency QA MCP server**, **project starter templates**, **deterministic CLI tools**, and **senior QA playbooks**.

## Repository Structure

```text
qa/
├── AGENTS.md                  # Core QA principles for AI coding agents
├── skills/                    # Open-standard SKILL.md workflows (agentskills.io)
│   ├── requirements-review/   # Turn tickets/PRDs into edge cases & test ideas before dev
│   ├── pr-test-review/        # Audit PR diffs for missing coverage, races, & security gaps
│   ├── bug-report-writer/     # Turn raw notes, logs, & HARs into crisp repro reports
│   ├── api-contract-audit/    # Review OpenAPI/REST specs for validation, auth, & drift
│   ├── playwright-e2e/        # Opinionated Playwright patterns (a11y locators, fixtures)
│   └── flaky-test-triage/     # Diagnose root causes of CI flakiness systematically
├── agents/                    # Specialized agent personas & Playwright healer guardrails
├── mcp/
│   ├── presets/               # Ready-to-adapt MCP configs (Playwright, Chrome DevTools, API)
│   └── servers/
│       └── qa-toolbox-mcp/    # Zero-dependency stdio MCP server for QA automation tasks
├── templates/                 # Copy-ready Day-1 starters & CI workflows
│   ├── playwright-ts/         # Playwright + TypeScript + console/pageerror fixture starter
│   ├── api-pytest/            # Pytest + httpx + Schemathesis contract starter
│   ├── k6-smoke/              # k6 performance smoke threshold template
│   └── github-actions/        # PR smoke gate & nightly sharded regression workflows
├── tools/                     # Deterministic CLI scripts (also power qa-toolbox-mcp)
│   ├── har-sanitizer          # Redacts auth headers, cookies, JWTs, & secrets in .har files
│   ├── report-summary         # Summarizes & clusters JUnit XML / Playwright JSON reports
│   └── validate-skills        # Validates SKILL.md files against the Agent Skills spec
├── playbooks/                 # Checklists & templates forged from real-world production bugs
├── bin/install.sh             # Installs selected skills/templates into any project repo
└── tests/                     # Automated unit & end-to-end MCP stdio protocol tests
```

## Quick Start: Reuse in Any Project

Clone this repository once on your workstation:

```bash
git clone https://github.com/vladkutsdev-max/qa.git ~/qa
```

Install only what a project needs using `bin/install.sh`:

```bash
# List everything available
~/qa/bin/install.sh --list

# Install specific skills + Playwright starter into a TypeScript web app
~/qa/bin/install.sh \
  --skills requirements-review,pr-test-review,playwright-e2e,flaky-test-triage \
  --template playwright-ts \
  --agent agents \
  --target ~/work/my-web-app

# Symlink skills instead of copying so updates stay live across all your repos
~/qa/bin/install.sh --skills all --agent claude --symlink --target ~/work/my-api
```

Supported `--agent` targets:
* `agents` -> `.agents/skills/` (Antigravity, universal open standard)
* `claude` -> `.claude/skills/`
* `cursor` -> `.cursor/skills/`
* `copilot` -> `.github/skills/`
* `codex` -> `.codex/skills/`

## Deterministic CLI Tools

All scripts run with standard Python 3.10+ (`python3`) and zero third-party dependencies:

```bash
# Sanitize a browser .har capture before attaching it to Jira/GitHub
./tools/har-sanitizer --in capture.har --out capture.sanitized.har --inspect

# Summarize a JUnit XML or Playwright JSON report and cluster identical errors
./tools/report-summary --input test-results/results.json --markdown

# Validate all SKILL.md files against the Agent Skills specification
./tools/validate-skills skills
```

## Custom MCP Server (`qa-toolbox-mcp`)

[`mcp/servers/qa-toolbox-mcp/server.py`](mcp/servers/qa-toolbox-mcp/server.py) exposes the QA utilities above over standard **stdio JSON-RPC MCP**:

* `summarize_test_report` — Parse JUnit XML or Playwright JSON, rank slowest specs, and cluster failures by error signature.
* `sanitize_har_file` — Redact tokens, cookies, API keys, passwords, and JWTs from `.har` captures.
* `inspect_har_errors` — Surface 4xx/5xx responses, slow requests, mixed content, and potential unmasked token leaks.
* `generate_edge_case_inputs` — Generate boundary and negative test vectors (`strings`, `unicode`, `dates`, `numbers`, `emails`, `urls`, `files`).
* `validate_agent_skills` — Lint `SKILL.md` directories for spec compliance.

See [`mcp/README.md`](mcp/README.md) for client configuration examples and context-budget tips.

## Verify This Toolkit

Run the test suite and skill/config validators locally:

```bash
python3 -m unittest discover -s tests -v
./tools/validate-skills skills
```
