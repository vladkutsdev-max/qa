# MCP Configurations & Custom Servers

This folder separates **curated presets for open-source MCP servers** from **custom QA MCP servers** maintained in this repo.

## Context Cost & Security Guidelines

1. **Load only the MCP profile you need:** Every enabled MCP server injects its tool schemas into the model's context window on every turn. Use [`presets/web-qa.mcp.json`](./presets/web-qa.mcp.json) for browser debugging/E2E and [`presets/api-qa.mcp.json`](./presets/api-qa.mcp.json) for backend/API work instead of enabling every server globally.
2. **Read-only DB credentials only:** When wiring database MCPs for QA verification, connect only to local/staging databases using a **read-only** user.
3. **Never commit secrets:** Presets use `${ENV_VAR}` placeholders and `__QA_REPO_PATH__` tokens (substituted automatically by `bin/install.sh --mcp <preset>`).

## Contents

* [`presets/web-qa.mcp.json`](./presets/web-qa.mcp.json) — `@playwright/mcp` + `chrome-devtools-mcp` + `qa-toolbox`
* [`presets/api-qa.mcp.json`](./presets/api-qa.mcp.json) — `qa-toolbox` + official GitHub MCP + read-only Postgres placeholder
* [`servers/qa-toolbox-mcp/`](./servers/qa-toolbox-mcp/README.md) — Custom zero-dependency QA MCP server built with Python stdlib
