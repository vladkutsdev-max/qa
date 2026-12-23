# MCP Configurations & Custom Servers

This folder separates **curated presets for open-source MCP servers** from **custom QA MCP servers** maintained in this repo.

## Token Cost & Browser Strategy (CLI-First vs Interactive MCP)

Every connected MCP server injects its tool schemas into the model's context window on every turn, and browser MCP servers return full accessibility-tree snapshots in tool outputs. Choose the smallest preset for your task:

* **Writing & running tests with a coding agent that has shell access -> [`presets/cli-first.mcp.json`](./presets/cli-first.mcp.json):**
  Loads **only** `qa-toolbox` (7 compact QA tools). Use `npx playwright test`, `playwright-cli`, or `pytest` in the shell so DOM snapshots and traces stay on disk until needed.
* **Interactive exploratory testing, live UI debugging, or DevTools profiling -> [`presets/web-qa.mcp.json`](./presets/web-qa.mcp.json):**
  Adds `@playwright/mcp` and `chrome-devtools-mcp` for live browser snapshots, console/network waterfalls, and Core Web Vitals traces.
* **Backend/API, PR & database verification -> [`presets/api-qa.mcp.json`](./presets/api-qa.mcp.json):**
  Pairs `qa-toolbox` with the official GitHub MCP and a **read-only** Postgres placeholder.

## Security Guidelines

1. **Read-only DB credentials only:** When wiring database MCPs for QA verification, connect only to local/staging databases using a **read-only** user.
2. **Never commit secrets:** Presets use `${ENV_VAR}` placeholders and `__QA_REPO_PATH__` tokens (substituted automatically by `bin/install.sh --mcp <preset>`).

## Contents

* [`presets/cli-first.mcp.json`](./presets/cli-first.mcp.json) — Minimal `qa-toolbox` preset (lowest context overhead)
* [`presets/web-qa.mcp.json`](./presets/web-qa.mcp.json) — `@playwright/mcp` + `chrome-devtools-mcp` + `qa-toolbox`
* [`presets/api-qa.mcp.json`](./presets/api-qa.mcp.json) — `qa-toolbox` + official GitHub MCP + read-only Postgres placeholder
* [`servers/qa-toolbox-mcp/`](./servers/qa-toolbox-mcp/README.md) — Custom zero-dependency QA MCP server (7 tools)
