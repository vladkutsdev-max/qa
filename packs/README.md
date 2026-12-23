# Domain & Stack QA Packs

Domain packs bundle curated combinations of `skills`, `templates`, `playbooks`, and `mcp_preset` configs so contributors can share complete role/domain setups without modifying core installer code.

## Usage

```bash
python3 bin/install.py --pack web-qa --target /path/to/app
# or via Bash
./bin/install.sh --pack api-qa,security-qa --target /path/to/app
```

## Available Packs

* [`web-qa.json`](./web-qa.json) — Web UI E2E testing, flake triage, Playwright starter, and `cli-first` MCP
* [`api-qa.json`](./api-qa.json) — API contract audits, Pytest/Schemathesis starter, and `api-qa` MCP
* [`security-qa.json`](./security-qa.json) — Requirements/PR/API security review skills + high-risk edge-case playbook + QA Guard hooks
* [`release-qa.json`](./release-qa.json) — PR risk review, bug reporting, flaky triage, and release readiness playbooks
