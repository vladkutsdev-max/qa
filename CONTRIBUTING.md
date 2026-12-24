# Contributing to the QA Engineering Toolkit

Contributions from QA engineers of all experience levels are welcome! This repository is structured so contributors can add skills, playbooks, domain packs, templates, and tools in isolated folders without stepping on each other.

## Where to Contribute

| Contribution Type | Location | Notes |
| :--- | :--- | :--- |
| **Agent Skill (`SKILL.md`)** | `skills/<skill-name>/` | Must follow the [Agent Skills spec](https://agentskills.io/specification); scaffold with `python3 tools/new-skill <skill-name>` |
| **Skill Trigger Evals** | `evals/triggers/<skill-name>.json` | 2+ realistic prompts routing to your skill so CI verifies description accuracy |
| **Domain Pack** | `packs/<pack-name>.json` | Bundles existing skills, templates, playbooks, and MCP presets for a domain (e.g. mobile, fintech) |
| **Playbook / Checklist** | `playbooks/<topic>.md` | Practical, concrete checklists forged from real bugs |
| **Starter Template** | `templates/<stack-name>/` | Copy-ready starter with `.env.example` (never real credentials) |
| **Custom Rule Pack / Plugin** | `packs/rules/` or `qa_toolbox.plugins` entry point | Drop-in domain risk JSON rules or Python entry_points ([`packs/rules/README.md`](packs/rules/README.md)) |
| **CLI Tool / MCP Tool** | `tools/qa_toolbox/` + `mcp/servers/qa-toolbox-mcp/` | Stdlib Python baseline with optional Pydantic/OTel extras; include unit tests in `tests/` |

## Non-Negotiable Rules

1. **Zero secrets or real internal URLs:** Never commit `.env` files, tokens, cookies, internal company hostnames, or unsanitized `.har` files.
2. **No silent test weakening:** Templates and skills must enforce explicit waits and accessibility-first locators (never `waitForTimeout` / `sleep`).
3. **Cross-platform compatibility:** Python code must run cleanly on Linux, macOS, and Windows (use `pathlib.Path`, `sys.executable` in tests, and avoid Unix-only shell assumptions in Python tools).

## Adding a New Skill (Quick Guide)

1. Fork this repository and create a branch (`git checkout -b feat/skill-mobile-appium`).
2. Scaffold the skill and its trigger evals:
   ```bash
   python3 tools/new-skill mobile-appium --description "Audit and write Appium 2 mobile E2E tests..."
   ```
3. Fill in `skills/mobile-appium/SKILL.md` (keep under 500 lines; put detailed docs in `references/`) and add realistic prompts in `evals/triggers/mobile-appium.json`.
4. Run all local checks before opening your Pull Request:
   ```bash
   python3 -m unittest discover -s tests -v
   python3 tools/validate-skills skills
   python3 tools/eval-skills
   python3 tools/qa-doctor --target .
   ```
5. Open a Pull Request against `main`. Direct pushes to `main` are blocked by branch protection.
