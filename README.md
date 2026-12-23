# Reusable QA Engineering Toolkit

A modular, open-source Quality Engineering toolkit designed to drop into any software project in seconds. It combines **zero-clone Agent Skills (`SKILL.md`)**, **plugin packaging (`plugin.json`, `.claude-plugin/`)**, **deterministic guardrail hooks (`hooks.json`)**, **a 7-tool zero-dependency QA MCP server**, **auto-detect project bootstrapping (`--auto`, `--doctor`)**, **skill trigger/quality evals (`evals/`)**, **day-1 starter templates**, and **senior QA playbooks**.

## Repository Structure

```text
qa/
├── AGENTS.md                  # Single source of truth for QA engineering rules
├── plugin.json                # Antigravity / Gemini native plugin manifest
├── .claude-plugin/            # Claude Code plugin manifest
├── hooks.json & hooks/        # Deterministic PreToolUse & Stop QA guardrails
├── mcp_config.json            # Default plugin MCP config for qa-toolbox-mcp
├── skills/                    # Open-standard SKILL.md workflows (agentskills.io)
│   ├── repo-qa-onboarding/    # Day-1 stack discovery -> qa-context.md & seed.spec.ts
│   ├── requirements-review/   # Turn tickets/PRDs into edge cases & test ideas before dev
│   ├── pr-test-review/        # Audit PR diffs for missing coverage, races, & security gaps
│   ├── bug-report-writer/     # Turn raw notes, logs, & HARs into crisp repro reports
│   ├── api-contract-audit/    # Review OpenAPI/REST specs for validation, auth, & drift
│   ├── playwright-e2e/        # Opinionated Playwright patterns (a11y locators, CLI-first)
│   └── flaky-test-triage/     # Diagnose root causes of CI flakiness systematically
├── agents/                    # Specialized agent personas & Playwright healer guardrails
├── mcp/
│   ├── presets/               # cli-first (minimal), web-qa, and api-qa MCP presets
│   └── servers/
│       └── qa-toolbox-mcp/    # Zero-dependency stdio MCP server (7 QA tools)
├── templates/                 # Copy-ready Day-1 starters & CI workflows
│   ├── playwright-ts/         # Playwright + TypeScript + console/pageerror fixture starter
│   ├── api-pytest/            # Pytest + httpx + Schemathesis contract starter
│   ├── k6-smoke/              # k6 performance smoke threshold template
│   └── github-actions/        # PR smoke gate & nightly sharded regression workflows
├── tools/                     # Deterministic CLI scripts (also power qa-toolbox-mcp)
│   ├── har-sanitizer          # Redacts auth headers, cookies, JWTs, & secrets in .har files
│   ├── report-summary         # Summarizes & clusters JUnit XML / Playwright JSON reports
│   ├── qa-diff-risk           # Classifies git diffs by risk domain & test anti-patterns
│   ├── qa-doctor              # Verifies Python, git, skills, hooks, MCP, & secret hygiene
│   ├── eval-skills            # Runs deterministic skill trigger & quality-fixture evals
│   └── validate-skills        # Validates SKILL.md files against the Agent Skills spec
├── evals/                     # Skill trigger routing & seeded PR quality benchmarks
├── playbooks/                 # Checklists & templates forged from real-world production bugs
├── bin/install.sh             # Auto-detect & multi-agent installer (--auto, --doctor, --all)
└── tests/                     # Automated unit, hook, eval, installer, & MCP stdio tests
```

## Fast Apply on Any Project (2026 Workflows)

### Option A: Zero-Clone Skill Install (Any AI Agent)
Install skills directly from GitHub without cloning first:

```bash
# Universal Skills CLI (Claude Code, Cursor, Codex, Antigravity, Copilot, Gemini CLI)
npx skills add vladkutsdev-max/qa

# Or install a single skill via GitHub CLI
gh skill install vladkutsdev-max/qa pr-test-review
```

### Option B: Full Auto-Detect Bootstrap (Skills + Rules + Hooks + MCP + Starters)
Clone once on your workstation and apply everything tailored to any repository in one command:

```bash
git clone https://github.com/vladkutsdev-max/qa.git ~/qa

# Auto-detect stack, install matching skills, AGENTS.md, hooks.json, cli-first/web/api MCP, & templates
~/qa/bin/install.sh --auto --agent all --target ~/work/my-app

# Run environment & workspace secret-hygiene diagnostics
~/qa/bin/install.sh --doctor --target ~/work/my-app
```

Manual targeted flags are also supported:

```bash
~/qa/bin/install.sh \
  --skills requirements-review,pr-test-review,playwright-e2e \
  --template playwright-ts \
  --mcp cli-first \
  --hooks \
  --agents-md \
  --agent claude \
  --symlink \
  --target ~/work/my-web-app
```

Supported `--agent` targets:
* `agents` -> `.agents/skills/` (canonical open standard)
* `claude` -> `.claude/skills/`
* `cursor` -> `.cursor/skills/`
* `copilot` -> `.github/skills/`
* `codex` -> `.codex/skills/`
* `all` -> canonical `.agents/skills/` + symlinks across `.claude/`, `.cursor/`, `.github/`, `.codex/`, plus `CLAUDE.md` and `.github/copilot-instructions.md` linked to `AGENTS.md`

## Deterministic CLI Tools

All scripts run with standard Python 3.10+ (`python3`) and zero third-party dependencies:

```bash
# Sanitize a browser .har capture before attaching it to Jira/GitHub
./tools/har-sanitizer --in capture.har --out capture.sanitized.har --inspect

# Summarize a JUnit XML or Playwright JSON report and cluster identical errors
./tools/report-summary --input test-results/results.json --markdown

# Analyze uncommitted git diff for auth/billing/migration risk & test anti-patterns
./tools/qa-diff-risk --repo .

# Validate SKILL.md compliance, run trigger/quality evals, and verify local health
./tools/validate-skills skills
./tools/eval-skills
./tools/qa-doctor --target .
```

## Custom MCP Server (`qa-toolbox-mcp`)

[`mcp/servers/qa-toolbox-mcp/server.py`](mcp/servers/qa-toolbox-mcp/server.py) exposes 7 deterministic QA tools over standard **stdio JSON-RPC MCP**:

* `summarize_test_report` — Parse JUnit XML or Playwright JSON, rank slowest specs, and cluster failures by error signature.
* `sanitize_har_file` — Redact tokens, cookies, API keys, passwords, and JWTs from `.har` captures.
* `inspect_har_errors` — Surface 4xx/5xx responses, slow endpoints, mixed content, and potential unmasked token leaks.
* `generate_edge_case_inputs` — Generate boundary and negative test vectors (`strings`, `unicode`, `dates`, `numbers`, `emails`, `urls`, `files`).
* `validate_agent_skills` — Lint `SKILL.md` directories for spec compliance.
* `analyze_git_diff_risk` — Classify git diffs across auth/payments/migrations/API risk domains, missing test coverage, secrets, and `waitForTimeout`/`.only` anti-patterns.
* `track_flaky_tests` — Record test runs in SQLite (`.qa-history.db`) to distinguish `NEW_REGRESSION` from `CHRONIC_FLAKE`.

See [`mcp/README.md`](mcp/README.md) for CLI-first vs live browser MCP token guidance and preset configs.

## Verify This Toolkit

```bash
python3 -m unittest discover -s tests -v
./tools/validate-skills skills
./tools/eval-skills
./tools/qa-doctor --target .
```
