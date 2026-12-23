# Reusable QA Engineering Toolkit

A modular, open-source Quality Engineering toolkit designed to drop into any software project in seconds across **Linux, macOS, and Windows**. It combines **zero-clone Agent Skills (`SKILL.md`)**, **plugin packaging (`plugin.json`, `.claude-plugin/`)**, **deterministic guardrail hooks (`hooks.json`)**, **domain packs (`packs/`)**, **a 7-tool zero-dependency QA MCP server**, **cross-platform auto-detect bootstrapping (`bin/install.py`)**, **modular skill evals (`evals/triggers/`)**, **day-1 starter templates**, and **senior QA playbooks**.

## Repository Structure

```text
qa/
├── AGENTS.md                  # Single source of truth for QA engineering rules
├── CONTRIBUTING.md            # Contributor guide for adding skills, packs, templates & tools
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
├── packs/                     # Domain bundles (web-qa, api-qa, security-qa, release-qa)
├── agents/                    # Specialized agent personas & Playwright healer guardrails
├── mcp/
│   ├── presets/               # cli-first (minimal), web-qa, and api-qa MCP presets
│   └── servers/
│       └── qa-toolbox-mcp/    # Zero-dependency stdio MCP server (7 QA tools)
├── templates/                 # Copy-ready Day-1 starters & CI workflows
├── tools/                     # Cross-platform Python CLI scripts (har-sanitizer, new-skill, etc.)
├── evals/triggers/            # Per-skill trigger routing evals + quality benchmarks
├── playbooks/                 # Checklists & templates forged from real-world production bugs
├── bin/install.py & install.sh # Cross-platform installer (--auto, --pack, --doctor, --all)
└── tests/                     # Automated unit, hook, eval, installer, & MCP stdio tests
```

## Fast Apply on Any Project (Linux, macOS, Windows)

### Option A: Zero-Clone Skill Install (Any AI Agent)
Install skills directly from GitHub without cloning first:

```bash
# Universal Skills CLI (Claude Code, Cursor, Codex, Antigravity, Copilot, Gemini CLI)
npx skills add vladkutsdev-max/qa

# Or install a single skill via GitHub CLI
gh skill install vladkutsdev-max/qa pr-test-review
```

### Option B: Full Cross-Platform Bootstrap (Skills + Rules + Hooks + MCP + Starters)
Clone once on your workstation and apply everything tailored to any repository in one command:

```bash
git clone https://github.com/vladkutsdev-max/qa.git ~/qa

# Linux / macOS / Windows PowerShell: auto-detect stack and install matching setup
python3 ~/qa/bin/install.py --auto --agent all --target /path/to/my-app
# (Use `python` instead of `python3` on native Windows if needed; `./bin/install.sh` also works on Linux/macOS/Git Bash)

# Or install a curated domain pack
python3 ~/qa/bin/install.py --pack web-qa --target /path/to/my-app

# Run environment & workspace secret-hygiene diagnostics
python3 ~/qa/bin/install.py --doctor --target /path/to/my-app
```

Supported `--agent` targets:
* `agents` -> `.agents/skills/` (canonical open standard)
* `claude` -> `.claude/skills/`
* `cursor` -> `.cursor/skills/`
* `copilot` -> `.github/skills/`
* `codex` -> `.codex/skills/`
* `all` -> canonical `.agents/skills/` + cross-tool links across `.claude/`, `.cursor/`, `.github/`, `.codex/`, `CLAUDE.md`, and `.github/copilot-instructions.md` (with automatic copy fallback on Windows when symlinks are disabled)

## Deterministic CLI Tools

All scripts run with standard Python 3.10+ and zero third-party dependencies:

```bash
# Scaffold a new contributor skill + trigger evals in one command
python3 tools/new-skill mobile-appium

# Sanitize a browser .har capture before attaching it to Jira/GitHub
python3 tools/har-sanitizer --in capture.har --out capture.sanitized.har --inspect

# Summarize a JUnit XML or Playwright JSON report and cluster identical errors
python3 tools/report-summary --input test-results/results.json --markdown

# Analyze uncommitted git diff for auth/billing/migration risk & test anti-patterns
python3 tools/qa-diff-risk --repo .

# Validate SKILL.md compliance, run trigger/quality evals, and verify local health
python3 tools/validate-skills skills
python3 tools/eval-skills
python3 tools/qa-doctor --target .
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Direct pushes to `main` are blocked; please fork, run the local checks above, and open a Pull Request.
