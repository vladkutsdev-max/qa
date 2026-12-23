# `qa-toolbox-mcp`

A zero-dependency Python 3 stdio **Model Context Protocol (MCP)** server exposing deterministic QA tools backed by [`tools/qa_toolbox/`](../../../tools/qa_toolbox/).

## Exposed Tools

| Tool | Purpose | Read-Only |
| :--- | :--- | :--- |
| `summarize_test_report` | Parse JUnit XML or Playwright JSON reports and cluster failures by error signature | Yes |
| `sanitize_har_file` | Redact auth headers, cookies, API keys, passwords, and JWTs in `.har` files | Writes `.sanitized.har` |
| `inspect_har_errors` | Surface 4xx/5xx responses, slow endpoints, mixed content, and potential leaks | Yes |
| `generate_edge_case_inputs` | Deterministic boundary/negative test vectors (`strings`, `unicode`, `dates`, `numbers`, `emails`, `urls`, `files`) | Yes |
| `validate_agent_skills` | Lint `SKILL.md` directories against the Agent Skills specification | Yes |
| `analyze_git_diff_risk` | Map a git diff to QA risk domains (auth, billing, migrations), flag missing tests & anti-patterns | Yes |
| `track_flaky_tests` | Persist JUnit/Playwright runs in SQLite and classify `NEW_REGRESSION` vs `CHRONIC_FLAKE` | Updates `.qa-history.db` |
| `compare_openapi_contracts` | Diff two OpenAPI JSON specs for breaking endpoint, param, schema type, or enum changes | Yes |
| `check_ai_budget` | Enforce token, estimated USD cost, and latency caps on AI QA workflows | Yes |

## Registration Example

Add to your client's MCP config (replace `/path/to/qa` with your local clone path):

```json
{
  "mcpServers": {
    "qa-toolbox": {
      "command": "python3",
      "args": ["/path/to/qa/mcp/servers/qa-toolbox-mcp/server.py"]
    }
  }
}
```

## Quick Manual Smoke Test

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"smoke","version":"0.1"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  | python3 mcp/servers/qa-toolbox-mcp/server.py
```
